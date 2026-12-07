import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import httpx


class BrainError(RuntimeError):
    pass


class BrainClient:
    def __init__(self, models: dict, config: dict, project_dir: Path):
        self.models = models
        self.config = config
        self.project_dir = project_dir
        self.data_dir = self._resolve_path(config["app"].get("data_dir", "./data"))
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_path(self, value: str) -> Path:
        path = Path(value)
        return path if path.is_absolute() else self.project_dir / path

    def _log_request(self, provider: str, url: str, status: str) -> None:
        if not self.config.get("privacy", {}).get("log_outbound", True):
            return
        parsed = urlparse(url)
        entry = {"time": datetime.now(timezone.utc).isoformat(), "provider": provider, "host": parsed.hostname, "status": status}
        with (self.data_dir / "outbound.log").open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry) + "\n")

    def chat(self, messages: list[dict[str, str]]) -> tuple[str, str]:
        if not self.config.get("privacy", {}).get("outbound_requests_enabled", True):
            raise BrainError("Outbound requests are disabled. ATLAS is offline.")

        http_cfg = self.models.get("http", {})
        timeout = httpx.Timeout(float(http_cfg.get("timeout_s", 30)), connect=float(http_cfg.get("connect_timeout_s", 8)))
        retries = int(http_cfg.get("max_retries", 3))
        backoff = float(http_cfg.get("backoff_base_s", 1.5))
        chat_cfg = self.models["roles"]["chat"]

        nvidia_cfg = self.models["nvidia"]
        api_key = os.getenv(nvidia_cfg.get("api_key_env", "NVIDIA_API_KEY"), "").strip()
        if api_key:
            url = nvidia_cfg["base_url"].rstrip("/") + "/chat/completions"
            payload = {"model": chat_cfg["model"], "messages": messages, "temperature": chat_cfg["temperature"], "max_tokens": chat_cfg["max_tokens"]}
            result = self._request("NVIDIA", url, {"Authorization": f"Bearer {api_key}"}, payload, timeout, retries, backoff)
            if result:
                return result, "NVIDIA"

        local_cfg = self.models.get("local_fallback", {})
        if local_cfg.get("enabled"):
            host = os.getenv("OLLAMA_HOST", local_cfg["base_url"])
            url = host.rstrip("/") + "/chat/completions"
            payload = {"model": local_cfg["model"], "messages": messages, "temperature": chat_cfg["temperature"], "max_tokens": chat_cfg["max_tokens"]}
            result = self._request("Ollama", url, {}, payload, timeout, 1, backoff)
            if result:
                return result, "Ollama"

        raise BrainError("NVIDIA is unavailable and Ollama did not respond. Add a key or start Ollama.")

    def _request(self, provider: str, url: str, headers: dict, payload: dict, timeout: httpx.Timeout, retries: int, backoff: float) -> str | None:
        for attempt in range(retries):
            try:
                response = httpx.post(url, headers=headers | {"Content-Type": "application/json"}, json=payload, timeout=timeout)
                self._log_request(provider, url, str(response.status_code))
                if response.status_code in (429, 500, 502, 503, 504):
                    if attempt + 1 < retries:
                        time.sleep(min(backoff * (2 ** attempt), 20))
                        continue
                response.raise_for_status()
                return response.json()["choices"][0]["message"]["content"]
            except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError):
                self._log_request(provider, url, "failure")
                if attempt + 1 < retries:
                    time.sleep(min(backoff * (2 ** attempt), 20))
            except (KeyError, IndexError, ValueError):
                return None
        return None
