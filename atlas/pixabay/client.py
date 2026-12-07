from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode


class PixabayClient:
    """Optional Pixabay image-search client; credentials stay in the environment."""

    def __init__(
        self,
        api_key: str,
        cache_dir: Path = Path("data/cache/pixabay"),
        timeout_s: float = 20.0,
        max_retries: int = 2,
        min_interval_s: float = 0.7,
        clock: Any = time.monotonic,
    ) -> None:
        self.api_key = api_key
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.timeout_s = timeout_s
        self.max_retries = max_retries
        self.min_interval_s = min_interval_s
        self.clock = clock
        self._last_request_at: float | None = None

    @classmethod
    def from_environment(cls) -> "PixabayClient | None":
        key = os.getenv("PIXABAY_API_KEY", "").strip()
        if not key:
            return None
        return cls(
            key,
            cache_dir=Path(os.getenv("PIXABAY_CACHE_DIR", "data/cache/pixabay")),
            timeout_s=float(os.getenv("PIXABAY_TIMEOUT_S", "20")),
            max_retries=int(os.getenv("PIXABAY_MAX_RETRIES", "2")),
            min_interval_s=float(os.getenv("PIXABAY_MIN_INTERVAL_S", "0.7")),
        )

    def search_images(self, query: str, per_page: int = 20, page: int = 1) -> dict[str, Any]:
        query = query.strip()
        if not query:
            raise ValueError("Pixabay search query cannot be empty")
        if len(query) > 100:
            raise ValueError("Pixabay search query cannot exceed 100 characters")
        per_page = max(3, min(200, int(per_page)))
        page = max(1, int(page))
        params = {"q": query, "image_type": "all", "safesearch": "true", "per_page": per_page, "page": page}
        cache_key = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()
        cache_path = self.cache_dir / f"{cache_key}.json"
        if cache_path.exists() and time.time() - cache_path.stat().st_mtime < 86400:
            return json.loads(cache_path.read_text(encoding="utf-8"))

        try:
            import httpx
        except ImportError as exc:
            raise RuntimeError("Pixabay support requires the llm extra: pip install -e '.[llm]'") from exc

        last_error = "unknown Pixabay error"
        for attempt in range(self.max_retries + 1):
            self._wait_for_request_slot()
            try:
                response = httpx.get(
                    "https://pixabay.com/api/",
                    params={"key": self.api_key, **params},
                    timeout=self.timeout_s,
                )
                self._last_request_at = self.clock()
                if response.status_code == 429 or response.status_code >= 500:
                    last_error = f"Pixabay service returned HTTP {response.status_code}"
                    if attempt < self.max_retries:
                        time.sleep(1.5 * (2**attempt))
                        continue
                response.raise_for_status()
                data = response.json()
                cache_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                return data
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                if status != 429 and status < 500:
                    raise RuntimeError(f"Pixabay request rejected with HTTP {status}") from None
                last_error = f"Pixabay service returned HTTP {status}"
                if attempt < self.max_retries:
                    time.sleep(1.5 * (2**attempt))
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                last_error = f"Pixabay request failed: {type(exc).__name__}"
                if attempt < self.max_retries:
                    time.sleep(1.5 * (2**attempt))
            except (json.JSONDecodeError, TypeError) as exc:
                raise RuntimeError(f"Pixabay response was malformed: {type(exc).__name__}") from None
        raise RuntimeError(f"{last_error}; cached/offline mode is recommended")

    def _wait_for_request_slot(self) -> None:
        if self._last_request_at is None:
            return
        remaining = self.min_interval_s - (self.clock() - self._last_request_at)
        if remaining > 0:
            time.sleep(remaining)
