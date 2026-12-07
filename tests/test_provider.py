from __future__ import annotations

import sys
import types
from datetime import datetime, timezone

from atlas.brain.nvidia import NvidiaBrain
from atlas.brain.nvidia import CircuitBreaker
from atlas.hands.research import ResearchFetcher


class FakeResponse:
    def __init__(self, status: int, payload: dict, headers: dict | None = None) -> None:
        self.status_code = status
        self._payload = payload
        self.headers = headers or {}

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise FakeHTTPStatusError(self)

    def json(self) -> dict:
        return self._payload


class FakeHTTPStatusError(Exception):
    def __init__(self, response: FakeResponse) -> None:
        self.response = response


class FakeHTTPError(Exception):
    pass


class FakeTimeoutException(FakeHTTPError):
    pass


class FakeNetworkError(FakeHTTPError):
    pass


def install_fake_httpx(monkeypatch, responses: list[FakeResponse], calls: list[dict]):
    fake = types.SimpleNamespace(
        HTTPStatusError=FakeHTTPStatusError,
        TimeoutException=FakeTimeoutException,
        NetworkError=FakeNetworkError,
    )

    def post(*args, **kwargs):
        calls.append(kwargs)
        return responses.pop(0)

    fake.post = post
    monkeypatch.setitem(sys.modules, "httpx", fake)


def test_nvidia_retries_429_then_succeeds(monkeypatch):
    calls: list[dict] = []
    install_fake_httpx(
        monkeypatch,
        [
            FakeResponse(429, {}, {"Retry-After": "0"}),
            FakeResponse(200, {"choices": [{"message": {"content": "ready"}}]}),
        ],
        calls,
    )
    monkeypatch.setattr("atlas.brain.nvidia.time.sleep", lambda _: None)
    result = NvidiaBrain("secret", max_retries=1).respond("hello")
    assert result == "ready"
    assert len(calls) == 2
    assert calls[0]["headers"]["Authorization"] == "Bearer secret"


def test_nvidia_does_not_retry_auth_failure(monkeypatch):
    calls: list[dict] = []
    install_fake_httpx(monkeypatch, [FakeResponse(401, {})], calls)
    monkeypatch.setattr("atlas.brain.nvidia.time.sleep", lambda _: None)
    try:
        NvidiaBrain("secret", max_retries=3).respond("hello")
    except RuntimeError as exc:
        assert "HTTP 401" in str(exc)
    else:
        raise AssertionError("expected authentication failure")
    assert len(calls) == 1


def test_research_extracts_html_without_scripts(monkeypatch):
    class Headers:
        def get(self, name: str, default: str = "") -> str:
            return "text/html; charset=utf-8"

    class Page:
        headers = Headers()

        def read(self, _: int) -> bytes:
            return b"<html><script>secret()</script><body><h1>Title</h1><p>Hello world</p></body></html>"

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr("atlas.hands.research.urlopen", lambda *args, **kwargs: Page())
    result = ResearchFetcher().fetch("https://example.com/article")
    assert result.ok is True
    assert "Hello world" in result.data["text"]
    assert "secret" not in result.data["text"]


def test_retry_after_supports_seconds_and_http_date():
    assert NvidiaBrain.retry_after_seconds({"Retry-After": "4"}) == 4.0
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert NvidiaBrain.retry_after_seconds({"Retry-After": "Thu, 01 Jan 2026 00:00:05 GMT"}, now) == 5.0
    assert NvidiaBrain.retry_after_seconds({"Retry-After": "invalid"}, now) is None


def test_circuit_breaker_opens_and_allows_one_half_open_probe():
    current = [100.0]
    breaker = CircuitBreaker(failure_threshold=2, cooldown_s=10, clock=lambda: current[0])
    assert breaker.allow_request() is True
    breaker.record_failure()
    breaker.record_failure()
    assert breaker.state == "OPEN"
    assert breaker.allow_request() is False
    current[0] = 111.0
    assert breaker.state == "HALF_OPEN"
    assert breaker.allow_request() is True
    assert breaker.allow_request() is False
    breaker.record_success()
    assert breaker.state == "CLOSED"
