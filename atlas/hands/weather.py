from __future__ import annotations

import json
from typing import Any, Callable
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class WeatherClient:
    GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
    FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

    def __init__(self, timeout_s: float = 12.0, opener: Callable[..., Any] = urlopen) -> None:
        self.timeout_s = timeout_s
        self.opener = opener

    def _get_json(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        request = Request(f"{url}?{urlencode(params)}", headers={"Accept": "application/json", "User-Agent": "ATLAS/0.4"})
        with self.opener(request, timeout=self.timeout_s) as response:
            return json.loads(response.read().decode("utf-8"))

    def search_city(self, query: str) -> dict[str, Any]:
        query = query.strip()
        if not query:
            raise ValueError("Weather city cannot be empty")
        data = self._get_json(self.GEOCODING_URL, {"name": query, "count": 1, "language": "en", "format": "json"})
        result = (data.get("results") or [None])[0]
        if not result:
            raise ValueError(f"Could not find a city named {query!r}")
        return {
            "name": result.get("name", query),
            "admin": result.get("admin1", ""),
            "country": result.get("country", ""),
            "latitude": result["latitude"],
            "longitude": result["longitude"],
            "timezone": result.get("timezone", "auto"),
        }

    def forecast(self, city: str) -> dict[str, Any]:
        place = self.search_city(city)
        data = self._get_json(
            self.FORECAST_URL,
            {
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,wind_speed_10m",
                "hourly": "temperature_2m,precipitation_probability,weather_code",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset",
                "temperature_unit": "celsius",
                "wind_speed_unit": "kmh",
                "timezone": place["timezone"],
                "forecast_days": 7,
            },
        )
        if not all(key in data for key in ("current", "hourly", "daily")):
            raise RuntimeError("Weather service returned incomplete forecast data")
        return {"place": place, "forecast": data}

    @staticmethod
    def summarize(result: dict[str, Any]) -> str:
        place = result["place"]
        current = result["forecast"]["current"]
        label = ", ".join(part for part in (place.get("name"), place.get("admin"), place.get("country")) if part)
        return (
            f"{label}: {current.get('temperature_2m', '—')}°C, "
            f"humidity {current.get('relative_humidity_2m', '—')}%, "
            f"wind {current.get('wind_speed_10m', '—')} km/h, "
            f"weather code {current.get('weather_code', '—')}"
        )
