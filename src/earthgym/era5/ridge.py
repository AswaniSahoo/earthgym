"""A single-cell statistical baseline for era5-forecast-v1 (decision 0028): how far a linear rule
gets with only the numbers the prompt shows.

uv run python -m earthgym.era5.ridge   # reads data/era5/, writes the forecasts and the report

The forecast is the climatology plus a weighted sum of the cell's own past departures from it, at
the lags in LAGS. The weights come from a ridge regression on the pinned 2020 subsets, for the
item's own cell, variable and lead, over the inits at least GAP away from the item's, so no value
the fit reads overlaps the item's history or truth. The strict fit, the one reported first, also
leaves out every row that reads the truth of another item. Both use the rest of 2020, dates after
the item's included, so they are retrospective estimates.
"""

import csv
import json
import statistics
import textwrap
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from earthgym import results
from earthgym.era5 import baselines, data, items

REPORT = Path("reports/era5/2026-12-23-single-cell-ridge.md")
FORECASTS = REPORT.with_suffix(".csv")
SONNET = Path("reports/era5/results/2026-11-01-claude-sonnet-5-5.jsonl")
LAGS = (0, 12, 24, 36, 48, 72)  # hours before the init; the subsets hold ERA5 every 12 h
PENALTY = 0.02  # relative to the inputs' mean square; an audit's value, not tuned here
OTHER_PENALTIES = (0.002, 0.2)  # reported beside it, for the reader
GAP = np.timedelta64(15 * 24, "h")
HOUR = np.timedelta64(1, "h")
STRICT = {PENALTY: "ridge"} | {p: f"ridge_penalty_{p}" for p in OTHER_PENALTIES}
FIRST, LEFT_OUT = "first_estimate", "rows_left_out"


def weights(x: np.ndarray, y: np.ndarray, penalty: float) -> np.ndarray:
    """Ridge weights without an intercept, the penalty relative to the inputs' mean square."""
    gram = x.T @ x / len(x)
    ridge = penalty * np.trace(gram) / len(gram) * np.eye(len(gram))
    return np.linalg.solve(gram + ridge, x.T @ y / len(x))


def place(item: dict) -> tuple:
    """The variable and the cell: the one series an item's fit reads."""
    return item["variable"], item["latitude"], item["longitude"]


def scored_times(records: list[dict]) -> dict[tuple, np.ndarray]:
    """Per variable and cell, the valid times whose ERA5 value is an item's truth."""
    times = defaultdict(list)
    for r in records:
        times[place(r)].append(np.datetime64(r["valid_time"], "h"))
    return {key: np.array(value) for key, value in times.items()}


def training_rows(item: dict, inits: np.ndarray, scored: Sequence = ()) -> np.ndarray:
    """Which inits the item's fit uses: those at least GAP away whose inputs the subsets hold,
    less, for the strict fit, those with an input or a target at one of the scored times."""
    apart = abs(inits - np.datetime64(item["init_time"], "h")) >= GAP
    first, last = inits[0] + 24 * HOUR, inits[-1] + 24 * HOUR  # what the 24 h subset holds
    held = (inits - max(LAGS) * HOUR >= first) & (inits <= last)
    read = inits[:, None] + np.array([-lag for lag in LAGS] + [item["lead_hours"]]) * HOUR
    touched = np.isin(read, np.asarray(scored, dtype=read.dtype)).any(axis=1)
    return apart & held & ~touched


def forecast(
    item: dict, subsets: dict[int, dict], penalty: float = PENALTY, scored: Sequence = ()
) -> float:
    """The ridge forecast of one item; subsets maps each lead to its variable's arrays, and
    scored holds the valid times the fit may not read."""
    past, ahead = subsets[24], subsets[item["lead_hours"]]
    i = int(np.flatnonzero(ahead["latitude"] == item["latitude"])[0])
    j = int(np.flatnonzero(ahead["longitude"] == item["longitude"])[0])
    # ERA5 at the cell by valid time, every 12 h: the 24 h subset holds it at each init + 24 h
    series = past["truth"][:, i, j].astype(float)
    inits = ahead["init_time"].astype("datetime64[h]")
    at = (inits - inits[0]) // (12 * HOUR) - 2  # each init's place in the series
    fit = training_rows(item, inits, scored)
    normal = ahead["climatology"][fit, i, j].astype(float)
    x = np.stack([series[at[fit] - lag // 12] - normal for lag in LAGS], axis=1)
    w = weights(x, ahead["truth"][fit, i, j] - normal, penalty)
    shown = [item["history"][-1 - lag // 6] - item["climatology"] for lag in LAGS]
    return item["climatology"] + float(w @ shown)


def fitted(records: list[dict]) -> dict[str, dict]:
    """Each item's forecasts from the pinned subsets, to 4 decimals, with the number of rows the
    strict fit leaves out."""
    subsets = {
        v: {lead: data.load(*data.SUBSETS[(v, lead)]) for lead in items.LEADS}
        for v in items.VARIABLES
    }
    times, out = scored_times(records), {}
    for r in records:
        have, scored = subsets[r["variable"]], times[place(r)]
        inits = have[r["lead_hours"]]["init_time"].astype("datetime64[h]")
        lost = training_rows(r, inits).sum() - training_rows(r, inits, scored).sum()
        out[r["id"]] = (
            {name: round(forecast(r, have, p, scored), 4) for p, name in STRICT.items()}
            | {FIRST: round(forecast(r, have), 4)}
            | {LEFT_OUT: int(lost)}
        )
    return out


def read(path: Path) -> dict[str, dict]:
    """The committed forecasts by item id."""
    with path.open(encoding="utf-8", newline="") as lines:
        rows = list(csv.DictReader(lines))
    return {r["id"]: {k: float(v) for k, v in r.items() if k != "id"} for r in rows}


def write(path: Path, forecasts: dict[str, dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as out:
        table = csv.writer(out, lineterminator="\n")
        table.writerow(["id", *STRICT.values(), FIRST, LEFT_OUT])
        table.writerows([key, *row.values()] for key, row in forecasts.items())


def paired(a: list[float], b: list[float]) -> tuple[float, float]:
    """The mean of a - b, item by item, and its standard error."""
    d = [x - y for x, y in zip(a, b, strict=True)]
    return statistics.fmean(d), statistics.stdev(d) / len(d) ** 0.5


def clustered_se(a: list[float], b: list[float], clusters: list) -> float:
    """The standard error of the mean of a - b when items of one cluster may move together."""
    mean, sums = paired(a, b)[0], defaultdict(float)
    for x, y, cluster in zip(a, b, clusters, strict=True):
        sums[cluster] += x - y - mean
    n = len(sums)
    return (n / (n - 1) * sum(s * s for s in sums.values())) ** 0.5 / len(a)


def score(records: list[dict], forecasts: dict[str, dict]) -> dict:
    """Every item's reward under the ridge fits, the midpoint, IFS HRES and the committed Claude
    Sonnet 5.5 run."""
    model = {r["id"]: r["reward"] for r in results.read(SONNET)[1]}

    def paid(name: str) -> list[float]:
        return [baselines.reward(r, forecasts[r["id"]][name]) for r in records]

    return {
        "groups": [(r["variable"], r["lead_hours"]) for r in records],
        "clusters": [(r["variable"], r["init_time"]) for r in records],
        "left out": [int(forecasts[r["id"]][LEFT_OUT]) for r in records],
        "strict": {p: paid(name) for p, name in STRICT.items()},
        "first": paid(FIRST),
        "Claude Sonnet 5.5": [model[r["id"]] for r in records],
    } | {
        name: [baselines.reward(r, baselines.BASELINES[name](r)) for r in records]
        for name in ("midpoint", "IFS HRES")
    }


def render(s: dict) -> str:
    ridge, n, left_out = s["strict"][PENALTY], len(s["groups"]), s["left out"]
    model, midpoint = s["Claude Sonnet 5.5"], s["midpoint"]

    def row(name: str, paid: list[float]) -> str:
        se = statistics.stdev(paid) / n**0.5
        return f"| {name} | {statistics.fmean(paid):.4f} | {se:.4f} |"

    def against(name: str, a: list[float], b: list[float]) -> str:
        (mean, se), wide = paired(a, b), clustered_se(a, b, s["clusters"])
        low, high = mean - 2 * wide, mean + 2 * wide
        verdict = "a difference" if low * high > 0 else "no clear difference"
        cells = f"{mean:+.4f}", f"{se:.4f}", f"{wide:.4f}", f"{low:+.4f} to {high:+.4f}"
        return f"| {name} | {' | '.join(cells)} | {verdict} |"

    lines = [
        "# era5-forecast-v1: what one cell's history is worth to a linear rule",
        "",
        "Dated 2026-12-23, decision 0028. Written by `uv run python -m earthgym.era5.ridge` from",
        "the bundled items and the pinned WeatherBench 2 subsets (`src/earthgym/era5/data.py`,",
        "SUBSETS).",
        "",
        textwrap.fill(
            "The forecast is the climatology plus a weighted sum of the cell's departures from it "
            f"{', '.join(map(str, LAGS[:-1]))} and {LAGS[-1]} h before the init, all numbers the "
            "prompt shows. The weights are fitted by ridge regression for each item, at its own "
            f"cell, variable and lead, on the 2020 inits at least {GAP // (24 * HOUR)} days away "
            f"from the item's. Penalty {PENALTY}, the value an audit on 2026-12-22 had "
            "already used on these items; it was not tuned here. No random draw.",
            width=100,
        ),
        "",
        "There are two fits, and both are retrospective: they use the rest of 2020, dates after",
        "the item's included, so nobody could have issued these forecasts in 2020.",
        "",
        "- The single-cell ridge leaves out every training row with an input or a target that is",
        "  the truth of another scored item at the same cell and variable. It was chosen as",
        "  the reported number before it was computed.",
        "- The first estimate, computed before that, leaves none of them out:",
        f"  {sum(k > 0 for k in left_out)} of its {n} fits read another item's truth, "
        f"{sum(left_out)} training rows in all.",
        "",
        "## Mean reward",
        "",
        f"All {n} items; SE is the standard error of the mean over items.",
        "",
        "| forecast | mean reward | SE |",
        "|---|---|---|",
        row("midpoint of persistence and climatology", midpoint),
        row("Claude Sonnet 5.5 (`2026-11-01-claude-sonnet-5-5.md`)", model),
        row("single-cell ridge", ridge),
        row("single-cell ridge, first estimate", s["first"]),
        row("IFS HRES", s["IFS HRES"]),
        "",
        "## Item by item",
        "",
        f"The plain SE treats the {n} items as independent. They are not: items of one",
        "variable and init share weather, so the clustered SE counts the",
        f"{len(set(s['clusters']))} pairs of variable and init. The range is two clustered SEs",
        "either side of the mean. Where it holds 0, no clear difference was detected, which is",
        "not evidence that the two are equal.",
        "",
        "| comparison | mean | SE | clustered SE | range | reading |",
        "|---|---|---|---|---|---|",
        against("ridge minus midpoint", ridge, midpoint),
        against("ridge minus Claude Sonnet 5.5", ridge, model),
        against("Claude Sonnet 5.5 minus midpoint", model, midpoint),
        against("first estimate minus midpoint", s["first"], midpoint),
        "",
        f"The forecasts are in `{FORECASTS.name}`, one row an item, with the",
        "number of rows its strict fit left out, so the paired errors can be computed again.",
        "The items and the reward rule are in `environments/era5_forecast_v1/`, and Sonnet's",
        "rewards in `results/`.",
        "",
        "## Per variable and lead",
        "",
        "| variable | lead h | n | midpoint | single-cell ridge | IFS HRES |",
        "|---|---|---|---|---|---|",
    ]
    for group in dict.fromkeys(s["groups"]):
        at = [k for k, g in enumerate(s["groups"]) if g == group]
        cells = [statistics.fmean(p[k] for k in at) for p in (midpoint, ridge, s["IFS HRES"])]
        shown = " | ".join(f"{c:.3f}" for c in cells)
        lines.append(f"| {group[0]} | {group[1]} | {len(at)} | {shown} |")
    lines += ["", "## Other penalties", ""]
    lines += ["| penalty | mean reward | minus midpoint | clustered SE |", "|---|---|---|---|"]
    for p, paid in sorted(s["strict"].items()):
        mean, wide = paired(paid, midpoint)[0], clustered_se(paid, midpoint, s["clusters"])
        lines.append(f"| {p} | {statistics.fmean(paid):.4f} | {mean:+.4f} | {wide:.4f} |")
    lines += [
        "",
        "## Limits",
        "",
        "- The gain over the midpoint is small and depends on the penalty (the table above).",
        "- It is one simple rule, so it bounds nothing from above: a model trained on more",
        "  years, or a nonlinear one, may get more out of one cell. The ceiling is UNKNOWN.",
        "- The strict fit leaves out scored values, not scored weather: the hours around them",
        "  still carry it.",
        "- IFS HRES starts from a global analysis, which the prompt does not show, so its reward",
        "  says what the weather allowed, not what this prompt allows.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    records = [json.loads(line) for line in items.OUT.read_text("utf-8").splitlines()]
    write(FORECASTS, fitted(records))
    REPORT.write_text(render(score(records, read(FORECASTS))), "utf-8")
    print(f"{len(records)} items scored, written to {REPORT} and {FORECASTS}")


if __name__ == "__main__":
    main()
