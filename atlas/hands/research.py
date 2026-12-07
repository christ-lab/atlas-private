from __future__ import annotations

import re
from html import unescape
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from atlas.core.models import ToolResult


class ResearchFetcher:
    def __init__(self, timeout_s: float = 15.0, max_bytes: int = 600_000) -> None:
        self.timeout_s = timeout_s
        self.max_bytes = max_bytes

    def fetch(self, url: str) -> ToolResult:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            return ToolResult(False, "Research requires a complete http:// or https:// URL.")
        host = parsed.hostname or ""
        if host in {"localhost", "127.0.0.1", "::1"} or host.startswith("10.") or host.startswith("192.168."):
            return ToolResult(False, "Local and private-network URLs are blocked.")
        try:
            request = Request(url, headers={"User-Agent": "ATLAS/0.2 research reader"})
            with urlopen(request, timeout=self.timeout_s) as response:
                raw = response.read(self.max_bytes)
                content_type = response.headers.get("content-type", "")
            if "text/html" not in content_type and "text/plain" not in content_type:
                return ToolResult(False, "The URL is not an HTML or plain-text page.")
            text = raw.decode("utf-8", errors="replace")
            text = re.sub(r"(?is)<(script|style|noscript).*?>.*?</\1>", " ", text)
            text = re.sub(r"(?s)<[^>]+>", " ", text)
            text = re.sub(r"\s+", " ", unescape(text)).strip()
            if not text:
                return ToolResult(False, "The page did not contain readable text.")
            return ToolResult(True, f"Fetched {len(text)} characters from {host}.", {"url": url, "text": text[:12000]})
        except Exception as exc:
            return ToolResult(False, f"Research request failed: {type(exc).__name__}.")
