from __future__ import annotations

import json
import os
import time
from typing import Any


class GeminiBrain:
    """Google Gemini REST client using the x-goog-api-key header."""

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash",
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        timeout_s: float = 30.0,
        max_retries: int = 2,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s
        self.max_retries = max_retries

    @classmethod
    def from_environment(cls) -> "GeminiBrain | None":
        key = os.getenv("GEMINI_API_KEY", "").strip()
        if not key:
            return None
        return cls(
            api_key=key,
            model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            base_url=os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta"),
            timeout_s=float(os.getenv("GEMINI_TIMEOUT_S", "30")),
            max_retries=int(os.getenv("GEMINI_MAX_RETRIES", "2")),
        )

    def respond(self, text: str) -> str:
        if not text.strip():
            raise ValueError("Gemini prompt cannot be empty")
        try:
            import httpx
        except ImportError as exc:
            raise RuntimeError("Gemini support requires the llm extra: pip install -e '.[llm]'") from exc

        payload: dict[str, Any] = {"contents": [{"parts": [{"text": text}]}]}
        last_error = "unknown Gemini error"
        for attempt in range(self.max_retries + 1):
            try:
                response = httpx.post(
                    f"{self.base_url}/models/{self.model}:generateContent",
                    headers={"x-goog-api-key": self.api_key, "Content-Type": "application/json"},
                    json=payload,
                    timeout=self.timeout_s,
                )
                if response.status_code == 429 or response.status_code >= 500:
                    last_error = f"Gemini service returned HTTP {response.status_code}"
                    if attempt < self.max_retries:
                        time.sleep(1.5 * (2**attempt))
                        continue
                response.raise_for_status()
                data = response.json()
                parts = data["candidates"][0]["content"]["parts"]
                return "".join(str(part["text"]) for part in parts if "text" in part).strip()
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                if status != 429 and status < 500:
                    raise RuntimeError(f"Gemini request rejected with HTTP {status}") from None
                last_error = f"Gemini service returned HTTP {status}"
                if attempt < self.max_retries:
                    time.sleep(1.5 * (2**attempt))
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                last_error = f"Gemini request failed: {type(exc).__name__}"
                if attempt < self.max_retries:
                    time.sleep(1.5 * (2**attempt))
            except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
                raise RuntimeError(f"Gemini response was malformed: {type(exc).__name__}") from None
        raise RuntimeError(f"{last_error}; offline mode is recommended")
