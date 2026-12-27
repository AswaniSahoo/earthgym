"""The single-cell statistical baseline (decision 0028)."""

import json

import numpy as np
import pytest

from earthgym.era5 import data, items, ridge

V = "2m_temperature"
HOUR = np.timedelta64(1, "h")
START = np.datetime64("2020-01-01T00", "h")
CELL = (1, 2)  # latitude and longitude index of the item's cell


def world(rule, n=400):
    """Made-up 24 h and 48 h subsets on a 2x3 grid: a random series every 12 h, climatology 280,
    and at 48 h a truth that is `rule` of the anomalies at the init and 24 h before it."""
    rng = np.random.default_rng(0)
    inits = START + 12 * HOUR * np.arange(n)
    shape = (n, 2, 3)
    grid = {"latitude": np.array([10.0, 20.0]), "longitude": np.array([0.0, 5.0, 10.0])}
    series = 280 + rng.normal(0, 3, shape)  # ERA5 at init + 24 h, so entry i is at init i + 2
    truth = np.full(shape, np.nan)
    truth[4:] = 280 + rule(series[2:-2] - 280, series[:-4] - 280)
    climatology = np.full(shape, 280.0)
    return {
        24: grid | {"init_time": inits, "truth": series, "climatology": climatology},
        48: grid | {"init_time": inits, "truth": truth, "climatology": climatology},
    }


def item_at(subsets, k):
    """The item issued at init k in the test cell, its history filled in every 6 h."""
    i, j = CELL
    history = [0.0] * items.HISTORY_STEPS  # the 6-hourly values between are never read
    for lag in ridge.LAGS:
        history[-1 - lag // 6] = float(subsets[24]["truth"][k - 2 - lag // 12, i, j])
    s = subsets[48]
    return {
        "variable": V,
        "lead_hours": 48,
        "init_time": str(s["init_time"][k]),
        "latitude": float(s["latitude"][i]),
        "longitude": float(s["longitude"][j]),
        "history": history,
        "climatology": 280.0,
        "truth": float(s["truth"][k, i, j]),
    }


def test_the_ridge_recovers_a_linear_rule_from_the_cells_own_past():
    subsets = world(lambda now, day_before: 0.6 * now - 0.2 * day_before)
    item = item_at(subsets, 200)
    assert ridge.forecast(item, subsets, penalty=1e-9) == pytest.approx(item["truth"], abs=1e-6)
    shrunk = ridge.forecast(item, subsets, penalty=1e9)
    assert shrunk == pytest.approx(item["climatology"], abs=1e-6)  # no weight: climatology


def test_the_fit_never_sees_the_days_around_the_item():
    subsets = world(lambda now, day_before: 0.6 * now)
    item = item_at(subsets, 200)
    want = ridge.forecast(item, subsets)
    near = abs(subsets[48]["init_time"] - subsets[48]["init_time"][200]) < ridge.GAP
    assert 0 < near.sum() < 100
    subsets[48]["truth"][near] = 1e6  # its own truth and every truth near it
    assert ridge.forecast(item, subsets) == want
    subsets[48]["truth"][~near] += 5.0  # further away the fit does look
    assert ridge.forecast(item, subsets) != want


def test_the_fit_reads_the_items_cell_alone():
    subsets = world(lambda now, day_before: 0.6 * now)
    item = item_at(subsets, 200)
    want = ridge.forecast(item, subsets)
    others = np.ones((2, 3), bool)
    others[CELL] = False
    for lead in (24, 48):
        subsets[lead]["truth"][:, others] = -1e6
    assert ridge.forecast(item, subsets) == want


def test_the_strict_fit_reads_no_value_that_another_item_is_scored_on():
    subsets = world(lambda now, day_before: 0.6 * now - 0.3 * day_before)
    item = item_at(subsets, 200)
    scored = START + 12 * HOUR * np.array([50, 301])  # two other items' valid times
    want = ridge.forecast(item, subsets, scored=scored)
    first = ridge.forecast(item, subsets)
    for lead in (24, 48):
        s = subsets[lead]
        s["truth"][np.isin(s["init_time"] + lead * HOUR, scored)] += 1000.0  # in x and in y
    assert ridge.forecast(item, subsets, scored=scored) == want
    assert ridge.forecast(item, subsets) != first  # the first estimate did read them
    subsets[48]["truth"][60] += 5.0  # the rest of the year still counts
    assert ridge.forecast(item, subsets, scored=scored) != want


def test_the_strict_fit_leaves_out_the_rows_that_touch_a_scored_value_and_no_others():
    inits = START + 12 * HOUR * np.arange(400)
    item = {"init_time": str(inits[200]), "lead_hours": 48}
    every = ridge.training_rows(item, inits)
    strict = ridge.training_rows(item, inits, scored=np.array([START + 12 * HOUR * 100]))
    # as the target of the init 48 h before it, and as an input 0 to 72 h after it
    assert list(np.flatnonzero(every & ~strict)) == [96, 100, 101, 102, 103, 104, 106]
    assert not (strict & ~every).any()


def test_the_scored_values_are_those_of_the_items_cell_and_variable():
    here = {"variable": V, "latitude": 1.0, "longitude": 2.0, "valid_time": "2020-01-05T00"}
    records = [
        here,
        here | {"valid_time": "2020-02-05T12"},
        here | {"longitude": 3.0, "valid_time": "2020-03-01T00"},
        here | {"variable": "mean_sea_level_pressure", "valid_time": "2020-04-01T00"},
    ]
    times = ridge.scored_times(records)
    assert [str(t) for t in times[ridge.place(here)]] == ["2020-01-05T00", "2020-02-05T12"]
    assert len(times) == 3


def test_paired_difference_gives_the_mean_and_its_standard_error():
    mean, se = ridge.paired([1.0, 0.5, 0.0], [0.0, 0.5, 0.5])
    assert mean == pytest.approx(1 / 6) and se == pytest.approx(
        np.std([1, 0, -0.5], ddof=1) / 3**0.5
    )


def test_the_clustered_standard_error_counts_a_repeated_item_once():
    a, b = [1.0, 0.5, 0.0, 0.25], [0.0, 0.5, 0.5, 0.0]
    alone = ridge.clustered_se(a, b, ["p", "q", "r", "s"])
    assert alone == pytest.approx(ridge.paired(a, b)[1])  # every item its own cluster
    assert ridge.clustered_se(a * 2, b * 2, ["p", "q", "r", "s"] * 2) == pytest.approx(alone)


def committed():
    records = [json.loads(line) for line in items.OUT.read_text("utf-8").splitlines()]
    return records, ridge.read(ridge.FORECASTS)


def test_the_committed_report_re_renders_from_the_committed_forecasts():
    records, forecasts = committed()
    assert [r["id"] for r in records] == list(forecasts)
    assert ridge.render(ridge.score(records, forecasts)) == ridge.REPORT.read_text("utf-8")
    assert ridge.FORECASTS.stat().st_size < 300_000


@pytest.mark.skipif(
    not all(path.exists() for path, _ in data.SUBSETS.values()),
    reason="no pinned subsets; run uv run python -m earthgym.era5.data",
)
def test_the_committed_forecasts_come_from_the_pinned_subsets():
    records, forecasts = committed()
    for name, again in ridge.fitted(records).items():
        for key, value in forecasts[name].items():
            assert again[key] == pytest.approx(value, abs=2e-4), (name, key)
