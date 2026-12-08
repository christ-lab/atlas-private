from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit


class HttpSyncTransport:
    """Minimal HTTPS relay transport; only opaque encrypted envelope bytes are transmitted."""
    def __init__(self, endpoint: str, *, timeout_s: float = 10, retries: int = 2, logger=None, allowed_hosts=()):
        parsed = urlsplit(endpoint)
        if parsed.scheme != "https" or not parsed.hostname or parsed.hostname not in set(allowed_hosts):
            raise ValueError("Sync endpoint must use HTTPS and an explicitly allowed host.")
        self.endpoint = endpoint.rstrip("/")
        self.timeout_s = max(1, timeout_s)
        self.retries = max(0, min(retries, 4))
        self.logger = logger

    def push(self, envelope: bytes) -> None:
        self._request("POST", self.endpoint + "/v1/envelopes", envelope)

    def pull(self, cursor: str | None = None) -> tuple[list[bytes], str | None]:
        url = self.endpoint + "/v1/envelopes"
        if cursor:
            from urllib.parse import urlencode
            url += "?" + urlencode({"cursor": cursor})
        body = self._request("GET", url, None)
        try:
            data = json.loads(body)
            return [bytes.fromhex(item) for item in data["envelopes"]], data.get("cursor")
        except (ValueError, KeyError, TypeError) as exc:
            raise RuntimeError("Sync relay returned malformed response.") from exc

    def _request(self, method: str, url: str, data: bytes | None) -> bytes:
        last = "unknown network error"
        for attempt in range(self.retries + 1):
            status = None
            try:
                request = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/octet-stream", "User-Agent": "ATLAS-sync"})
                with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
                    status = response.status
                    result = response.read(8 * 1024 * 1024 + 1)
                    if len(result) > 8 * 1024 * 1024:
                        raise RuntimeError("Sync response exceeds 8 MiB limit.")
                    if self.logger:
                        self.logger.log(url, status=status, purpose="sync-" + method.lower())
                    return result
            except urllib.error.HTTPError as exc:
                status = exc.code
                last = f"relay HTTP {status}"
                if status < 500 and status != 429:
                    break
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last = type(exc).__name__
            finally:
                if self.logger:
                    self.logger.log(url, status=status, purpose="sync-" + method.lower())
            if attempt < self.retries:
                time.sleep(min(0.5 * (2**attempt), 4))
        raise RuntimeError(f"Sync transport failed: {last}.")
