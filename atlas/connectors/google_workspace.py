from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

from atlas.connectors.base import ConnectorBase, ConnectorError
from atlas.core.models import Risk, ToolCall


class GoogleWorkspaceConnector(ConnectorBase):
    """Gmail read/draft and calendar read only. Sending/modifying/deleting are excluded."""
    API = "https://gmail.googleapis.com/gmail/v1/users/me"
    CALENDAR = "https://www.googleapis.com/calendar/v3"

    def __init__(self, token_provider, *, logger=None, timeout_s=10, retries=2):
        super().__init__("google-workspace", {"gmail.read", "gmail.draft", "calendar.read"}, logger=logger, timeout_s=timeout_s, min_interval_s=0.25)
        self.token_provider = token_provider
        self.retries = max(0, min(retries, 4))

    def _get_token(self) -> str:
        token = self.token_provider()
        if not token:
            raise PermissionError("Google Workspace is not connected; add OAuth credentials securely.")
        return token

    def _request(self, url: str, capability: str, call: ToolCall, method="GET", body=None):
        if call.risk is Risk.HIGH:
            raise PermissionError("High-risk Google actions are never executed here.")
        self.authorize(capability, call)
        self.rate_limit()
        last = "network error"
        for attempt in range(self.retries + 1):
            status = None
            try:
                request = urllib.request.Request(url, data=body, method=method, headers={"Authorization": "Bearer " + self._get_token(), "Content-Type": "application/json"})
                with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
                    status = response.status
                    content = response.read(2_000_001)
                    if len(content) > 2_000_000:
                        raise ConnectorError("Google response is too large.")
                    self.record_request(url, status, capability)
                    self._failures = 0
                    return json.loads(content or b"{}")
            except urllib.error.HTTPError as exc:
                status = exc.code
                last = f"Google API HTTP {status}"
                if status not in {429, 500, 502, 503, 504}:
                    break
            except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
                last = type(exc).__name__
            finally:
                self.record_request(url, status, capability)
            if attempt < self.retries:
                time.sleep(min(0.5 * 2**attempt, 4))
        self._failures += 1
        raise ConnectorError(f"Google Workspace request failed: {last}.")

    def list_messages(self, query: str, call: ToolCall, limit: int = 20) -> dict:
        params = urllib.parse.urlencode({"q": query[:200], "maxResults": max(1, min(limit, 50))})
        return self._request(self.API + "/messages?" + params, "gmail.read", call)

    def create_draft(self, raw_mime_base64: str, call: ToolCall) -> dict:
        if call.risk is Risk.HIGH:
            raise PermissionError("Draft operation requires low/medium risk; sending is not implemented.")
        return self._request(self.API + "/drafts", "gmail.draft", call, "POST", json.dumps({"message": {"raw": raw_mime_base64}}).encode())

    def calendar_events(self, time_min: str, time_max: str, call: ToolCall, limit: int = 25) -> dict:
        params = urllib.parse.urlencode({"timeMin": time_min, "timeMax": time_max, "maxResults": max(1, min(limit, 50)), "singleEvents": "true", "orderBy": "startTime"})
        return self._request(self.CALENDAR + "/calendars/primary/events?" + params, "calendar.read", call)
