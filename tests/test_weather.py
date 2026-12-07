from __future__ import annotations

import json
from urllib.parse import parse_qs, urlparse

from atlas.brain.parser import CommandParser
from atlas.hands.weather import WeatherClient


class Response:
    def __init__(self, payload: dict):
        self.payload = payload

    def read(self) -> bytes:
        return json.dumps(self.payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_weather_command_parsing():
    intent = CommandParser().parse("weather Nairobi")
    assert intent.name == "weather"
    assert intent.args["city"] == "Nairobi"


def test_weather_client_geocodes_and_fetches_forecast():
    requests: list[str] = []

    def opener(request, timeout):
        requests.append(request.full_url)
        if "geocoding" in request.full_url:
            return Response({"results": [{"name": "Nairobi", "country": "Kenya", "latitude": -1.28, "longitude": 36.82, "timezone": "Africa/Nairobi"}]})
        return Response({"current": {"temperature_2m": 24, "relative_humidity_2m": 60, "wind_speed_10m": 8, "weather_code": 1}, "hourly": {}, "daily": {}})

    client = WeatherClient(opener=opener)
    result = client.forecast("Nairobi")
    assert result["place"]["name"] == "Nairobi"
    assert "24°C" in client.summarize(result)
    assert parse_qs(urlparse(requests[0]).query)["name"] == ["Nairobi"]
    assert "forecast" in requests[1]
