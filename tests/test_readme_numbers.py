"""Every headline number in README.md and SUMMARY.md comes from a committed report."""

import json
import re
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
README = " ".join((ROOT / "README.md").read_text("utf-8").split())
SUMMARY = " ".join((ROOT / "SUMMARY.md").read_text("utf-8").split())
R = "reports"
ERA5, IBTRACS, HEAT = f"{R}/era5", f"{R}/ibtracs", f"{R}/heat"
SONNET = "2026-11-01-claude-sonnet-5-5.md"
RIDGE = f"{ERA5}/2026-12-23-single-cell-ridge.md"
HEADLINES = [  # as the README or the summary says it, the report, as the report says it
    ("the midpoint 0.118", f"{ERA5}/items_v1_baselines.md", "| midpoint | 648 | 0.1175 |"),
    ("| 0.128 |", f"{ERA5}/{SONNET}", "0.128"),
    ("| 0.029 |", f"{ERA5}/2026-11-02-small-models.md", "| 648 | 8 | 0.029 |"),
    ("| 0.042 |", f"{ERA5}/2026-11-02-small-models.md", "| 648 | 8 | 0.042 |"),
    (
        "all 18 of its published global RMSE, ACC and bias values",
        f"{ERA5}/2026-11-13-wb2-reproduction-leads-and-t2m.md",
        "All 18 published scores reproduce",
    ),
    (
        "0.05 to 0.35 per storm question",
        f"{IBTRACS}/{SONNET}",
        "| ace | best constant (0.5) | 100 | 0.050 |",
    ),
    ("0.05 to 0.35 per storm question", f"{IBTRACS}/{SONNET}", "best constant (1) | 100 | 0.350 |"),
    ("0.997", f"{IBTRACS}/2026-11-01-rules-shown-vs-hidden.md", "| all | 300 | 0.997 | 0.703 |"),
    ("0.703", f"{IBTRACS}/2026-11-01-rules-shown-vs-hidden.md", "| all | 300 | 0.997 | 0.703 |"),
    ("| 0.370 |", f"{IBTRACS}/2026-11-02-small-models.md", "| 300 | 8 | 0.370 |"),
    ("| 0.032 |", f"{IBTRACS}/2026-11-02-small-models.md", "| 300 | 8 | 0.032 |"),
    ("0.05 to 0.27 per heat question", f"{HEAT}/{SONNET}", "best constant (5) | 100 | 0.050 |"),
    ("0.05 to 0.27 per heat question", f"{HEAT}/{SONNET}", "best constant (0) | 100 | 0.270 |"),
    ("0.987", f"{HEAT}/2026-11-01-rules-shown-vs-terms-only.md", "0.987 | 0.960 |"),
    ("0.960", f"{HEAT}/2026-11-01-rules-shown-vs-terms-only.md", "0.987 | 0.960 |"),
    ("| 0.217 |", f"{HEAT}/2026-11-02-small-models.md", "| 300 | 8 | 0.217 |"),
    ("| 0.028 |", f"{HEAT}/2026-11-02-small-models.md", "| 300 | 8 | 0.028 |"),
    ("0.874 multiple choice", f"{R}/climaqa/runs/{SONNET}", "| 222 | 0.874 |"),
    ("0.508 cloze", f"{R}/climaqa/runs/{SONNET}", "| 128 | 0.508 |"),
    (
        "0.710 multiple choice",
        f"{R}/climaqa/2026-11-02-small-models.md",
        "| mcq | 222 | 8 | 0.710 |",
    ),
    ("0.145 cloze", f"{R}/climaqa/2026-11-02-small-models.md", "| cloze | 128 | 8 | 0.145 |"),
    (
        "0.584 multiple choice",
        f"{R}/climaqa/2026-11-02-small-models.md",
        "| mcq | 222 | 8 | 0.584 |",
    ),
    ("0.020 cloze", f"{R}/climaqa/2026-11-02-small-models.md", "| cloze | 128 | 8 | 0.020 |"),
    ("21 near matches", "environments/climaqa_v1/climaqa_v1/near_matches.json", '"n": 21'),
    ("strict variant of 329 items", f"{R}/climaqa/2026-11-02-small-models.md", "| 329 | 8 |"),
    ("0.1277", f"{ERA5}/2026-11-01-claude-sonnet-5-5.json", '"reward": 0.1277'),
    ("0.1175", f"{ERA5}/items_v1_baselines.md", "| midpoint | 648 | 0.1175 |"),
    ("+0.0102 (SE 0.0085 if", f"{ERA5}/{SONNET}", "+0.0102 (SE 0.0085)"),
    ("0.5555", f"{ERA5}/items_v1_baselines.md", "| IFS HRES | 648 | 0.5555 |"),
    ("0.0088 clustered", RIDGE, "| Claude Sonnet 5.5 minus midpoint | +0.0102 | 0.0085 | 0.0088 |"),
    ("-0.007 to +0.028", RIDGE, "| 0.0088 | -0.0074 to +0.0278 | no clear difference |"),
    ("0.1393 (SE 0.0104)", RIDGE, "| single-cell ridge | 0.1393 | 0.0104 |"),
    ("+0.0218 (0.0101)", RIDGE, "| ridge minus midpoint | +0.0218 | 0.0101 | 0.0101 |"),
    ("+0.0116 (0.0102)", RIDGE, "| ridge minus Claude Sonnet 5.5 | +0.0116 | 0.0100 | 0.0102 |"),
    ("133.890547 Pa", f"{ERA5}/2026-10-30-wb2-reproduction.md", "133.890547 Pa"),
    ("3.2e-8", f"{ERA5}/2026-10-30-wb2-reproduction.md", "3.2e-8"),
    ("258.6", f"{IBTRACS}/2026-11-01-ncei-reproduction.md", "258.6"),
    ("161.6", f"{IBTRACS}/2026-11-01-ncei-reproduction.md", "161.6"),
    ("55 days", f"{HEAT}/2026-11-01-nws-phoenix-reproduction.md", "| 55 | 55 |"),
    ("31-day", f"{HEAT}/2026-11-01-nws-phoenix-reproduction.md", "| 31, 30 Jun to 30 Jul |"),
    ("0.712 to 0.844", f"{R}/grpo/2026-11-13-resample.md", "| train | 52 | before | 0.712 |"),
    ("0.712 to 0.844", f"{R}/grpo/2026-11-13-resample.md", "| train | 52 | after | 0.844 |"),
    ("0.750 to 0.774", f"{R}/grpo/2026-11-13-resample.md", "| test | 52 | before | 0.750 |"),
    ("0.750 to 0.774", f"{R}/grpo/2026-11-13-resample.md", "| test | 52 | after | 0.774 |"),
    ("225 of 300", f"{R}/spend.md", "225 of 300"),
]


@pytest.mark.parametrize(("said", "report", "source"), HEADLINES)
def test_a_headline_number_is_in_its_report(said, report, source):
    assert said in README or said in SUMMARY
    assert source in (ROOT / report).read_text("utf-8")


RESAMPLE = f"{R}/grpo/2026-11-13-resample.md"
SHOWN_HIDDEN = f"{IBTRACS}/2026-11-01-rules-shown-vs-hidden.md"
DECISION = f"{R}/decision/2026-12-28-gemini-decision-2.md"
SIZES = {"era5": 648, "ibtracs": 300, "heat": 300}
README_CLAIMS = [  # every sentence of the README with a result in it, and the lines behind it
    (
        "Claude Sonnet 5.5 earns 0.128 and the midpoint 0.118",
        [(f"{ERA5}/{SONNET}", "0.128"), (f"{ERA5}/items_v1_baselines.md", "| 648 | 0.1175 |")],
    ),
    (
        "A linear regression fitted on the same place's other 2020 data earns 0.139",
        [(RIDGE, "| single-cell ridge | 0.1393 |")],
    ),
    (
        "With the storm rules hidden it drops from 0.997 to 0.703",
        [(SHOWN_HIDDEN, "| all | 300 | 0.997 | 0.703 |")],
    ),
    (
        "on 170 of ClimaQA's multiple choice questions, Qwen3.5-2B went from 0.712 to 0.844 on 52 "
        "of them",
        [
            (f"{R}/grpo/2026-11-02-phase-7-writeup.md", "the 170 train items"),
            (RESAMPLE, "| train | 52 | before | 0.712 |"),
            (RESAMPLE, "| train | 52 | after | 0.844 |"),
        ],
    ),
    (
        "On 52 held-out questions it went from 0.750 to 0.774",
        [
            (RESAMPLE, "| test | 52 | before | 0.750 |"),
            (RESAMPLE, "| test | 52 | after | 0.774 |"),
        ],
    ),
    (
        "It matched the key on 204 of ClimaQA's 222 multiple choice questions, against 194 for "
        "Claude Sonnet 5.5, and got all 100 storm categories right, as Sonnet did",
        [
            (DECISION, "| Gemini Decision 2 | 0.919 (204 of 222, SE 0.018) |"),
            (DECISION, "| Gemini Decision 2 | 1.000 (100 of 100) |"),
            (DECISION, "- Sonnet has the same result on every item."),
            ("SUMMARY.md", "each score 194 of 222"),
        ],
    ),
    ("stopped at 225 of 300 items", [(f"{R}/spend.md", "225 of 300")]),
    ("350 cleaned ClimaQA questions", [(f"{R}/climaqa/2026-11-02-small-models.md", "| 350 | 8 |")]),
    ("all 600 answers match", [("docs/decisions/0026-key-oracle.md", "all 600 keys match")]),
    ("1. **48 test questions of a published benchmark are also in its training set.**", []),
    ("43 Gold test questions appear word for word in the same task", []),
    ("5 more appear in another Silver task, which makes 48 distinct questions", []),
    (
        "The small models were asked each item 8 times and Sonnet once",
        [(f"{R}/{e}/2026-11-02-small-models.md", f"| {n} | 8 |") for e, n in SIZES.items()],
    ),
    ("That was 9% to 39% of the small models' replies", []),
]


@pytest.mark.parametrize(("said", "lines"), README_CLAIMS)
def test_a_readme_claim_is_in_its_report(said, lines):
    assert README.count(said) == 1
    for report, line in lines:  # the claims without one have a test of their own below
        assert line in (ROOT / report).read_text("utf-8")


def test_the_readme_has_no_other_number():
    lines = (ROOT / "README.md").read_text("utf-8").splitlines()
    table = ("| [Forecast]", "| [Cyclones]", "| [Heat policy]")  # tests/test_chart.py checks these
    skip = (*table, "    ")  # and the commands
    text = " ".join(" ".join(x for x in lines if not x.startswith(skip)).split())
    for said, _ in README_CLAIMS:
        text = text.replace(said, "")
    text = re.sub(r"\]\([^)]*\)|`[^`]*`|https?://\S+", "", text)  # links, code
    for name in (
        "WeatherBench 2",
        "ERA5",
        "Claude Sonnet 5.5",
        "Qwen3.5-2B",
        "Granite 4.0 H-1B",
        "ICLR 2025",
        "Gemini Decision 2",
        "As of 2026-12-28, version 0.1.1",
        "mean rewards from 0 to 1 over",
        "1 for the exact answer, 0 for anything else",
        "no readable answer scores 0.",
        "Python 3.12",
        "decision 0026",
        "copyright 2026",
        "Apache-2.0",
        "CC BY 4.0",
    ):
        assert name in text, name
        text = text.replace(name, "")
    text = re.sub(r"(?<= )[2345]\. (?=\*\*)", "", text)  # the list's own numbers
    assert re.findall(r"\S*\d\S*", text) == []


def test_the_share_of_unreadable_replies_is_the_reports():
    shares = []
    for env in ("era5", "ibtracs", "heat"):
        text = (ROOT / R / env / "2026-11-02-small-models.md").read_text("utf-8")
        found = re.findall(r"of (\d+) replies .*?; (\d+) had no parseable answer", text)
        assert len(found) == 2
        shares += [int(none) / int(n) for n, none in found]
    assert (f"{min(shares):.0%}", f"{max(shares):.0%}") == ("9%", "39%")


def test_the_results_index_lists_every_report():
    index = (ROOT / R / "README.md").read_text("utf-8")
    listed = {x for x in re.findall(r"\]\(([^)]+\.md)\)", index) if not x.startswith("..")}
    there = {p.relative_to(ROOT / R).as_posix() for p in (ROOT / R).rglob("*.md")}
    assert listed == there - {"README.md"}


@pytest.mark.parametrize("page", ["README.md", "SUMMARY.md", "CONTRIBUTING.md", "CHANGELOG.md"])
def test_every_link_to_a_file_works(page):
    links = re.findall(r"(?:\]\(|src=\"|srcset=\")([^)\"#]+)", (ROOT / page).read_text("utf-8"))
    files = [x for x in links if not x.startswith("http")]
    assert files and [x for x in files if not (ROOT / x).exists()] == []


def test_one_version_number_everywhere():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]["version"]
    assert f"version {version}." in README
    assert f"\nversion: {version}\n" in (ROOT / "CITATION.cff").read_text("utf-8")
    assert f"\n## {version}, " in (ROOT / "CHANGELOG.md").read_text("utf-8")


def test_the_climaqa_leak_is_given_as_the_findings_count_it():
    found = json.loads((ROOT / "reports/climaqa/findings.json").read_text("utf-8"))["findings"]
    same = [f for f in found if f["check"] == "leak.gold_in_silver"]
    assert (len(same), sum(f["detail"] == "answer text same" for f in same)) == (43, 29)
    other = [f for f in found if f["check"] == "leak.gold_in_other_silver_task"]
    named = {(f["split"], f["item"]) for f in same}
    more = {(f["split"], f["item"]) for f in other} - named
    # six findings, but gold/mcq/2 is among the 43 already
    assert (len(other), len(more), len(named | more)) == (6, 5, 48)
    marked = sum(split != "gold/cloze" for split, _ in named)  # cloze has no Validation column
    assert marked == 34 and not any(f["rejected"] for f in same + other)
    for said in (
        "43 Gold test questions",
        "34 of them are multiple choice or freeform",
        "the keyed option's text for multiple choice",
        "case, spacing and punctuation at the ends aside",
        "For 29 the answer is the same in every copy of the same task",
        "for 14 at least one copy words it differently",
        "5 more match word for word only in another Silver task",
        "48 distinct questions",
    ):
        assert said in SUMMARY


def test_the_draft_issue_names_its_comparison_and_claims_the_released_splits_only():
    issue = " ".join((ROOT / "docs/release/climaqa-issue.md").read_text("utf-8").split())
    for said in (
        "the text of the keyed option for multiple choice",
        "with the punctuation at its ends removed",
        "same task",
        "an overlap in the released splits",
    ):
        assert said in issue
    assert "ft-silver results include" not in issue


def test_the_model_and_the_trivial_forecast_are_not_called_equal():
    summary = SUMMARY
    assert "ties a trivial forecast" not in README and "no clear difference was detected" in README
    assert "no language model tested here has shown skill" in summary
    assert "retrospective" in README and "retrospective" in summary


def test_the_summary_says_what_the_storm_misses_and_the_seeds_are():
    summary = " ".join((ROOT / "SUMMARY.md").read_text("utf-8").split())
    run = ROOT / IBTRACS / "results/2026-11-01-claude-sonnet-5-5-rules-hidden.jsonl"
    items = ROOT / "environments/ibtracs_storm_v1/ibtracs_storm_v1/ibtracs_storm_v1.jsonl"
    key = {r["id"]: r["key"] for r in map(json.loads, items.read_text("utf-8").splitlines())}
    rows = [json.loads(line) for line in run.read_text("utf-8").splitlines()[1:]]
    off = [
        float(r["answer"]) - key[r["id"]]
        for r in rows
        if r["id"].startswith("hurricane_hours/") and not r["reward"]
    ]
    assert (len(off), sum(d in (-3, -6) for d in off), sum(d > 0 for d in off)) == (87, 55, 12)
    assert "55 of the 87 misses are three or six hours short" in summary
    assert "63 equal one of two durations rounded to whole hours" in summary
    for guess in ("still applies", "follow a duration", "follow one of two"):
        assert guess not in summary
    metrics = ROOT / R / "grpo/results/2026-11-13-resample-metrics.json"
    assert json.loads(metrics.read_text("utf-8"))["config"]["seed"] == 3407
    assert "one training run with one seed, 3407" in summary


def test_the_summary_says_how_tools_mode_scores_differently():
    summary = " ".join((ROOT / "SUMMARY.md").read_text("utf-8").split())
    run = ROOT / IBTRACS / "results/2026-11-02-claude-sonnet-5-5-tools-react.jsonl"
    rows = [json.loads(line) for line in run.read_text("utf-8").splitlines()[1:]]
    hours = [r for r in rows if r["id"].startswith("hurricane_hours/") and r["reward"]]
    assert (len(hours), sum(r["bare"] for r in hours)) == (25, 25)
    assert (sum(r["bare"] for r in rows), sum(r["bare"] for r in rows if r["reward"])) == (253, 180)
    assert "all 25 right hours answers were the number alone" in summary
    assert "the same rule for the number once it is read" in summary
    assert "the same reward as the prompt version" not in summary


def test_the_prose_gives_the_category_change_and_does_not_say_why_the_model_missed():
    runs = {}
    for name in ("", "-rules-hidden", "-tools-react"):
        day = "2026-11-02" if name == "-tools-react" else "2026-11-01"
        path = ROOT / IBTRACS / f"results/{day}-claude-sonnet-5-5{name}.jsonl"
        for row in map(json.loads, path.read_text("utf-8").splitlines()[1:]):
            question = row["id"].split("/")[0]
            runs.setdefault(question, {}).setdefault(name, []).append(row["reward"])
    right = {q: [int(sum(rewards)) for rewards in by.values()] for q, by in runs.items()}
    assert (right["ace"], right["peak_category"]) == ([99, 99, 99], [100, 99, 100])
    prose = {
        name: " ".join((ROOT / name).read_text("utf-8").split())
        for name in (
            "SUMMARY.md",
            f"{IBTRACS}/2026-11-01-phase-4-writeup.md",
            f"{IBTRACS}/2026-11-02-phase-6-writeup.md",
        )
    }
    summary, phase_4, phase_6 = prose.values()
    assert (
        "100 of 100 with the rules shown, 99 with them hidden and 100 in the react run" in phase_6
    )
    assert "peak category goes from 100 to 99" in summary and "from 100 to 99" in phase_4
    for text in (summary, phase_6):
        assert "cannot isolate the tool's contribution" in text
    for text in (summary, phase_4):
        assert "one possible explanation" in text
    for name, text in prose.items():
        for claim in (
            "What remains is convention",
            "not a missing skill",
            "Only hours fall",
            "nothing moves",
            "peak category stay",
        ):
            assert claim not in text, (name, claim)


def test_equal_scores_and_the_unread_bill_are_not_said_to_be_more():
    summary = " ".join((ROOT / "SUMMARY.md").read_text("utf-8").split())
    runs = [
        ROOT / R / f"climaqa/results/{name}-mcq.jsonl"
        for name in ("2026-10-30-gemini-3.8-flash", "2026-11-01-claude-sonnet-5-5")
    ]
    right = [
        sum(json.loads(line)["reward"] for line in p.read_text("utf-8").splitlines()[1:])
        for p in runs
    ]
    assert right == [194, 194] and "each score 194 of 222" in summary
    assert "item for item" not in summary
    assert "The actual bill is UNKNOWN here" in summary and "differ by an amount" not in summary


def test_the_readme_counts_the_later_reviews():
    later = list((ROOT / "docs/reviews").glob("20*.md"))
    assert len(later) == 3 and "three later change sets" in README


def test_climaqa_scores_sit_below_the_headline_with_what_is_wrong_with_them():
    table, rest = README.split("The small models were asked each item 8 times", 1)
    assert "climaqa" not in table.lower()
    assert "not a headline: an AI reader marked six items as flawed" in rest
    for said in ("0.874 multiple choice", "0.508 cloze", "gold/mcq/232 and 247"):
        assert said in SUMMARY and said not in README
    bundled = ROOT / "environments/climaqa_v1/climaqa_v1/climaqa_clean_v1.jsonl"
    ids = {json.loads(line)["id"] for line in bundled.read_text("utf-8").splitlines()}
    notes = (ROOT / R / "climaqa/runs/2026-10-30-gemini-3.8-flash-mcq-misses.md").read_text("utf-8")
    assert "| Flawed item | 6 | key wrong: 232, 247 " in notes
    assert {f"gold/mcq/{n}" for n in (125, 204, 232, 238, 247, 249)} <= ids  # still bundled


def test_the_hres_reward_is_never_offered_as_headroom():
    for name in ("README.md", "SUMMARY.md"):
        text = " ".join((ROOT / name).read_text("utf-8").split())
        assert "so the environment has headroom" not in text
        assert "global analysis" in text or "HRES" not in text
