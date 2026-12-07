const API = 'https://api.open-meteo.com/v1/forecast';
const GEOCODING_API = 'https://geocoding-api.open-meteo.com/v1/search';
const REQUEST_TIMEOUT_MS = 12000;
const $ = (selector) => document.querySelector(selector);

const state = { unit: 'celsius', place: null, forecast: null, busy: false };
const statusEl = $('#status');
const contentEl = $('#weather-content');

const weatherDescriptions = {
  0: ['Clear sky', '☀'], 1: ['Mainly clear', '🌤'], 2: ['Partly cloudy', '⛅'], 3: ['Overcast', '☁'],
  45: ['Foggy', '🌫'], 48: ['Rime fog', '🌫'], 51: ['Light drizzle', '🌦'], 53: ['Drizzle', '🌦'], 55: ['Heavy drizzle', '🌧'],
  56: ['Freezing drizzle', '🌧'], 57: ['Heavy freezing drizzle', '🌧'], 61: ['Light rain', '🌦'], 63: ['Rain', '🌧'], 65: ['Heavy rain', '🌧'],
  66: ['Freezing rain', '🌧'], 67: ['Heavy freezing rain', '🌧'], 71: ['Light snow', '🌨'], 73: ['Snow', '🌨'], 75: ['Heavy snow', '❄'],
  77: ['Snow grains', '❄'], 80: ['Rain showers', '🌦'], 81: ['Heavy showers', '🌧'], 82: ['Violent showers', '⛈'],
  85: ['Snow showers', '🌨'], 86: ['Heavy snow showers', '❄'], *: ['Thunderstorm', '⛈'],
};

function describeWeather(code) {
  if (weatherDescriptions[code]) return weatherDescriptions[code];
  if ([95, 96, 99].includes(code)) return weatherDescriptions['*'];
  return ['Conditions unavailable', '☁'];
}

function setStatus(message, kind = '') {
  statusEl.textContent = message;
  statusEl.className = `status${kind ? ` ${kind}` : ''}`;
  statusEl.hidden = false;
}

async function fetchJson(url) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  try {
    const response = await fetch(url, { signal: controller.signal, headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error(`Weather service returned HTTP ${response.status}. Please try again.`);
    return await response.json();
  } catch (error) {
    if (error.name === 'AbortError') throw new Error('The weather service took too long to respond. Please try again.');
    if (error instanceof TypeError) throw new Error('Could not reach the weather service. Check your internet connection and try again.');
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

async function searchCity(query) {
  const url = new URL(GEOCODING_API);
  url.search = new URLSearchParams({ name: query, count: '1', language: 'en', format: 'json' });
  const data = await fetchJson(url);
  const result = data.results?.[0];
  if (!result) throw new Error(`Couldn't find “${query}”. Try a nearby city or a more specific name.`);
  return {
    name: result.name,
    admin: result.admin1 || '',
    country: result.country || '',
    latitude: result.latitude,
    longitude: result.longitude,
    timezone: result.timezone || 'auto',
  };
}

function formatTime(iso) {
  if (!iso) return '—';
  return new Intl.DateTimeFormat([], { hour: 'numeric', minute: '2-digit', timeZone: state.forecast?.timezone || undefined }).format(new Date(iso));
}

function unitSuffix() { return state.unit === 'celsius' ? '°' : '°'; }
function windSuffix() { return state.unit === 'celsius' ? 'km/h' : 'mph'; }

async function loadForecast(place) {
  if (state.busy) return;
  state.busy = true;
  $('#search-form button').disabled = true;
  $('#location-button').disabled = true;
  setStatus(`Getting the forecast for ${place.name}…`, 'loading');
  try {
    const params = new URLSearchParams({
      latitude: String(place.latitude), longitude: String(place.longitude),
      current: 'temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,wind_speed_10m',
      hourly: 'temperature_2m,precipitation_probability,weather_code',
      daily: 'weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset',
      temperature_unit: state.unit,
      wind_speed_unit: state.unit === 'celsius' ? 'kmh' : 'mph',
      precipitation_unit: state.unit === 'celsius' ? 'mm' : 'inch',
      timezone: place.timezone || 'auto', forecast_days: '7',
    });
    const forecast = await fetchJson(`${API}?${params}`);
    if (!forecast.current || !forecast.daily || !forecast.hourly) throw new Error('The weather service returned incomplete forecast data.');
    state.place = place;
    state.forecast = forecast;
    renderForecast();
    statusEl.hidden = true;
    contentEl.hidden = false;
    $('#updated-at').textContent = `Updated ${new Intl.DateTimeFormat([], { hour: 'numeric', minute: '2-digit' }).format(new Date())}`;
  } catch (error) {
    contentEl.hidden = !state.forecast;
    setStatus(error.message || 'Something went wrong while loading the forecast.', 'error');
  } finally {
    state.busy = false;
    $('#search-form button').disabled = false;
    $('#location-button').disabled = false;
  }
}

function renderForecast() {
  const { current, hourly, daily } = state.forecast;
  const place = state.place;
  const [condition, icon] = describeWeather(current.weather_code);
  const temp = Math.round(current.temperature_2m);
  const day = new Date(`${current.time}:00`);
  $('#local-date').textContent = new Intl.DateTimeFormat([], { weekday: 'long', month: 'long', day: 'numeric', timeZone: state.forecast.timezone }).format(day).toUpperCase();
  $('#place-name').textContent = [place.name, place.admin && place.admin !== place.name ? place.admin : '', place.country].filter(Boolean).join(', ');
  $('#condition').textContent = condition;
  $('#feels-like').textContent = `Feels like ${Math.round(current.apparent_temperature)}${unitSuffix()}`;
  $('#current-icon').textContent = icon;
  $('#current-temp').textContent = `${temp}${unitSuffix()}`;
  $('#wind-value').textContent = `${Math.round(current.wind_speed_10m)} ${windSuffix()}`;
  $('#humidity-value').textContent = `${current.relative_humidity_2m}%`;
  $('#rain-value').textContent = `${Math.round(hourly.precipitation_probability?.[0] ?? 0)}%`;
  $('#sunrise-value').textContent = formatTime(daily.sunrise?.[0]);

  const now = new Date(current.time).getTime();
  let startIndex = hourly.time.findIndex((time) => new Date(time).getTime() >= now);
  if (startIndex < 0) startIndex = 0;
  $('#hourly-list').replaceChildren();
  for (let i = startIndex; i < Math.min(startIndex + 24, hourly.time.length); i++) {
    const [label, glyph] = describeWeather(hourly.weather_code[i]);
    const item = document.createElement('div');
    item.className = 'hour-item';
    item.innerHTML = `<span class="hour-time"></span><span class="hour-icon" aria-hidden="true"></span><span class="hour-temp"></span><span class="hour-rain"></span>`;
    item.querySelector('.hour-time').textContent = i === startIndex ? 'Now' : formatTime(hourly.time[i]);
    item.querySelector('.hour-icon').textContent = glyph;
    item.querySelector('.hour-icon').title = label;
    item.querySelector('.hour-temp').textContent = `${Math.round(hourly.temperature_2m[i])}${unitSuffix()}`;
    item.querySelector('.hour-rain').textContent = `${Math.round(hourly.precipitation_probability?.[i] ?? 0)}% rain`;
    $('#hourly-list').append(item);
  }

  $('#daily-list').replaceChildren();
  for (let i = 0; i < daily.time.length; i++) {
    const [label, glyph] = describeWeather(daily.weather_code[i]);
    const item = document.createElement('div');
    item.className = 'day-row';
    item.innerHTML = `<span class="day-name"></span><span class="day-weather"><span class="day-icon" aria-hidden="true"></span><span class="day-condition"></span></span><span class="day-rain"></span><span class="day-temps"><span class="day-high"></span><span class="day-low"></span></span>`;
    const date = new Date(`${daily.time[i]}T12:00:00`);
    item.querySelector('.day-name').textContent = i === 0 ? 'Today' : new Intl.DateTimeFormat([], { weekday: 'long', timeZone: state.forecast.timezone }).format(date);
    item.querySelector('.day-icon').textContent = glyph;
    item.querySelector('.day-condition').textContent = label;
    item.querySelector('.day-rain').textContent = `☂ ${Math.round(daily.precipitation_probability_max?.[i] ?? 0)}%`;
    item.querySelector('.day-high').textContent = `${Math.round(daily.temperature_2m_max[i])}°`;
    item.querySelector('.day-low').textContent = `${Math.round(daily.temperature_2m_min[i])}°`;
    $('#daily-list').append(item);
  }
}

$('#search-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const query = $('#city-input').value.trim();
  if (!query) return;
  try {
    setStatus(`Searching for ${query}…`, 'loading');
    const place = await searchCity(query);
    await loadForecast(place);
  } catch (error) {
    setStatus(error.message, 'error');
  }
});

$('#location-button').addEventListener('click', () => {
  if (!navigator.geolocation) {
    setStatus('Location is not supported by this browser. Search for a city instead.', 'error');
    return;
  }
  $('#location-button').disabled = true;
  setStatus('Waiting for location permission…', 'loading');
  navigator.geolocation.getCurrentPosition(
    ({ coords }) => loadForecast({ name: 'Your location', admin: '', country: '', latitude: coords.latitude, longitude: coords.longitude, timezone: 'auto' }),
    (error) => {
      const message = error.code === error.PERMISSION_DENIED
        ? 'Location permission was denied. Search for a city instead.'
        : error.code === error.TIMEOUT ? 'Location lookup timed out. Try again or search for a city.' : 'Could not determine your location. Search for a city instead.';
      setStatus(message, 'error');
      $('#location-button').disabled = false;
    },
    { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 },
  );
});

$('#unit-toggle').addEventListener('click', async () => {
  state.unit = state.unit === 'celsius' ? 'fahrenheit' : 'celsius';
  $('#unit-toggle').innerHTML = state.unit === 'celsius' ? '<strong>°C</strong> <span>/</span> °F' : '°C <span>/</span> <strong>°F</strong>';
  if (state.place) await loadForecast(state.place);
});
