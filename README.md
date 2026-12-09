# Weaza Nasa — Open-Meteo Weather Explorer

An interactive weather dashboard built with JavaScript, Leaflet and Python. Select a location by map, city search, coordinates or geolocation, then view an **Open-Meteo hourly forecast at 12:00 in that location's timezone**, for today through seven days ahead. Includes light/dark themes, input validation and explicit forecast provenance.

[Live app](https://weather-forcasting-chi.vercel.app/) · [Verification report](docs/VERIFICATION.md) · [ML audit](docs/ML_AUDIT.md) · [Data and reuse terms](docs/PROVENANCE.md)

![Local dashboard with a real Open-Meteo Casablanca forecast, captured 2026-12-09](docs/weather-dashboard.png)

The live project is an **Open-Meteo integration**. Bundled XGBoost files are an **unverified historical experiment**, unused by the deployed or local forecast path. No trained-model accuracy or forecast-skill claim is made.

## Serving paths

| Environment | Request path | Forecast provider |
| --- | --- | --- |
| Vercel | `weaza nasa/app.js` → `POST /api/predict` → `api/predict.py` → `weather_forecast.py` | Open-Meteo Forecast API |
| Local browser at localhost or 127.0.0.1 | `weaza nasa/app.js` → `POST http://localhost:5000/predict` → `weather_model_server.py` (Flask) → `weather_forecast.py` | Same Open-Meteo Forecast API |

`vercel.json` publishes `weaza nasa/` and includes the shared helper in the Python function. Both handlers use `forecast_response()` for validation, source metadata and status codes. `GET /api/predict` on Vercel and `GET /health` locally report the configured provider; this is a process check, not an upstream availability probe. Internet access is required; there is no offline or ML forecast fallback.

Vercel's production deployment record inspected on 2026-12-09 points to `d29b5d5` ("Use location-aware forecasts"). Its endpoint was checked directly. Changes on the local `recruiter-ready` branch have **not** been deployed.

## What the dashboard values mean

All hourly weather values use the selected day's local-noon sample, not current observations, daily averages, daily highs or lows. Today's noon may already have passed. The response's retrieval timestamp is not the weather model's issue timestamp.

| Display | Source / calculation |
| --- | --- |
| Temperature, apparent temperature, humidity, wind, gusts, mean sea-level pressure | Open-Meteo hourly fields; °C, %, m/s, hPa; UI rounds values |
| Precipitation probability | Open-Meteo `precipitation_probability` (any precipitation, despite legacy JSON key `rain_probability`) |
| Condition, visibility category, comfort | App rules over Open-Meteo weather code, visibility metres, temperature/apparent temperature and humidity; see `weather_forecast.py` |
| Snow / storm scores | App heuristic: precipitation probability (or 100 when zero) if the weather code indicates snow/storm; otherwise 0. Not calibrated event probabilities. |
| Sun score | App heuristic: `max(0, 100 − precipitation probability − snow score − storm score)`; not sunshine probability |
| Shade estimate | UI apparent temperature − 2°C; illustrative offset, not a provider forecast |
| Temperature offset cards | UI rounded noon temperature − 8°C / +3°C (−5°C / +2°C if ≤0°C). Illustrative calculations, not tonight/tomorrow forecasts. |

Each successful display identifies Open-Meteo, the valid time, timezone and requested coordinates. Returned `field_sources` separates provider data from derived values. A failed request keeps the last successful result labelled with its original time/location. Missing/null upstream samples produce an error rather than zero-filled weather.

## Local setup (Bash, Python 3.12)

From the repository root of this local review checkout, with Python 3.12, `venv`, pip and internet access installed:

```bash
git switch recruiter-ready
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m unittest discover -s tests -v
python start_weather_app.py
```

Open <http://localhost:8080>. Stop both servers with Ctrl+C. Ports **5000** and **8080** must be free. No API key, `.env`, Node install, model download, or ML dependencies are required. The launcher uses the active Python interpreter and does not install packages. `python app.py` is a compatibility alias.

To run the servers separately, from the repository root in two activated terminals:

```bash
python weather_model_server.py
```

```bash
python -m http.server 8080 --bind 127.0.0.1 --directory 'weaza nasa'
```

`api_server.py` is a static-only legacy launcher; it does not start the forecast API. The static service worker caches interface assets, not forecast POST responses. External resources include Leaflet, Google Fonts, OSM tiles and Open-Meteo geocoding.

## API example

With the API running, this command chooses today's date in Casablanca (not the terminal's timezone):

```bash
forecast_day=$(python -c 'from datetime import datetime; from zoneinfo import ZoneInfo; print(datetime.now(ZoneInfo("Africa/Casablanca")).date().isoformat())')
curl --fail-with-body http://localhost:5000/predict \
  -H 'Content-Type: application/json' \
  --data "{\"date\":\"$forecast_day\",\"latitude\":33.5731,\"longitude\":-7.5898}"
```

For the deployed API, replace the URL with `https://weather-forcasting-chi.vercel.app/api/predict`. The deployed version currently lacks this branch's new provenance fields and stricter validation.

Captured request on 2026-12-09:

```json
{"date":"2026-12-09","latitude":33.5731,"longitude":-7.5898}
```

Actual local response excerpt (not a future guarantee):

```json
{
  "success": true,
  "data": {
    "source": "Open-Meteo",
    "forecast_time": "2026-12-09T12:00",
    "timezone": "Africa/Casablanca",
    "requested_location": {"latitude": 33.5731, "longitude": -7.5898},
    "temperature": {"air_temperature": 18.7, "feels_like": 16.2}
  }
}
```

[Full saved request](docs/example-request.json) / [response](docs/example-response.json), with retrieval timestamp and field provenance. Forecast values change between calls.

Input requires a JSON object, exact `YYYY-MM-DD` date, and finite WGS84 coordinates in latitude `[-90,90]`, longitude `[-180,180]`. Numeric coordinate strings are accepted; booleans, nulls, NaN and infinities are rejected. Valid dates run from today through +7 **calendar days in the location's timezone**, inclusive. The location timezone comes from Open-Meteo, so date-range validation requires a successful upstream response. Invalid input → **400**; unavailable/malformed upstream data, timeouts, rate limits or missing samples → **502** with a generic message. Connect/read timeouts are 5/15 seconds. Initial picker bounds allow a one-day device/location timezone difference; the API enforces the exact range.

## Checks

Offline focused checks need only the runtime requirements:

```bash
python -m unittest discover -s tests -v
```

Optional live browser check, with both servers running in another terminal:

```bash
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python tests/browser_smoke.py
```

It requests real Open-Meteo data for Casablanca's current local date, checks rendered provenance and temperature, tests coordinate and failure UI states, and checks mobile width. It refreshes the README screenshot. It blocks service workers for a fresh page. See [verification evidence and limitations](docs/VERIFICATION.md).

## Model and dependency status

`models/model_info.pkl`, `scaler_X.pkl`, `scaler_y.pkl` and `xgb_model.json` are unused by the serving path. Historical inference was moved to `experiments/legacy_xgboost.py`; its optional dependencies live in `experiments/requirements.txt`. The root requirements contain only the live app's dependencies. The original XGBoost training data/recipe, chronological test dates/locations and horizon definition could not be established, including from Git history. **MAE by horizon and persistence-baseline results: not available.** See the [audit](docs/ML_AUDIT.md), artifact hashes and dependency inventory in [provenance](docs/PROVENANCE.md).

## Attribution and reuse

Weather data: [Open-Meteo](https://open-meteo.com/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), adapted to local noon and app categories. The [free API terms](https://open-meteo.com/en/terms) restrict service access to non-commercial use. Maps: [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Geocoding: GeoNames via Open-Meteo. Bundled SVGs, location lists and model artifacts have incomplete provenance and no established reuse license; see the [full inventory](docs/PROVENANCE.md). No blanket project license has been added.

## LinkedIn copy

**Title:** Weaza Nasa | Interactive Weather Explorer with Open-Meteo

**Description:** Built and deployed a location-aware weather dashboard with JavaScript, Leaflet and a Python API on Vercel. Integrated Open-Meteo forecasts with local-time handling, explicit data provenance, input validation and upstream-failure tests. Audited a legacy XGBoost experiment and documented its reproducibility limits.
