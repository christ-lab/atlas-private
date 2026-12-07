from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any


@dataclass
class CircuitBreaker:
    failure_threshold: int = 3
    cooldown_s: float = 60.0
    clock: Any = time.monotonic
    failures: int = 0
    opened_at: float | None = None
    half_open_probe: bool = False

    @property
    def state(self) -> str:
        if self.opened_at is None:
            return "CLOSED"
        if self.clock() - self.opened_at >= self.cooldown_s:
            return "HALF_OPEN"
        return "OPEN"

    def allow_request(self) -> bool:
        state = self.state
        if state == "CLOSED":
            return True
        if state == "OPEN":
            return False
        if self.half_open_probe:
            return False
        self.half_open_probe = True
        return True

    def record_success(self) -> None:
        self.failures = 0
        self.opened_at = None
        self.half_open_probe = False

    def record_failure(self) -> None:
        self.half_open_probe = False
        self.failures += 1
        if self.failures >= self.failure_threshold:
            self.opened_at = self.clock()


class NvidiaBrain:
    """OpenAI-compatible NVIDIA NIM client with bounded retries and circuit breaking."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://integrate.api.nvidia.com/v1",
        model: str = "meta/llama-3.1-8b-instruct",
        timeout_s: float = 30.0,
        max_retries: int = 2,
        circuit_breaker: CircuitBreaker | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_s = timeout_s
        self.max_retries = max_retries
        self.circuit_breaker = circuit_breaker or CircuitBreaker()

    @classmethod
    def from_environment(cls) -> "NvidiaBrain | None":
        api_key = os.getenv("NVIDIA_API_KEY", "").strip()
        if not api_key:
            return None
        return cls(
            api_key=api_key,
            base_url=os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1"),
            model=os.getenv("NVIDIA_MODEL", "meta/llama-3.1-8b-instruct"),
            timeout_s=float(os.getenv("NVIDIA_TIMEOUT_S", "30")),
            max_retries=int(os.getenv("NVIDIA_MAX_RETRIES", "2")),
            circuit_breaker=CircuitBreaker(
                failure_threshold=int(os.getenv("NVIDIA_CIRCUIT_FAILURES", "3")),
                cooldown_s=float(os.getenv("NVIDIA_CIRCUIT_COOLDOWN_S", "60")),
            ),
        )

    @staticmethod
    def retry_after_seconds(headers: Any, now: datetime | None = None) -> float | None:
        value = headers.get("Retry-After")
        if not value:
            return None
        try:
            return max(0.0, float(value))
        except (TypeError, ValueError):
            try:
                target = parsedate_to_datetime(value)
                if target.tzinfo is None:
                    target = target.replace(tzinfo=timezone.utc)
                current = now or datetime.now(timezone.utc)
                return max(0.0, (target - current).total_seconds())
            except (TypeError, ValueError, OverflowError):
                return None

    def respond(self, text: str) -> str:
        try:
            import httpx
        except ImportError as exc:
            raise RuntimeError("NVIDIA support requires the llm extra: pip install -e '.[llm]'") from exc
        if not self.circuit_breaker.allow_request():
            raise RuntimeError("NVIDIA circuit breaker is open; using offline mode is recommended")

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "You are ATLAS, a concise and safe desktop assistant."},
                {"role": "user", "content": text},
            ],
            "temperature": 0.3,
            "max_tokens": 700,
        }
        last_error = "unknown provider error"
        for attempt in range(self.max_retries + 1):
            try:
                response = httpx.post(
                    f"{self.base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                    json=payload,
                    timeout=self.timeout_s,
                )
                if response.status_code == 429 or response.status_code >= 500:
                    last_error = f"NVIDIA service returned HTTP {response.status_code}"
                    self.circuit_breaker.record_failure()
                    if attempt < self.max_retries:
                        backoff = 1.5 * (2**attempt)
                        retry_after = self.retry_after_seconds(response.headers)
                        time.sleep(max(backoff, retry_after or 0.0))
                        continue
                    break
                response.raise_for_status()
                data = response.json()
                result = str(data["choices"][0]["message"]["content"]).strip()
                self.circuit_breaker.record_success()
                return result
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                if status not in {429, 500, 502, 503, 504}:
                    raise RuntimeError(f"NVIDIA request rejected with HTTP {status}") from None
                self.circuit_breaker.record_failure()
                last_error = f"NVIDIA service returned HTTP {status}"
                if attempt < self.max_retries:
                    retry_after = self.retry_after_seconds(exc.response.headers)
                    time.sleep(max(1.5 * (2**attempt), retry_after or 0.0))
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                self.circuit_breaker.record_failure()
                last_error = f"NVIDIA request failed: {type(exc).__name__}"
                if attempt < self.max_retries:
                    time.sleep(1.5 * (2**attempt))
            except (KeyError, IndexError, json.JSONDecodeError) as exc:
                raise RuntimeError(f"NVIDIA response was malformed: {type(exc).__name__}") from None
        raise RuntimeError(f"{last_error}; using offline mode is recommended")
