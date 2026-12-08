from __future__ import annotations

from pathlib import Path

from atlas.connectors.base import ConnectorBase, ConnectorError
from atlas.core.models import ToolCall
from atlas.pixabay.client import PixabayClient


class PixabayConnector(ConnectorBase):
    def __init__(self, client: PixabayClient, cache_dir: Path, **kwargs):
        super().__init__("pixabay", {"media.search"}, min_interval_s=0.7, **kwargs)
        self.client, self.cache_dir = client, cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.attribution_path = self.cache_dir / "attributions.jsonl"

    def search(self, query: str, call: ToolCall) -> list[dict]:
        self.authorize("media.search", call)
        self.rate_limit()
        results = self.client.search_images(query)
        for item in results:
            attribution = {key: item.get(key) for key in ("id", "user", "pageURL", "tags")}
            with self.attribution_path.open("a", encoding="utf-8") as file:
                import json
                file.write(json.dumps(attribution, ensure_ascii=False) + "\n")
        return results
