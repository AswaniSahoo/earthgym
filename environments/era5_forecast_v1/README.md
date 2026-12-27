# era5-forecast-v1

Forecast tasks scored against ERA5 (decision 0007).

## What an item asks

A point forecast for one cell of the 64x32 grid, one variable (mean sea level pressure in Pa or 2 m
temperature in K), one 2020 init and one lead of 24, 48 or 72 h. The prompt shows the cell's ERA5
values every 6 hours over the 72 h up to the init and the ERA5 1990 to 2019 climatology at the valid
time. The reply must end with a line `ANSWER: <number>`.

720 items were drawn, 120 per variable and lead, seed 20261030, and 648 pass the gold check
(decision 0021). The held-out split keeps each ISO week of init times on one side:
`ForecastConfig(split="train")` loads 546 items and `split="test"` 102 (decision 0017).

## Reward

`era5_forecast_v1/contract.py`, a custom clipped skill score. With truth y, persistence p (the value
at the init), climatology c and forecast f, let b = min(|p - y|, |c - y|). The reward is clip((b -
|f - y|) / max(b, floor), 0, 1). Each variable's floor is the 10th percentile of b over the 720
drawn items, 28.75 Pa and 0.069 K.

A perfect forecast earns b / floor where the floor binds, so the 72 items where it did (36 per
variable, 3 of them unwinnable) failed the gold check and left the set; on the 648 that remain a
perfect forecast earns 1. Copying either baseline from the prompt earns 0.

`era5_forecast_v1/answer_line.py` reads the reply. The forecast may carry its variable's unit: K for
temperature, Pa or hPa for pressure, with hPa converted; any other unit is no answer (decision 0028).

The WeatherBench 2 rules give the area-weighted RMSE and ACC that the reports show as reference
metrics. They are not the reward.

## How to run

From the repo root, with a model behind an OpenAI-compatible server for `vf-eval`:

    uv run vf-eval era5-forecast-v1 --no-push -m <model> --env.agent.runtime.type subprocess \
      --client.base-url http://127.0.0.1:8080/v1
    uv run inspect eval src/earthgym/era5/tasks.py@era5_forecast --model <provider/model>
    uv run vf-validate era5-forecast-v1 --runtime.type subprocess   # gold and untouched, 648 valid
    uv run python -m earthgym.era5.baselines                        # the baseline rows
    uv run python -m earthgym.era5.items                            # rebuild the items

The rebuild reads about 56 MB over anonymous HTTPS (55,607,515 bytes on 2026-11-19: 1,159 store
chunks and the three stores' metadata). The store metadata is pinned by sha256, and
`reports/era5/items_v1_manifest.json` holds the file's sha256 and `fields_sha256`, a hash of every
array the builder reads, which a rebuild checks first. Baseline rows for these items, IFS HRES
included, are in `reports/era5/items_v1_baselines.md`.

## Data and licence

ERA5 and IFS HRES through WeatherBench 2, both CC BY 4.0; `era5_forecast_v1/NOTICE` carries the
attribution. The code is MIT (`LICENSE`).

## Known limits

The baseline is picked with the truth known, so where one of the two is nearly exact little skill is
left to earn (Limits in `reports/era5/items_v1_baselines.md`).

The prompt shows one cell. IFS HRES starts from a global analysis, so its 0.5555 is not a ceiling a
model can be expected to reach here. A linear rule on the same cell's history, fitted on the rest of
2020, later dates included, earns 0.1393 (`reports/era5/2026-12-23-single-cell-ridge.md`); the true
ceiling is unknown.
