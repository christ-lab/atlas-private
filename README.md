# Skycast Weather Dashboard

A responsive, no-key weather dashboard for desktop and mobile browsers. It looks up cities and retrieves current conditions, a 24-hour outlook, and a 7-day forecast from the public [Open-Meteo API](https://open-meteo.com/).

## Run locally

The app is static HTML/CSS/JavaScript. Serve the project directory over HTTP (geolocation generally requires HTTPS or localhost):

```powershell
py -m http.server 8000
```

Open <http://localhost:8000>. Or use any static hosting service that serves these files.

## Features

- City search through Open-Meteo's public geocoding API.
- Optional browser geolocation; location permission is requested only when you press **Use my location**.
- Current temperature, apparent temperature, wind, humidity, rain probability and sunrise.
- 24-hour hourly outlook and 7-day high/low forecast.
- Celsius/Fahrenheit toggle; wind and precipitation units update with it.
- Responsive layout, loading/error messages, and request timeouts.
- No API key, account, backend, or external JavaScript dependencies.

Weather data is fetched directly from Open-Meteo in the browser. The app does not collect or store location data. Use of the public API is subject to [Open-Meteo's terms](https://open-meteo.com/en/terms).
