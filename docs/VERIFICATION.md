# Verification report — 2026-12-09

## Outcome

The local review branch serves a real Open-Meteo forecast through the existing interactive dashboard. The updated interface labels source, valid local time, requested coordinates and illustrative calculations. The existing deployed API was checked read-only; this branch has not been pushed or deployed.

Story verified: coordinates/date in the browser → Flask `/predict` → Open-Meteo hourly API → JSON with provenance → rendered local-noon weather.

| Boundary | Evidence |
| --- | --- |
| Clean runtime setup | Created `.venv` with Python 3.12.3; installed `requirements.txt` successfully; `python -m pip check` reports `No broken requirements found.` No ML packages needed. |
| Local launch | `python start_weather_app.py` started Flask at localhost:5000 and static site at localhost:8080. Browser reached both with the app's CSP enabled. |
| Real upstream request | `POST /predict` with date `2026-12-09`, latitude `33.5731`, longitude `-7.5898` returned HTTP 200. No response mocking in this success path. |
| Response | `source: Open-Meteo`, `forecast_time: 2026-12-09T12:00`, `timezone: Africa/Casablanca`; temperature 18.7°C and apparent temperature 16.2°C. [Full saved response](example-response.json) retrieved at `2026-12-09T19:20:21.394164+00:00`. These are provider outputs, not measured observations or ML evaluation results. |
| Browser render | Headless Chromium rendered 19°C and the Open-Meteo/Casablanca/date/coordinate attribution. [Screenshot](weather-dashboard.png) captures a real successful response. No uncaught JavaScript page errors. |
| Browser failures | Invalid latitude 91 blocked with a coordinate error; an injected HTTP 502 exercised the failure UI while preserving the successful forecast's original time/location label. |
| Mobile | Browser check at 390×844 verifies document width does not exceed viewport width. Fixed the navigation overflow found during the first check. |
| Vercel handler locally | Offline tests run the actual `api.predict.handler` in an HTTP server and compare status/body to Flask for valid and invalid inputs; both return 502 on simulated upstream timeout. |
| Existing production | Vercel deployment `dpl_drmFwak4q5R3w84NHFPRGMD1M6fx`, commit `d29b5d50b941e7c51a7c464581e5cd7581c9dbc6`, status READY. Its alias is `weather-forcasting-chi.vercel.app`. GET `/api/predict` returned healthy/Open-Meteo; POST for the same date/coordinates returned success, local-noon Casablanca, 18.7°C / 16.2°C. Existing production has no new `source`/`field_sources` response fields. |

## Executed checks

- `python -m unittest discover -s tests -v`: **10 tests passed**. Offline fixtures cover exact ISO date format, impossible dates, missing/non-object bodies, null/bool/out-of-range/non-finite coordinates, exact noon selection, API timezone and wind units, local dates east/west of UTC, the New York DST transition, inclusive +7/exclusive +8 calendar-day boundaries, missing/null/short/non-finite upstream fields, HTTP failures, timeouts, connection failures and invalid upstream JSON. Local and Vercel transport contracts are compared.
- `python tests/browser_smoke.py`: **PASS** with a real upstream forecast for Casablanca on 2026-12-09, source/time/temperature checks, invalid-coordinate and error states, 390px mobile width and no uncaught JavaScript errors. Browser verification alone installs `requirements-dev.txt`; Playwright is not needed to run the app.
- `node --check 'weaza nasa/app.js'`: passed. Node was used only for this syntax check, not to build or run the application.
- `python -m pip check`: passed. [Observed dependency versions](verification-environment.txt).
- `git diff --check`: passed after removing trailing whitespace.

An initial browser test wait used Playwright's string-evaluation polling, which the site's CSP rejected. Replaced that test wait with locator assertions; the application CSP did not need weakening. Initial mobile overflow was fixed and the final browser check passed.

## Actual ML results

**None.** The original XGBoost training experiment could not be reproduced. No chronological held-out test dates or locations, target/horizon definition, persistence-baseline comparison, or per-horizon MAE can be established for the bundled model. See [audit evidence](ML_AUDIT.md). Weather API temperatures above must not be presented as model-evaluation metrics.

## Remaining unverified

- The new code has not been built/deployed on Vercel. Production verification applies only to the existing deployment; local tests exercise the changed serverless handler.
- Original XGBoost training lineage, scaler compatibility, inference quality, matching dataset, training environment and redistribution rights remain unknown. Loading artifacts successfully would not resolve those gaps.
- Provider forecast accuracy is not evaluated against observations. Missing samples result in a 502 rather than fabricated weather; there is no retry, cache, or alternate-provider fallback.
- Bundled SVG and location-list authorship/reuse permissions remain unresolved; see [provenance](PROVENANCE.md).
- Browser verification covered Chromium desktop and one mobile viewport, not Safari/Firefox, device geolocation permissions, exhaustive city search, screen-reader behavior or existing service-worker upgrade behavior. Browser smoke tests block service workers for a fresh interface. The cache version was bumped for upgraded clients.
- Runtime and browser checks require access to Open-Meteo and external CDN/map services. This is a personal demonstration using the free API; any commercial/promotional reuse must be checked against the provider's service terms.
