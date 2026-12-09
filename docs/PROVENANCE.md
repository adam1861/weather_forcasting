# Data, asset and artifact provenance

This inventory records evidence available in the repository. No project-wide license was present at audit time; this update does not grant rights to third-party or unknown-origin material. Obtain missing author/provider permissions before republishing or reusing those items.

| Material | Origin / use | Reuse terms and gaps |
| --- | --- | --- |
| Open-Meteo hourly forecast data, including the saved response and screenshot | Retrieved at runtime from `api.open-meteo.com/v1/forecast`; served by both API paths | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), credit [Open-Meteo](https://open-meteo.com/). App selects local noon, rounds values and derives categories/scores. [Free endpoint terms](https://open-meteo.com/en/terms) restrict use to non-commercial purposes and impose rate limits; commercial/promotional use requires checking the appropriate plan. Data licensing and service access terms are separate. |
| Geocoding results | Open-Meteo geocoding API, backed by GeoNames; used by city search, not by the forecasting model | [Geocoding attribution](https://open-meteo.com/en/docs/geocoding-api): GeoNames under CC BY 4.0. Footer credits GeoNames via Open-Meteo. |
| OpenStreetMap map tiles | Runtime `*.tile.openstreetmap.org`; no tiles bundled in source | Credit OpenStreetMap contributors; database under [ODbL](https://www.openstreetmap.org/copyright). Follow the [tile usage policy](https://operations.osmfoundation.org/policies/tiles/); no bulk/offline tile collection. |
| Leaflet 1.9.4 JS/CSS and marker images | Loaded from unpkg CDN with integrity checks for JS/CSS; `leaflet.css` is only a CDN import | [BSD 2-Clause license](https://github.com/Leaflet/Leaflet/blob/v1.9.4/LICENSE). Retain upstream notices when redistributing library files. |
| Inter font | Loaded from Google Fonts; not bundled | [SIL Open Font License 1.1](https://github.com/rsms/inter/blob/master/LICENSE.txt). |
| `weaza nasa/data/**/*.json` plus country/city fallback arrays in `app.js` | Bundled country/city/region name lists, first present under website directories in `334b9f6`; not weather observations or ML training data | No source citation, generation recipe, or explicit license found. Provider/authorship and reuse permission unverified. Percent-encoded and spaced US paths duplicate some records; retained for compatibility. |
| `weaza nasa/assets/icons/*.svg`, manifest, layout/styles and landing page | Existing repository UI material; introduced with the website in `334b9f6` | No creator/source/license record found for SVGs or original layout. Do not assume public domain or assign a third-party license. `placeholder.txt` is a placeholder, not a dataset. |
| `models/*` | Bundled artifacts introduced in `334b9f6`; absent training provenance; not read by either forecast path | No model license, matching dataset license, or permission record found. Retained only as an unverified historical experiment. Do not assume NASA ownership or unrestricted reuse from variable names or the project name. Pickle/joblib files can execute code when loaded; load only trusted artifacts. |
| Deleted historical CSV/notebook | `334b9f6^:environment_data_2023.csv` and `ML1-ML2.ipynb` | No documented provider, location, license, or observation lineage. Not restored to current source or used to claim model results. See [ML audit](ML_AUDIT.md). |
| `docs/weather-dashboard.png` | Screenshot of this branch's local interface using a real Open-Meteo response, 2026-12-09 | Contains the UI assets above and an OSM map. Keep visible attribution and the source/date context; their underlying terms still apply. |

## Model inventory

All four files are unused by the weather-serving path. The optional `experiments/legacy_xgboost.py:load_model()` expects them together, relative to the repository root. `WEATHER_XGB_MODEL_PATH` overrides only the JSON path. There is no supported ML forecast endpoint.

| File | Intended historical role | SHA-256 |
| --- | --- | --- |
| `models/model_info.pkl` | Feature/target lists and XGBoost parameters | `ddc49a301416049326a7ecdef251f16d9844ebfb5bf87178c28fa64a031307bd` |
| `models/scaler_X.pkl` | Input standardization | `9995fa1e832211fbfec0075403559b18008243ac1b1326f88d497ea28ab6f7f4` |
| `models/scaler_y.pkl` | Target inverse scaling | `b833e0e409baf5c90774e8f1ab5a2173d1f207ae0093403d88efe4ad2cc7d680` |
| `models/xgb_model.json` | Multi-output regression artifact | `ac8bb48cc72e7fb4f23847070d8082e3f0afb8580488a1d2dd0daac5c86fc7cf` |

## Dependency inventory

- `requirements.txt`: Flask and Flask-Cors for the local HTTP API; requests for Open-Meteo in both handlers; tzdata as an IANA timezone fallback for Python `zoneinfo`. Vercel installs the root requirements, although its handler itself uses only requests, zoneinfo and the standard library. Werkzeug is a transitive Flask dependency.
- `experiments/requirements.txt`: NumPy, pandas, joblib, scikit-learn and XGBoost CPU are only for optional historical inference. NumPy is also used by the unused `weather_calculations.py`. They are not runtime weather dependencies. Version ranges do not reconstruct the original training environment.
- Python's standard library serves static files and runs the tests. No Node install or build is needed. Leaflet/Inter are browser CDN dependencies. Playwright is optional browser verification tooling, not a deployed dependency.
