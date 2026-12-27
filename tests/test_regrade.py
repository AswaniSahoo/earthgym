"""Today's graders pay the committed reward for every committed numeric answer (decision 0028).

What this proves is narrow: a stored answer, written back as the line its scorer read, earns its
stored reward. Two kinds of row are left out: samples that ended in an error, which hold no answer,
and replies to the 72 items the gold check dropped from the ERA5 draw (decision 0021). The
committed rows hold the parsed answer and not the reply, so a change in how a reply is read can
pass here. That was checked once on the full replies, in local logs that are not in git, so others
cannot repeat it (decision 0028)."""

from datetime import timedelta
from functools import cache
from pathlib import Path

import pytest
from era5_forecast_v1 import contract as era5
from era5_forecast_v1.taskset import records as era5_items
from heat_basis_v1 import contract as heat
from heat_basis_v1.taskset import records as heat_items
from ibtracs_storm_v1 import contract as ibtracs
from ibtracs_storm_v1.taskset import records as ibtracs_items

from earthgym import results
from earthgym.era5 import data as era5_data
from earthgym.era5 import items as era5_draw


def era5_pay(item: dict, reply: str, tools: bool) -> float:
    forecast = era5.answer(reply, item["variable"])
    baselines = (item["history"][-1], item["climatology"], item["floor"])
    return era5.reward(forecast, item["truth"], *baselines)


def heat_pay(item: dict, reply: str, tools: bool) -> float:
    return heat.reward(heat.answer(reply, item["question"]), item["key"])


def ibtracs_pay(item: dict, reply: str, tools: bool) -> float:
    parse = ibtracs.final_answer if tools else ibtracs.answer
    return ibtracs.reward(item["question"], parse(reply), item["key"])


def line(row: dict) -> str:
    """The stored answer as the reply gave it: alone where the row is flagged bare."""
    return row["answer"] if row.get("bare") else f"ANSWER: {row['answer']}"


ENVS = {
    "era5": (era5_items, era5_pay),
    "heat": (heat_items, heat_pay),
    "ibtracs": (ibtracs_items, ibtracs_pay),
}
GRID = (32, 64)  # latitudes and longitudes of the ERA5 items' grid
FILES = [p for env in ENVS for p in sorted(Path("reports", env, "results").glob("*.jsonl"))]


@cache
def dropped(env: str) -> set[str]:
    """The ids of the ERA5 draw that the gold check left out of the bundle; none elsewhere."""
    if env != "era5":
        return set()
    picks = era5_draw.plan(era5_draw.SEED, era5_draw.PER_GROUP, era5_data.INITS, *GRID)
    drawn = set()
    for variable, lead, k, i, j in picks:
        init = era5_data.FIRST_INIT + timedelta(hours=12 * k)
        drawn.add(f"{variable}/{init:%Y-%m-%dT%H}/{lead}h/{i}-{j}")
    kept = {item["id"] for item in era5_items()}
    assert kept < drawn
    return drawn - kept


def moved(path: Path) -> list[dict]:
    """The rows of one results file whose stored answer no longer earns its stored reward."""
    env = path.parts[1]
    records, pay = ENVS[env]
    items = {item["id"]: item for item in records()}
    head, rows = results.read(path)
    assert {r["id"] for r in rows} - set(items) <= dropped(env), "a row of an unknown item"
    assert not any(r.get("answer") or r.get("reward") for r in rows if r.get("error"))
    scored = [r for r in rows if r["id"] in items and not r.get("error")]
    assert scored
    tools = bool(head["task_args"].get("tools"))
    return [r for r in scored if pay(items[r["id"]], line(r), tools) != r["reward"]]


@pytest.mark.parametrize("path", FILES, ids=lambda p: f"{p.parts[1]}/{p.stem}")
def test_every_stored_answer_earns_its_stored_reward(path):
    assert moved(path) == []


def test_the_rows_left_out_are_the_errors_and_the_dropped_items():
    assert len(dropped("era5")) == 72
    rows = [(path.parts[1], r) for path in FILES for r in results.read(path)[1]]
    out = [r for env, r in rows if r["id"] in dropped(env)]
    assert (len(rows), len(out), sum(bool(r.get("error")) for _, r in rows)) == (22545, 73, 74)


@pytest.mark.parametrize("env", ENVS)
def test_a_row_of_an_unknown_item_fails_the_check(env, monkeypatch):
    # the second review's probe: a rewarded row whose id no item has must not go unseen
    path = next(p for p in FILES if p.parts[1] == env and "probe" not in p.name)
    head, rows = results.read(path)
    first = next(r for r in rows if r["reward"])
    changed = [r | {"id": "unknown"} if r is first else r for r in rows]
    monkeypatch.setattr(results, "read", lambda _: (head, changed))
    with pytest.raises(AssertionError, match="unknown item"):
        moved(path)


def test_the_check_reads_tools_runs_with_the_tools_parser(monkeypatch):
    # the review's probe: with a tools parser that reads nothing, the check must fail
    path = Path("reports/ibtracs/results/2026-11-02-claude-sonnet-5-5-tools-react.jsonl")
    monkeypatch.setattr(ibtracs, "final_answer", lambda reply: None)
    assert len(moved(path)) == 224  # every rewarded row
    monkeypatch.setattr(ibtracs, "final_answer", ibtracs.answer)
    assert len(moved(path)) == 180  # the rewarded bare numbers alone
