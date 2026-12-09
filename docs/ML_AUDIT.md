# XGBoost experiment audit

## Conclusion

The original XGBoost experiment cannot be reproduced from the available repository and reachable Git history. It remains **unverified** and does not serve the live or local weather interface. No training, backtest, MAE, or improvement over persistence is claimed.

## Evidence inspected

- Current tracked files contain inference code and four artifacts, but no training script, notebook, source observations, train/test split, or evaluation output tied to those artifacts.
- `git rev-list --objects --all` finds an older `ML1-ML2.ipynb` and `environment_data_2023.csv`. They were removed in `334b9f6`; inspect them without changing the working tree:

  ```bash
  git show '334b9f6^:ML1-ML2.ipynb' > /tmp/weather-old-notebook.ipynb
  git show '334b9f6^:environment_data_2023.csv' > /tmp/weather-old-data.csv
  ```

- That notebook uses Random Forest, Gradient Boosting and Linear Regression, not XGBoost. It uses `year`, `sin_day`, `cos_day` and predicts same-date environmental columns. The CSV has 365 daily rows in 2023, descriptive column names, no latitude/longitude, no documented location, acquisition method, observation availability timestamps, or data license. Its origin (observed, simulated, or derived) cannot be established. Its seasonal patterns are not evidence of real observations.
- The bundled XGBoost JSON reports version **3.0.2**, **14 input features**, **36 targets**, **3,600 trees**. These are artifact metadata, not independently verified training results.
- The metadata lists calendar inputs: day of year, month, year, day of week, weekend, hour, and sine/cosine encodings of day of year/month/day of week/hour. Coordinates are **not input features**. `lat` and `lon` are among the output targets. Inference accepts coordinates only for formatting the result.
- Targets include `Tair_f_inst`, `Qair_f_inst`, `Psurf_f_inst`, `Rainf_tavg`, `Snowf_tavg`, `Wind_f_inst` and soil/surface variables. Names resemble environmental products but do not establish a provider or dataset license.
- The historical conversion asks for `U_f_inst` and `V_f_inst`, which are absent from the metadata targets, so it would default wind components to zero. This code has not been validated as a scientific conversion.
- `experiments/legacy_xgboost.py` preserves the inference functions formerly in `weather_model_server.py`. `load_model()` is not called by any serving entry point. The scalers were not deserialized for this audit. The basic metadata pickle was inspected for object-construction opcodes before reading; the model JSON was read as JSON.

## Requested evaluation status

| Item | Status |
| --- | --- |
| Original training data and location identities | Unavailable for the bundled XGBoost artifacts |
| Original training recipe and dependency lock | Unavailable |
| Forecast issuance rule, target observation timestamp, horizon | Not documented |
| Chronological held-out test dates and locations | Not established |
| MAE by horizon, including persistence MAE | Not measured; no valid test set |
| Accuracy relative to persistence | Unverified |

No MAE can be responsibly computed by running the frozen model on unknown or potentially overlapping training data. The older notebook's stored metrics are not XGBoost results and do not establish forecast skill.

## What would make a future experiment reproducible

Obtain the matching licensed dataset, station/grid identities, units, acquisition script, availability timestamps and training recipe. Define one target, for example air temperature in °C at local noon, with explicit issue times and 1–7 day horizons. Use calendar features known at issue time and only observations published by that issue time; never use future realized weather as features. Fit preprocessing on training data only. Split chronologically, keep final dates untouched by tuning, and prevent overlapping target dates from crossing the split. Compare every horizon to the latest temperature available at issue time (persistence). Publish MAE in °C for both methods, sample counts, exact issue/test dates, coordinates, missing-data rules, data hashes, seed and environment. This is a proposed protocol, not an executed experiment.
