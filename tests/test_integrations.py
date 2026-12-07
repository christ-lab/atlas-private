from __future__ import annotations

import sys
import types
from pathlib import Path

from atlas.brain.gemini import GeminiBrain
from atlas.pixabay.client import PixabayClient


class FakeResponse:
    def __init__(self, status: int, payload: dict) -> None:
        self.status_code = status
        self._payload = payload
        self.headers = {}

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise FakeHTTPStatusError(self)

    def json(self) -> dict:
        return self._payload


class FakeHTTPStatusError(Exception):
    def __init__(self, response: FakeResponse) -> None:
        self.response = response


class FakeTimeoutException(Exception):
    pass


class FakeNetworkError(Exception):
    pass


def install_fake_httpx(monkeypatch, response: FakeResponse, calls: list[dict]):
    fake = types.SimpleNamespace(
        HTTPStatusError=FakeHTTPStatusError,
        TimeoutException=FakeTimeoutException,
        NetworkError=FakeNetworkError,
    )

    def post(*args, **kwargs):
        calls.append({"method": "post", "args": args, "kwargs": kwargs})
        return response

    def get(*args, **kwargs):
        calls.append({"method": "get", "args": args, "kwargs": kwargs})
        return response

    fake.post = post
    fake.get = get
    monkeypatch.setitem(sys.modules, "httpx", fake)


def test_gemini_uses_header_and_parses_text(monkeypatch):
    calls: list[dict] = []
    install_fake_httpx(
        monkeypatch,
        FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": "hello"}, {"text": " world"}]}}]}),
        calls,
    )
    result = GeminiBrain("secret", model="gemini-test").respond("say hello")
    assert result == "hello world"
    assert calls[0]["kwargs"]["headers"]["x-goog-api-key"] == "secret"
    assert calls[0]["args"][0].endswith("/models/gemini-test:generateContent")


def test_pixabay_search_caches_json(monkeypatch, tmp_path: Path):
    calls: list[dict] = []
    payload = {"total": 1, "totalHits": 1, "hits": [{"id": 1, "pageURL": "https://pixabay.com/"}]}
    install_fake_httpx(monkeypatch, FakeResponse(200, payload), calls)
    client = PixabayClient("secret", cache_dir=tmp_path, min_interval_s=0)
    assert client.search_images("blue robot")["totalHits"] == 1
    assert client.search_images("blue robot")["totalHits"] == 1
    assert len(calls) == 1
    assert calls[0]["kwargs"]["params"]["key"] == "secret"
    assert list(tmp_path.glob("*.json"))


def test_pixabay_rejects_empty_query(tmp_path: Path):
    client = PixabayClient("secret", cache_dir=tmp_path)
    try:
        client.search_images("   ")
    except ValueError as exc:
        assert "empty" in str(exc)
    else:
        raise AssertionError("expected empty query validation")
