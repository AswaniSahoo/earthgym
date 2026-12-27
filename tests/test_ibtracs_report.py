import json

import pytest
from ibtracs_storm_v1 import contract
from inspect_ai import eval
from inspect_ai.model import ModelOutput, ModelUsage, get_model

from earthgym.ibtracs import report, tasks


def item(question, sid, rows, key):
    return {"id": f"{question}/{sid}", "sid": sid, "season": 2021, "name": "TEST"} | {
        "question": question,
        "rows": [[f"2021-08-26 {t}:00", s, w, 1000] for t, s, w in rows],
        "key": key,
    }


ITEMS = [
    # ACE: 00:00 SS 40 and 12:00 TS 50 count, 0.41; every row adds the 15:00 60 (0.77); ignoring
    # status adds the 18:00 EX 40 (0.57); TS and HU only drops the SS row (0.25)
    item(
        "ace",
        "A",
        [("00:00", "SS", 40), ("12:00", "TS", 50), ("15:00", "TS", 60), ("18:00", "EX", 40)],
        0.41,
    ),
    # peak category 1 from the HU row; the EX row's 100 kt would make it 3
    item("peak_category", "B", [("06:00", "HU", 70), ("12:00", "EX", 100)], 1),
    # hours: 06:00 and 12:00 count, 12; the 09:00 row would make every HU row 18
    item(
        "hurricane_hours", "C", [("06:00", "HU", 70), ("09:00", "HU", 70), ("12:00", "HU", 70)], 12
    ),
]


def test_careless_readings_fall_into_each_trap():
    assert report.careless(ITEMS[0]) == {
        "ACE over every row": 0.8,
        "ACE ignoring status": 0.6,
        "ACE from TS and HU only": 0.2,  # 0.25 rounded half to even
    }
    assert report.careless(ITEMS[1]) == {
        "category ignoring status": 3,
        "category from synoptic rows only": 1,
        "category by the mph thresholds": 0,  # 70 kt is under 74, the mph floor of category 1
    }
    landfall = item("peak_category", "J", [("06:00", "HU", 90), ("17:45", "HU", 96)], 3)
    assert report.careless(landfall)["category from synoptic rows only"] == 2


def test_hours_readings_split_on_a_track_with_two_hurricane_spells():
    rows = [("00:00", "HU", 70), ("03:00", "HU", 70), ("06:00", "TS", 60)]
    rows += [("09:00", "TS", 60), ("12:00", "HU", 70), ("15:00", "TS", 60)]
    two = item("hurricane_hours", "K", rows, 12)  # 00:00 and 12:00 count
    assert report.careless(two) == {
        "hours over every HU row": 18,
        "each row's status holds until the next row": 9,  # 3 + 3 + 3
        "elapsed time of each hurricane spell": 3,  # 00:00 to 03:00, then 12:00 to 12:00
    }


def test_best_constant_is_the_single_answer_right_most_often():
    keys = zip("DEF", (1, 1, 3), strict=True)
    rows = [item("peak_category", s, [("06:00", "HU", 70)], k) for s, k in keys]
    assert report.best_constant(rows) == (1, pytest.approx(2 / 3))
    keys = zip("GHI", (0.16, 0.17, 0.9), strict=True)
    ace = [item("ace", s, [("06:00", "TS", 40)], k) for s, k in keys]
    assert report.best_constant(ace) == (0.2, pytest.approx(2 / 3))  # within 0.05 of 0.16, 0.17


@pytest.fixture(scope="module")
def log(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("storm")
    path = tmp / "items.jsonl"
    path.write_text("".join(json.dumps(i) + "\n" for i in ITEMS), encoding="utf-8")
    outputs = []
    replies = ("Adding every row.\nANSWER: 0.8", "This is Hurricane Test.\nANSWER: 1", "A day.")
    for text in replies:
        out = ModelOutput.from_content("mockllm/model", text)
        out.usage = ModelUsage(input_tokens=200, output_tokens=100)
        outputs.append(out)
    model = get_model("mockllm/model", custom_outputs=outputs)
    task = tasks.ibtracs_storm(path=str(path))
    return eval(task, model=model, log_dir=str(tmp), display="none", max_connections=1)[0]


def test_summary_scores_each_question_and_names_the_traps_the_misses_fell_into(log):
    s = report.summarize(log, ITEMS)
    assert (s["n"], s["parse_failures"], s["errors"]) == (3, 1, 0)
    assert s["reward"] == pytest.approx(1 / 3)
    by = {r["question"]: r for r in s["questions"]}
    assert (by["ace"]["accuracy"], by["peak_category"]["accuracy"]) == (0.0, 1.0)
    assert by["ace"]["traps"] == {
        "ACE over every row": 1,
        "ACE ignoring status": 0,
        "ACE from TS and HU only": 0,
    }
    assert s["cost"] == pytest.approx((600 * 2 + 300 * 10) / 1e6)


def test_render_lists_the_model_the_constant_and_the_careless_readings(log):
    text = report.render(report.summarize(log, ITEMS))
    assert "| ace | model | 1 | 0.000 |" in text
    assert "| ace | ACE over every row | 1 | 0.000 |" in text
    assert "| peak_category | best constant (1) | 1 | 1.000 |" in text
    assert "## Limits" in text
    # a careless reading right on most items means the question tests something else
    line = "- peak_category: 'category from synoptic rows only' is right on 1 of 1 items"
    assert line in text and "reading the Saffir-Simpson scale" in text
    assert "- ace: '" not in text


def summary(reward, accuracies, traps=None, explained=None):
    questions = [
        {"question": q, "n": 100, "accuracy": a, "traps": (traps or {}).get(q, {})}
        | {"explained": (explained or {}).get(q, 0)}
        for q, a in accuracies.items()
    ]
    return {"model": "m/x", "n": 300, "reward": reward, "questions": questions} | {
        "ids": list(range(300)),
        "recognized": 2,
        "recognized_what": "name the storm or its season",
    }


def test_pair_report_puts_both_runs_side_by_side_with_a_plain_rl_line():
    shown = summary(0.997, {"ace": 0.99, "peak_category": 1.0, "hurricane_hours": 1.0})
    traps = {"ace": {"ACE over every row": 30}}
    hidden = summary(0.6, {"ace": 0.4, "peak_category": 0.9, "hurricane_hours": 0.5}, traps)
    text = report.render_pair(shown, hidden)
    assert "| ace | 100 | 0.990 | 0.400 |" in text and "| all | 300 | 0.997 | 0.600 |" in text
    assert "| ace | ACE over every row | 30 |" in text
    assert "almost no signal" in text and "room to learn" in text
    close = report.render_pair(shown, summary(0.98, {"ace": 0.97}))
    assert "0.970 hidden: a difference of 0.020." in close and "room to learn" not in close


def test_pair_report_counts_the_matching_misses_per_question():
    shown = summary(0.997, {"ace": 0.99, "hurricane_hours": 1.0})
    traps = {"hurricane_hours": {"each row's status holds until the next row": 41}}
    hidden = summary(0.56, {"ace": 0.99, "hurricane_hours": 0.13}, traps, {"hurricane_hours": 57})
    text = report.render_pair(shown, hidden)
    assert "- ace: 0.990 with the rules shown, 0.990 hidden: a difference of 0.000." in text
    assert "57 of the 87 misses equal the answer of a careless reading" in text
    # what was seen, not how the model got there
    assert "one possible explanation" in text and "fills in" not in text
    assert "rounded to whole hours before they are compared" in text
    assert "an untested guess" in text and "in a few steps" in text
    assert "constant offset" not in text  # the misses run from 30 hours short to 57 too long
    assert "room to learn" not in text
    assert "name the storm or its season: 2 of 300 with the rules shown, 2 hidden" in text


def test_summary_counts_replies_that_name_the_storm_and_reads_the_rules_flag(log):
    s = report.summarize(log, ITEMS)
    assert (s["recognized"], s["rules"]) == (1, True)
    assert sorted(s["ids"]) == sorted(i["id"] for i in ITEMS)  # the pair report checks these
    assert s["questions"][0]["explained"] == 1  # the ACE miss equals a careless reading
    assert "1 of 3 replies name the storm or its season" in report.render(s)


def test_a_rules_hidden_log_says_so_in_its_report(tmp_path):
    path = tmp_path / "items.jsonl"
    path.write_text(json.dumps(ITEMS[1]) + "\n", encoding="utf-8")
    model = get_model("mockllm/model", custom_outputs=[ModelOutput.from_content("m", "ANSWER: 1")])
    task = tasks.ibtracs_storm(path=str(path), rules=False)
    hidden = eval(task, model=model, log_dir=str(tmp_path), display="none")[0]
    text = report.render(report.summarize(hidden, ITEMS))
    assert text.startswith("# ibtracs-storm-v1 on model (rules hidden)")
    assert "the rules-shown run is the control" in text and "not run here" not in text


def tools_log(tmp_path):
    """Three tools-mode samples in turn: a query and the number alone (right); a failed query,
    a query and a wrong answer line; and one that queries until the turn limit, its last reply
    carrying a right answer line."""
    order = [ITEMS[1], ITEMS[2], ITEMS[0]]
    path = tmp_path / "items.jsonl"
    path.write_text("".join(json.dumps(i) + "\n" for i in order), encoding="utf-8")

    def call(name, args, content=None):
        return ModelOutput.for_tool_call("mockllm/model", name, args, content=content)

    def text(reply):
        return ModelOutput.from_content("mockllm/model", reply)

    def outputs():
        sql = "SELECT max(wind) FROM track WHERE status = 'HU'"
        yield call("query", {"sql": sql}, content="Hurricane Test peaked at 70 kt.")
        yield text("1")
        yield call("query", {"sql": "SELEC 1"})
        yield call("query", {"sql": "SELECT count(*) FROM track"})
        yield text("ANSWER: 18")
        while True:
            yield call("query", {"sql": "SELECT 1"}, content="ANSWER: 0.4")

    model = get_model("mockllm/model", custom_outputs=outputs())
    task = tasks.ibtracs_storm(path=str(path), tools=True)
    return eval(task, model=model, log_dir=str(tmp_path), display="none", max_samples=1)[0]


def test_a_tools_mode_log_records_how_each_item_used_the_tool(tmp_path):
    log = tools_log(tmp_path)
    rows = {r["id"]: r for r in report.rows(log, ITEMS)}
    peak, hours, ace = (rows[i["id"]] for i in (ITEMS[1], ITEMS[2], ITEMS[0]))
    assert (peak["reward"], hours["reward"], ace["reward"]) == (1.0, 0.0, 1.0)
    assert (peak["queries"], peak["query_errors"], peak["limit"], peak["bare"]) == (
        1,
        0,
        None,
        True,
    )
    assert (hours["queries"], hours["query_errors"], hours["limit"], hours["bare"]) == (
        2,
        1,
        None,
        False,
    )
    assert (ace["queries"], ace["limit"], ace["bare"]) == (14, "turn", False)
    assert (peak["tool_turns"], hours["tool_turns"], ace["tool_turns"]) == (1, 2, 14)
    # the storm's name is looked for in everything the model wrote, not in the final reply only
    assert (peak["recognized"], hours["recognized"]) == (True, False)


def test_a_tools_mode_report_says_how_the_tool_was_used(tmp_path):
    s = report.summarize(tools_log(tmp_path), ITEMS)
    assert (s["tools"], s["rules"]) == (True, False)
    assert s["tool_use"] == {
        "queries": 17,
        "median": 2,
        "max": 14,
        "none": 0,
        "multi_turn": 2,
        "errors": 1,
        "items_with_errors": 1,
        "limit": 1,
        "limit_paid": 1,
        "bare": 1,
    }
    text = report.render(s)
    assert text.startswith("# ibtracs-storm-v1 on model (tools mode)")
    assert "with each storm's rows behind the query tool" in text
    assert "## Tool use" in text and "17 queries in all, a median of 2 an item" in text
    assert "2 of 3 items queried in more than one turn" in text
    # an item stopped by the limit is scored on its last reply, which may be right (M2)
    assert "1 of 3 items stopped at a limit before a final reply" in text
    assert "scored on their last reply (1 right)" in text
    assert "1 of 3 final replies were the number alone" in text
    assert "1 of 3 transcripts name the storm or its season" in text
    assert "rules-hidden run, with the rows in the prompt, is the comparison" in text
    assert "this run is the control" not in text


def test_a_prompt_run_summary_has_no_tool_fields(log):
    s = report.summarize(log, ITEMS)
    assert "tools" not in s and "tool_use" not in s  # the published summaries stay as they are
    assert all("queries" not in r for r in report.rows(log, ITEMS))


def test_tools_report_sets_the_tool_run_beside_both_prompt_runs():
    trap = "elapsed time of each hurricane spell"
    shown = summary(0.997, {"ace": 0.99, "peak_category": 1.0, "hurricane_hours": 1.0})
    hidden = summary(
        0.703,
        {"ace": 0.99, "peak_category": 0.99, "hurricane_hours": 0.13},
        traps={"hurricane_hours": {trap: 48}},
    )
    tools = summary(
        0.6,
        {"ace": 0.9, "peak_category": 0.97, "hurricane_hours": 0.12},
        traps={"hurricane_hours": {trap: 50}},
    ) | {"tools": True}
    text = report.render_tools(shown, hidden, tools)
    assert text.startswith("# ibtracs-storm-v1: the rows in the prompt against a query tool")
    assert "| ace | 100 | 0.990 | 0.990 | 0.900 |" in text
    assert "| all | 300 | 0.997 | 0.703 | 0.600 |" in text
    assert f"| hurricane_hours | {trap} | 48 | 50 |" in text
    assert "- ace: 0.990 with the rows in the prompt, 0.900 with the tool: lower by 0.090" in text
    assert "- peak_category: 0.990 with the rows in the prompt, 0.970 with the tool: about" in text
    with pytest.raises(ValueError, match="not a tools-mode run"):
        report.render_tools(shown, hidden, hidden)
    with pytest.raises(ValueError, match="not over the same items"):
        report.render_tools(shown, hidden, tools | {"ids": list(range(1, 301))})


def test_flips_count_the_items_each_run_alone_gets_right_with_an_exact_mcnemar_p():
    items = [{"id": f"q/{k}", "question": "q"} for k in range(20)] + [
        {"id": "r/0", "question": "r"}
    ]
    hidden = [{"id": i["id"], "reward": float(k < 5)} for k, i in enumerate(items)]
    tools = [{"id": i["id"], "reward": float(1 <= k < 18)} for k, i in enumerate(items)]
    # q: item 0 is right with the rows in the prompt only; items 5 to 17 with the tool only
    assert report.flips(hidden, tools, items) == {
        "q": {"prompt_only": 1, "tool_only": 13, "p": pytest.approx(2 * 15 / 2**14)}
        | {"tool_right": 17, "bare": 0},
        "r": {"prompt_only": 0, "tool_only": 0, "p": 1.0, "tool_right": 0, "bare": 0},
    }
    alone = [r | {"bare": k % 2 == 0} for k, r in enumerate(tools)]  # items 2, 4 to 16 are right
    assert report.flips(hidden, alone, items)["q"]["bare"] == 8
    with pytest.raises(ValueError, match="not over the same items"):
        report.flips(hidden, tools[:-1], items)


def test_tools_report_lists_the_flips_when_given_them():
    shown = summary(0.9, {"ace": 0.99, "peak_category": 1.0, "hurricane_hours": 1.0})
    hidden = summary(0.7, {"ace": 0.99, "peak_category": 0.99, "hurricane_hours": 0.13})
    tools = summary(0.75, {"ace": 0.99, "peak_category": 1.0, "hurricane_hours": 0.25})
    flips = {
        "ace": {"prompt_only": 1, "tool_only": 1, "p": 1.0, "tool_right": 99, "bare": 96},
        "peak_category": {"prompt_only": 0, "tool_only": 1, "p": 1.0}
        | {"tool_right": 100, "bare": 59},
        "hurricane_hours": {"prompt_only": 4, "tool_only": 16, "p": 0.0118}
        | {"tool_right": 25, "bare": 25},
    }
    text = report.render_tools(shown, hidden, tools | {"tools": True}, flips)
    assert (
        "| question | right only with the rows in the prompt | right only with the tool | p |"
        in text
    )
    assert "| hurricane_hours | 4 | 16 | 0.012 |" in text
    assert "exact two-sided McNemar test" in text
    # a scoring difference the counts carry: only tools mode reads a number with no label
    assert "| question | right with the tool | of them the number alone |" in text
    assert "| hurricane_hours | 25 | 25 |" in text
    assert "| question | right only" not in report.render_tools(
        shown, hidden, tools | {"tools": True}
    )


def test_a_query_inspect_could_not_run_counts_as_a_query_error(tmp_path):
    path = tmp_path / "items.jsonl"
    path.write_text(json.dumps(ITEMS[1]) + "\n", encoding="utf-8")
    outputs = [  # no sql argument: Inspect answers with a tool error, not the tool's own text
        ModelOutput.for_tool_call("mockllm/model", "query", {}),
        ModelOutput.from_content("mockllm/model", "ANSWER: 1"),
    ]
    model = get_model("mockllm/model", custom_outputs=outputs)
    task = tasks.ibtracs_storm(path=str(path), tools=True)
    log = eval(task, model=model, log_dir=str(tmp_path), display="none")[0]
    (row,) = report.rows(log, ITEMS)
    assert (row["queries"], row["query_errors"], row["reward"]) == (1, 1, 1.0)


def test_rows_refuse_a_log_whose_key_differs_from_the_item(log):
    changed = [i | {"key": i["key"] + 1} if i["question"] == "ace" else i for i in ITEMS]
    with pytest.raises(ValueError, match="the log's key differs"):
        report.rows(log, changed)


def test_main_writes_the_three_run_report_from_three_log_dirs(tmp_path, monkeypatch):
    path = tmp_path / "items.jsonl"
    path.write_text("".join(json.dumps(i) + "\n" for i in ITEMS), encoding="utf-8")

    def run(name, outputs, **args):
        model = get_model("mockllm/model", custom_outputs=outputs)
        task = tasks.ibtracs_storm(path=str(path), **args)
        eval(task, model=model, log_dir=str(tmp_path / name), display="none", max_samples=1)
        return str(tmp_path / name)

    keys = [contract.gold(i["question"], i["key"]) for i in ITEMS]  # the reference replies
    shown = run("shown", [ModelOutput.from_content("m", k) for k in keys])
    hidden = run("hidden", [ModelOutput.from_content("m", k) for k in keys], rules=False)
    tools = run("tools", [ModelOutput.from_content("m", k) for k in keys], tools=True)
    out = tmp_path / "three.md"
    monkeypatch.setattr(report, "records", lambda: ITEMS)
    argv = ["report", shown, "--hidden", hidden, "--tools", tools, "--out", str(out)]
    monkeypatch.setattr("sys.argv", argv)
    report.main()
    text = out.read_text("utf-8")
    assert text.startswith("# ibtracs-storm-v1: the rows in the prompt against a query tool")
    assert (
        "| all | 3 | 1.000 | 1.000 | 1.000 |" in text
        and "| hurricane_hours | 0 | 0 | 1.000 |" in text
    )


def test_tools_report_names_a_second_difference_between_the_runs_when_there_is_one():
    shown = summary(0.9, {"ace": 0.99, "peak_category": 1.0, "hurricane_hours": 1.0})
    hidden = summary(0.7, {"ace": 0.99, "peak_category": 0.99, "hurricane_hours": 0.13})
    tools = summary(0.75, {"ace": 0.99, "peak_category": 1.0, "hurricane_hours": 0.25})
    tools |= {"tools": True}
    plain = report.render_tools(shown, hidden, tools)
    assert "They differ in where the rows are. They" in plain and "one difference" not in plain
    text = report.render_tools(shown, hidden, tools, also="react's system prompt")
    assert "They differ in where the rows are and in react's system prompt." in text
    for said in (plain, text):
        assert "tools mode also accepts a reply that is the number alone" in said
