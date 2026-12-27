import re
import time

import pytest
from ibtracs_storm_v1 import contract
from ibtracs_storm_v1.taskset import records

ITEM = {
    "id": "ace/2021239N17281",
    "sid": "2021239N17281",
    "season": 2021,
    "name": "IDA",
    "question": "ace",
    "rows": [["2021-08-26 12:00:00", "TS", 50, 1006], ["2021-08-27 23:25:00", "HU", 70, None]],
    "key": 0.25,
}


def test_prompt_shows_every_row_without_year_name_or_sid():
    text = contract.prompt(ITEM)
    assert "08-26 12:00 | TS | 50 | 1006" in text and "08-27 23:25 | HU | 70 | -" in text
    assert "2021" not in text and "IDA" not in text
    assert text.rstrip().endswith("The last line of your response must be 'ANSWER: <number>'.")


def test_each_question_carries_its_own_rule():
    ace = contract.prompt(ITEM)
    exact = "at exactly 00:00, 06:00, 12:00 or 18:00 UTC (a row at 12:30 does not count)"
    assert exact in ace and "TS, HU or SS" in ace and "34 kt" in ace
    assert "10^4" in ace and "one decimal" in ace
    category = contract.prompt(ITEM | {"question": "peak_category"})
    assert "137 kt or more is 5" in category and "any time" in category
    assert "A storm with no HU row at 64 kt or more is 0" in category
    hours = contract.prompt(ITEM | {"question": "hurricane_hours"})
    assert "6 hours for each row " + exact in hours
    assert "squares" not in hours


def test_answer_takes_the_last_answer_line_only():
    assert contract.answer("ANSWER: 3\nNo, wait.\nANSWER: 4.") == 4.0
    assert contract.answer("ANSWER: \u221212.5") == -12.5
    assert contract.answer("The answer is 4") is None
    assert contract.answer("ANSWER:\n4") is None  # the number must sit on the answer line


def test_ace_pays_only_the_one_decimal_rounding_of_the_exact_value():
    assert contract.reward("ace", 12.3, 12.345) == 1.0
    assert contract.reward("ace", 12.4, 12.345) == 0.0  # wrong rounding
    assert (
        contract.reward("ace", 12.3, 12.35) == contract.reward("ace", 12.4, 12.35) == 1.0
    )  # a tie
    assert contract.reward("ace", 12.35, 12.35) == 0.0  # not rounded to one decimal
    assert contract.reward("ace", 12.295, 12.345) == 0.0  # within 0.05, but not a rounding
    assert contract.reward("ace", 12.39, 12.345) == 0.0
    assert contract.reward("ace", 0.1, 0.1225) == 1.0
    assert contract.reward("ace", None, 12.35) == 0.0


def test_category_and_hours_must_match_exactly():
    assert contract.reward("peak_category", 3.0, 3) == 1.0
    assert contract.reward("peak_category", 2.0, 3) == 0.0
    assert contract.reward("hurricane_hours", 48, 48) == 1.0
    assert contract.reward("hurricane_hours", 47.9, 48) == 0.0


def test_the_rule_can_be_left_out_for_the_ablation():
    hidden = contract.prompt(ITEM, rules=False)
    assert "Rule." not in hidden and "00:00, 06:00" not in hidden
    assert "08-26 12:00 | TS | 50 | 1006" in hidden and "Statuses:" in hidden
    assert "rounded to one decimal" in hidden  # the question keeps its units and rounding
    assert hidden.rstrip().endswith("'ANSWER: <number>'.")


def test_tools_prompt_holds_no_row_and_no_rule():
    for question, (asked, rule) in contract.QUESTIONS.items():
        texts = {contract.tools_prompt(item) for item in records() if item["question"] == question}
        assert len(texts) == 1  # one text for all 100 storms, so it holds no row value
        text = texts.pop()
        assert not re.search(r"\d\d-\d\d \d\d:\d\d", text) and "Rule." not in text
        assert rule not in text and asked in text and "Statuses:" in text
        assert "table track" in text and "time, status, wind and pressure" in text
        assert "knots (kt)" in text and "NULL means no value" in text
        assert "tool query" in text and "SELECT statement as sql" in text
        assert text.endswith("The last line of your final answer must be 'ANSWER: <number>'.")


def test_every_status_in_the_items_is_in_the_legend():
    legend = set(re.findall(r"\b([A-Z]{2}) [a-z]", contract.STATUSES))
    assert {row[1] for item in records() for row in item["rows"]} <= legend


LONG = [
    [f"2021-08-{1 + i // 8:02d} {3 * (i % 8):02d}:00:00", "HU", 64 + i, 990] for i in range(150)
]


def test_query_reads_the_rows_as_the_prompt_shows_them():
    db = contract.database(ITEM["rows"])
    assert contract.query(db, "SELECT * FROM track") == (
        "time | status | wind | pressure\n"
        "08-26 12:00 | TS | 50 | 1006\n08-27 23:25 | HU | 70 | NULL"
    )
    assert contract.query(db, "SELECT sum(wind * wind) / 1e4 AS ace FROM track") == "ace\n0.74"
    assert contract.query(db, "SELECT * FROM track WHERE wind > 500") == (
        "time | status | wind | pressure\n(no rows)"
    )


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO track VALUES ('08-28 00:00', 'HU', 90, 970)",
        "UPDATE track SET wind = 0",
        "DELETE FROM track",
        "DROP TABLE track",
        "CREATE TABLE copy AS SELECT * FROM track",
        "ATTACH DATABASE 'copy.db' AS copy",
        "VACUUM INTO 'copy.db'",
        "PRAGMA user_version = 7",
        "PRAGMA writable_schema = ON",
        "SELECT load_extension('copy')",
        "WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM n) SELECT max(x) FROM n",
        "SELECT 1; DELETE FROM track",
        "SELEC wind FROM track",
    ],
)
def test_query_refuses_all_but_reads_and_writes_no_file(tmp_path, monkeypatch, sql):
    monkeypatch.chdir(tmp_path)  # where a relative file name would land
    db = contract.database(ITEM["rows"])
    assert contract.query(db, sql).startswith("error: ")  # a reply, never an exception
    assert (
        contract.query(db, "SELECT count(*), max(wind) FROM track")
        == "count(*) | max(wind)\n2 | 70"
    )
    assert list(tmp_path.iterdir()) == []


def test_query_stops_a_runaway_join_after_about_half_a_second():
    db = contract.database(LONG)
    start = time.monotonic()
    reply = contract.query(db, "SELECT count(*) FROM track a, track b, track c, track d")
    assert reply == "error: interrupted" and time.monotonic() - start < 2


def test_query_refuses_a_value_longer_than_a_reply():  # one call the deadline cannot stop
    db = contract.database(ITEM["rows"])
    assert contract.query(db, "SELECT length(randomblob(100000000))").startswith("error: ")


def test_query_cuts_long_replies_with_a_note():
    db = contract.database(LONG)
    rows = contract.query(db, "SELECT a.wind FROM track a, track b").splitlines()
    assert len(rows) == 1 + contract.MAX_ROWS + 1 and rows[-1] == "(only the first 200 rows)"
    wide = contract.query(db, "SELECT printf('%.100c', 'x') AS bar FROM track").splitlines()
    assert wide[-1] == "(cut at 8000 characters)" and len("\n".join(wide[:-1])) <= 8000
    assert set(wide[1:-1]) == {"x" * 100}  # whole lines only


def test_a_tools_mode_answer_may_also_be_the_number_alone():
    # an agent's final reply or submission is often just the number (decision 0023, the probe)
    assert contract.final_answer("9") == 9.0 and contract.final_answer("**42**") == 42.0
    assert contract.final_answer("ANSWER: 9") == 9.0
    assert contract.final_answer("Reasoning.\nANSWER: 61.3") == 61.3
    assert contract.final_answer("I think 9") is None and contract.final_answer("1e999") is None
    assert contract.answer("9") is None  # outside tools mode the answer line stays required


@pytest.mark.parametrize("reply", ["2*3", "1*2", "6 * 2", "*", "**"])
def test_a_bare_number_keeps_its_inner_asterisks(reply):
    # stripping every * would read 2*3 as 23 (review of phase 6, L4); emphasis still goes
    assert contract.final_answer(reply) is None


def test_ace_pays_only_the_permitted_tenths():
    key = 1.05  # a tie: 1.0 and 1.1
    assert [contract.reward("ace", v, key) for v in (1.0, 1.1)] == [1.0, 1.0]
    for wrong in (0.9, 1.2, 1.05, 1.000000001, 1.1000001, 1e308, -1e308, 5e-324):
        assert contract.reward("ace", wrong, key) == 0.0
    assert all(contract.reward("ace", t / 10, t / 10) == 1.0 for t in range(3000))


def test_a_bare_number_may_carry_emphasis():
    assert contract.final_answer("**6**") == 6.0 and contract.final_answer("*6*") == 6.0


def test_a_bare_number_inside_unclosed_reasoning_is_no_answer():
    assert contract.final_answer("<think>\n6") is None
    assert contract.final_answer("<think>\n6\n</think>\n9") == 9.0
