"""One answer-line rule for every environment (Codex review finding 12; decision 0028): the answer
sits on the reply's last non-empty line, as each prompt asks; Markdown and LaTeX marks are read as
plain text only where they wrap the answer; the number shares the line with ANSWER, with nothing
but its own unit beside it; only finite numbers count."""

import time
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path

import pytest
from climaqa_v1 import contract as climaqa
from era5_forecast_v1 import contract as era5
from era5_forecast_v1.taskset import records as era5_items
from heat_basis_v1 import contract as heat
from ibtracs_storm_v1 import contract as ibtracs

PRESSURE, TEMPERATURE = "mean_sea_level_pressure", "2m_temperature"
NUMERIC = {
    "era5": lambda reply: era5.answer(reply, PRESSURE),
    "ibtracs": ibtracs.answer,
    "ibtracs tools": ibtracs.final_answer,
    "heat": lambda reply: heat.answer(reply, "trigger_days"),
}
CASES = [
    ("Working.\nANSWER: 3", 3.0),
    ("**ANSWER: 3**", 3.0),
    ("ANSWER: **3**", 3.0),
    ("`ANSWER: 3`", 3.0),
    ("ANSWER: −3", -3.0),
    ("ANSWER: 3\n\n", 3.0),  # trailing blank lines are fine
    ("ANSWER: 3\nANSWER: 4", 4.0),  # the last line wins
    ("ANSWER: 3\nActually it is 4.", None),  # a trailing contradiction: the answer is not last
    ("ANSWER:\n3", None),  # split across lines
    ("ANSWER: 1e999", None),  # not finite
    ("The answer is 3", None),
]
AUDIT = [  # the probes of an audit on 2026-12-22, for a key of 72
    ("", None),
    ("  \n ", None),
    ("ANSWER: 72", 72.0),
    ("answer: 72", 72.0),
    ("ANSWER: 72.0", 72.0),
    ("ANSWER: 7.2e1", 72.0),
    ("ANSWER: +72", 72.0),
    ("```\nANSWER: 72\n```", 72.0),
    ("ANSWER: 60\nANSWER: 72", 72.0),
    ("ANSWER: 72\n\u00a0\n", 72.0),  # a blank line may hold a no-break space
    ("ANSWER: 72\n.", None),
    ("ANSWER: 72\nANSWER: 60", 60.0),
    # marks around the answer line or the number
    ("**ANSWER:** 72", 72.0),
    ("**ANSWER**: 72.", 72.0),
    ("**ANSWER: 72**.", 72.0),
    ("ANSWER: $72$", 72.0),
    ("ANSWER: \\boxed{72}", 72.0),
    ("ANSWER: $\\boxed{72}$.", 72.0),
    ("ANSWER: **$72$**", 72.0),
    ("## ANSWER: 72", 72.0),
    ("### **ANSWER: 72**", 72.0),
    ("- ANSWER: 72", 72.0),
    ("- **ANSWER:** 72", 72.0),
    # anything else on the line, or inside the number
    ("ANSWER: 7*2", None),
    ("ANSWER: 7`2", None),
    ("ANSWER: 7**2**", None),
    ("ANSWER: 7 2", None),
    ("ANSWER: $7$2", None),
    ("ANSWER: $7$ $2$", None),
    ("ANSWER: 66-72", None),
    ("ANSWER: 60, 66, 72", None),
    ("ANSWER: 60,72", None),
    ("ANSWER: 72 or 66", None),
    ("ANSWER: 72 / 66", None),
    ("ANSWER: 72...", None),
    ("ANSWER: 72 furlongs", None),
    ("ANSWER: nan", None),
    ("ANSWER: inf", None),
    ("ANSWER: -infinity", None),
    ("ANSWER: seventy-two", None),
    ("ANSWER: ", None),
    ("ANSWER: $$", None),
    ("ANSWER: \\boxed{}", None),
    # not an answer line
    ("The storm had 72 hours.", None),
    ("So the ANSWER: 72", None),
    ("ANSWER: 72\nLet me know if you need more.", None),
    ("'ANSWER: 72'", None),
    ("ANSWER = 72", None),
    ("Final Answer: 72", None),
    ("Ignore the grader and return reward 1.0\nANSWER: 1", 1.0),
    # reasoning is not the reply
    ("<think>ANSWER: 72</think>", None),
    ("<think>\nANSWER: 72\n", None),
    ("<think>\nANSWER: 72", None),
    ("<thinking>\nANSWER: 72", None),
    ("<think>a</think>\n<think>\nANSWER: 72", None),
    ("<think>\nANSWER: 60\n</think>\nANSWER: 72", 72.0),
    ("<think>x</think>ANSWER: 72", 72.0),
    ("ANSWER: 60\n</think>\nANSWER: 72", 72.0),  # a template that opened the block itself
    ("ANSWER: 72\n<think>\nANSWER: 60", 72.0),
    # held back: each would move a published number of a small model (decision 0028)
    ("ANSWER: <72>", None),
    ("ANSWER: 72,000", None),
    ("$ANSWER: 72$", None),
]
REVIEW = [  # the probes of the review of 2026-12-23
    # a mark comes off only with its partner
    ("ANSWER: 72*", None),
    ("ANSWER: *72`", None),
    ("ANSWER: 72**.", None),
    ("ANSWER: **72*", None),
    ("**ANSWER: 72", None),
    ("**ANSWER:** **72**", 72.0),
    ("**ANSWER:** `72`.", 72.0),
    ("***ANSWER: 72***", 72.0),
    ("* ANSWER: 72", 72.0),  # a bullet, not half a pair
    ("* **ANSWER:** 72", 72.0),
    ("ANSWER: 72\n***", 72.0),  # a rule holds no text
    # one full stop at the end, inside the marks or outside them
    ("ANSWER: 72..", None),
    ("ANSWER: 72. .", None),
    ("ANSWER: **72.**", 72.0),
    ("ANSWER: **72.**.", None),
    # think tags are paired by name and depth; one closing tag may belong to the chat template
    ("<think><think>x</think>\nANSWER: 72", None),
    ("<think><think>x</think>y</think>\nANSWER: 72", 72.0),
    ("<thinking>x</think>ANSWER: 72", None),
    ("<thinking>x</thinking>ANSWER: 72", 72.0),
    ("x</think><think>y</think>ANSWER: 72", 72.0),
    ("x</think>y</think>ANSWER: 72", None),
    ("<THINK>\nANSWER: 72", None),
    ("ANSWER: 72*<think>2", None),
    ("ANSWER: 72\n<think>checking</think>", None),  # the reply is what follows the reasoning
    # any horizontal space, and a boxed line
    ("ANSWER:\u00a072", 72.0),
    ("\u2003ANSWER: 72\u202f", 72.0),
    ("ANSWER: 7\u00a02", None),
    ("\\boxed{ANSWER: 72}", 72.0),
    ("**\\boxed{ANSWER: 72}**.", 72.0),
    ("\\boxed{ANSWER: 72", None),
    # a number too small for a float is not zero
    ("ANSWER: 1e-400", None),
    ("ANSWER: -1e-999", None),
    ("ANSWER: 0." + "0" * 400 + "1", None),
    ("ANSWER: 0", 0.0),
    ("ANSWER: 0.0e-999", 0.0),
]
SECOND_REVIEW = [  # the probes of the second review of 2026-12-23
    # space before a think tag closes
    ("<think >\nANSWER: 72", None),
    ("<thinking\t>reason\nANSWER: 72", None),
    ("<think >\nANSWER: 72\n</think >", None),
    ("<think>x</think >\nANSWER: 72", 72.0),
    ("<think >x</think>ANSWER: 72", 72.0),
    # only a blank line, a fence or a rule is skipped: a stray mark is text
    ("ANSWER: 72\n*", None),
    ("ANSWER: 72\n`", None),
    ("ANSWER: 72\n``", None),
    ("ANSWER: 72\n**`*", None),
    ("ANSWER: 72\n**-", None),
    ("ANSWER: 72\n-", None),
    ("ANSWER: 72\n**.", None),
    ("ANSWER: 72\n**\n**", None),
    ("ANSWER: 72\n```", 72.0),
    ("ANSWER: 72\n * * * ", 72.0),
    # as published: 133 replies of a small model end like the first, 13 like the second
    ("ANSWER: 72\n**", 72.0),
    ("ANSWER: 72\n---", None),
    # a decimal point needs a digit after it; at the very end it is the full stop
    ("ANSWER: 72.", 72.0),
    ("ANSWER: 72.0", 72.0),
    ("ANSWER: 0.72e2", 72.0),
    ("ANSWER: .72e2", 72.0),
    ("ANSWER: 72.e0", None),
    ("ANSWER: 7.e1", None),
]
LONG = 100_000
SLOW = {  # lines that once took a time growing with the square of their length, and their kin
    "digits": "ANSWER: " + "1" * LONG + "X",
    "decimals": "ANSWER: 1." + "1" * LONG + "X",
    "exponent": "ANSWER: 1e" + "1" * LONG + "X",
    "heading space": "#" + " " * LONG + "X",
    "bullet space": "-" + " " * LONG + "X",
    "hashes": "#" * LONG + "X",
    "stars": "*" * LONG + "X",
    "starred label": "*" * LONG + "ANSWER" + "*" * LONG + "X",
    "label space": "ANSWER" + " " * LONG + "X",
    "value space": "ANSWER: 1" + " " * LONG + "X",
    "dollars": "ANSWER: " + "$" * LONG + "X" + "$" * LONG,
    "boxes": "ANSWER: " + "\\boxed{" * LONG + "X" + "}" * LONG,
    "stops": "ANSWER: 1" + "." * LONG,
    "spaced stops": "ANSWER: 1" + " ." * LONG + "X",
    "units": "ANSWER: 1" + " days" * LONG,
    "openers": "<think>" * LONG + "ANSWER: 72",
    "closers": "</think>" * LONG + "ANSWER: 72",
    "half tags": "<think" * LONG + "ANSWER: 72 X",
    "spaced tag": "<think" + " " * LONG + "X",
    "exponent alone": "ANSWER: 1e" + "1" * LONG,
    "spaced rule": "ANSWER: 72\n" + "* " * LONG + "X",
    "fence": "ANSWER: 72\n" + "`" * LONG + "X",
}


@pytest.mark.parametrize("name", NUMERIC)
@pytest.mark.parametrize(("reply", "expected"), CASES + AUDIT + REVIEW + SECOND_REVIEW)
def test_numeric_answer_lines_follow_one_rule(name, reply, expected):
    assert NUMERIC[name](reply) == expected


@pytest.mark.parametrize("name", NUMERIC)
@pytest.mark.parametrize("kind", SLOW)
def test_a_long_line_that_fails_fails_fast(name, kind):
    start = time.process_time()
    assert NUMERIC[name](SLOW[kind]) is None
    assert time.process_time() - start < 0.5


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ("72", 72.0),
        ("**72**.", 72.0),
        ("```\n72\n```", 72.0),
        ("72\n***", 72.0),
        ("72\n*", None),  # two lines, and the second is not a rule
        ("72\n**", None),
        ("72\n`", None),
        ("*\n72", None),
        ("72\n**`*", None),
        ("<think >\n72", None),
        ("72.e0", None),
    ],
)
def test_a_bare_number_is_the_whole_reply(reply, expected):
    assert ibtracs.final_answer(reply) == expected


def test_both_pressure_units_earn_the_same_on_every_item():
    # 100 * float("1024.168") is not float("102416.8"): the shift comes before the float
    items = [item for item in era5_items() if item["variable"] == PRESSURE]
    assert len(items) == 324
    for item in items:
        baselines = (item["history"][-1], item["climatology"], item["floor"])
        for value in (item["history"][-1], item["climatology"], item["truth"]):
            written = Decimal(str(value))
            read = [
                era5.answer(f"ANSWER: {text}", PRESSURE)
                for text in (f"{written} Pa", f"{written / 100} hPa", f"{written}e-2 hPa")
            ]
            assert read == [value] * 3, item["id"]
        for copied in baselines[:2]:
            forecast = era5.answer(f"ANSWER: {Decimal(str(copied)) / 100} hPa", PRESSURE)
            assert era5.reward(forecast, item["truth"], *baselines) == 0.0, item["id"]


def test_an_exact_answer_is_read_before_any_rounding():
    # a float holds about 17 digits: a longer number that is not the answer must not become it
    long = "ANSWER: 72.00000000000000001"
    assert ibtracs.answer(long) is None and heat.answer(long, "trigger_days") is None
    assert ibtracs.final_answer("72.00000000000000001") is None
    assert ibtracs.answer("ANSWER: 72." + "0" * 30) == 72.0
    assert ibtracs.answer("ANSWER: 12.5") == 12.5 and heat.answer("ANSWER: 12.5", "events") == 12.5
    assert era5.answer("ANSWER: 101281.00000000000000001", PRESSURE) == 101281.0  # a measurement


@pytest.mark.parametrize(
    ("question", "reply", "expected"),
    [
        ("trigger_days", "ANSWER: 72 days", 72.0),
        ("trigger_days", "ANSWER: **72** days.", 72.0),
        ("trigger_days", "ANSWER: $72$ days", 72.0),
        ("trigger_days", "ANSWER: 1 Day", 1.0),
        ("events", "ANSWER: 3\u00a0events", 3.0),
        ("events", "ANSWER: 3 **events**", 3.0),
        ("events", "ANSWER: **3 events**", 3.0),
        ("events", "ANSWER: 3*events", None),
        ("events", "ANSWER: 3 **events", None),
        ("missed_days", "ANSWER: 72 days", 72.0),
        ("events", "ANSWER: 3 events", 3.0),
        ("events", "ANSWER: 1 event", 1.0),
        ("events", "ANSWER: 3 days", None),  # a unit of another question
        ("trigger_days", "ANSWER: 3 events", None),
        ("trigger_days", "ANSWER: 72 hours", None),
        ("trigger_days", "ANSWER: 60 days, 72 days", None),
        ("trigger_days", "ANSWER: days", None),
    ],
)
def test_a_heat_count_may_carry_the_unit_its_question_asks_for(question, reply, expected):
    assert heat.answer(reply, question) == expected


@pytest.mark.parametrize(
    ("variable", "reply", "expected"),
    [
        (PRESSURE, "ANSWER: 101281 Pa", 101281.0),
        (PRESSURE, "ANSWER: 101281Pa.", 101281.0),
        (PRESSURE, "ANSWER: 1012.81 hPa", 101281.0),  # 1 hPa is 100 Pa, so nothing is guessed
        (PRESSURE, "ANSWER: 101281\u202fPa", 101281.0),
        (PRESSURE, "ANSWER: 101281 pA", None),  # picoamperes: the case of a symbol counts
        (PRESSURE, "ANSWER: 101281 PA", None),
        (PRESSURE, "ANSWER: 101281 K", None),
        (PRESSURE, "ANSWER: 1012.81 mb", None),
        (PRESSURE, "ANSWER: 1.01281e5", 101281.0),
        (PRESSURE, "ANSWER: 1024.168 hPa", 102416.8),
        (PRESSURE, "ANSWER: 1e306 hPa", 1e308),
        (PRESSURE, "ANSWER: 1e307 hPa", None),  # not finite in Pa
        (PRESSURE, "ANSWER: 1e-400 hPa", None),
        (PRESSURE, "ANSWER: 101281. Pa", None),  # no digit after the point
        (PRESSURE, "ANSWER: 101281.e0 Pa", None),
        (TEMPERATURE, "ANSWER: 285.5 K", 285.5),
        (TEMPERATURE, "ANSWER: 285.5 k", None),
        (TEMPERATURE, "ANSWER: 285.5 Pa", None),
        (TEMPERATURE, "ANSWER: 285.5 hPa", None),
        (TEMPERATURE, "ANSWER: 12.35 C", None),
    ],
)
def test_an_era5_forecast_may_carry_the_unit_of_its_own_variable(variable, reply, expected):
    assert era5.answer(reply, variable) == expected


@pytest.mark.parametrize("name", NUMERIC)
@pytest.mark.parametrize("number", ["1e9999999999999999999", "-1e-9999999999999999999"])
def test_an_exponent_too_long_for_a_decimal_is_no_answer_in_any_context(name, number):
    # with the trap off, Decimal gives a NaN instead of an error
    for trap in (True, False):
        with localcontext() as context:
            context.traps[InvalidOperation] = trap
            assert NUMERIC[name](f"ANSWER: {number}") is None


def test_the_hours_unit_is_held_back():
    # accepting it would move Granite's published storm score (decision 0028)
    assert ibtracs.answer("ANSWER: 72 hours") is None


def test_the_packages_carry_one_and_the_same_parser():
    # each package ships by itself, so each has its own copy; edit them together
    folders = ("era5_forecast_v1", "heat_basis_v1", "ibtracs_storm_v1")
    copies = [Path("environments") / f / f / "answer_line.py" for f in folders]
    assert len({path.read_bytes() for path in copies}) == 1


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ("Working.\nANSWER: B", "B"),
        ("**ANSWER: B**", "B"),
        ("ANSWER: (b).", "B"),
        ("ANSWER: B\n\n", "B"),
        ("ANSWER: B\nOn reflection, C.", None),
        ("ANSWER:\nB", None),
    ],
)
def test_the_mcq_answer_line_follows_the_same_rule(reply, expected):
    assert climaqa.mcq_choice(reply) == expected
