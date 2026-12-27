# era5-forecast-v1: what one cell's history is worth to a linear rule

Dated 2026-12-23, decision 0028. Written by `uv run python -m earthgym.era5.ridge` from
the bundled items and the pinned WeatherBench 2 subsets (`src/earthgym/era5/data.py`,
SUBSETS).

The forecast is the climatology plus a weighted sum of the cell's departures from it 0, 12, 24, 36,
48 and 72 h before the init, all numbers the prompt shows. The weights are fitted by ridge
regression for each item, at its own cell, variable and lead, on the 2020 inits at least 15 days
away from the item's. Penalty 0.02, the value an audit on 2026-12-22 had already used on these
items; it was not tuned here. No random draw.

There are two fits, and both are retrospective: they use the rest of 2020, dates after
the item's included, so nobody could have issued these forecasts in 2020.

- The single-cell ridge leaves out every training row with an input or a target that is
  the truth of another scored item at the same cell and variable. It was chosen as
  the reported number before it was computed.
- The first estimate, computed before that, leaves none of them out:
  93 of its 648 fits read another item's truth, 660 training rows in all.

## Mean reward

All 648 items; SE is the standard error of the mean over items.

| forecast | mean reward | SE |
|---|---|---|
| midpoint of persistence and climatology | 0.1175 | 0.0104 |
| Claude Sonnet 5.5 (`2026-11-01-claude-sonnet-5-5.md`) | 0.1277 | 0.0102 |
| single-cell ridge | 0.1393 | 0.0104 |
| single-cell ridge, first estimate | 0.1391 | 0.0103 |
| IFS HRES | 0.5555 | 0.0147 |

## Item by item

The plain SE treats the 648 items as independent. They are not: items of one
variable and init share weather, so the clustered SE counts the
521 pairs of variable and init. The range is two clustered SEs
either side of the mean. Where it holds 0, no clear difference was detected, which is
not evidence that the two are equal.

| comparison | mean | SE | clustered SE | range | reading |
|---|---|---|---|---|---|
| ridge minus midpoint | +0.0218 | 0.0101 | 0.0101 | +0.0016 to +0.0421 | a difference |
| ridge minus Claude Sonnet 5.5 | +0.0116 | 0.0100 | 0.0102 | -0.0088 to +0.0321 | no clear difference |
| Claude Sonnet 5.5 minus midpoint | +0.0102 | 0.0085 | 0.0088 | -0.0074 to +0.0278 | no clear difference |
| first estimate minus midpoint | +0.0216 | 0.0100 | 0.0101 | +0.0014 to +0.0419 | a difference |

The forecasts are in `2026-12-23-single-cell-ridge.csv`, one row an item, with the
number of rows its strict fit left out, so the paired errors can be computed again.
The items and the reward rule are in `environments/era5_forecast_v1/`, and Sonnet's
rewards in `results/`.

## Per variable and lead

| variable | lead h | n | midpoint | single-cell ridge | IFS HRES |
|---|---|---|---|---|---|
| mean_sea_level_pressure | 24 | 100 | 0.178 | 0.204 | 0.709 |
| mean_sea_level_pressure | 48 | 114 | 0.102 | 0.120 | 0.701 |
| mean_sea_level_pressure | 72 | 110 | 0.088 | 0.107 | 0.622 |
| 2m_temperature | 24 | 106 | 0.134 | 0.172 | 0.342 |
| 2m_temperature | 48 | 109 | 0.128 | 0.123 | 0.528 |
| 2m_temperature | 72 | 109 | 0.081 | 0.118 | 0.430 |

## Other penalties

| penalty | mean reward | minus midpoint | clustered SE |
|---|---|---|---|
| 0.002 | 0.1411 | +0.0236 | 0.0106 |
| 0.02 | 0.1393 | +0.0218 | 0.0101 |
| 0.2 | 0.1271 | +0.0096 | 0.0090 |

## Limits

- The gain over the midpoint is small and depends on the penalty (the table above).
- It is one simple rule, so it bounds nothing from above: a model trained on more
  years, or a nonlinear one, may get more out of one cell. The ceiling is UNKNOWN.
- The strict fit leaves out scored values, not scored weather: the hours around them
  still carry it.
- IFS HRES starts from a global analysis, which the prompt does not show, so its reward
  says what the weather allowed, not what this prompt allows.
