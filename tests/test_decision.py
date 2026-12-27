"""Gemini Decision 2 on the questions with a fixed list of answers (decision 0029)."""

import io
import json
import urllib.error

import pytest

from earthgym import decision, results


def reply(choice="A", spread=None, tokens=100):
    spread = spread or {"A": 0.7, "B": 0.1, "C": 0.1, "D": 0.1}
    answer = {"type": "choice", "choice": choice, "probabilities": spread, "confidence": 0.7}
    return {"answers": {"q": answer}, "usage": {"total_input_tokens": tokens}}


def test_a_climaqa_request_holds_the_question_and_options_and_never_the_key():
    asked = decision.asked("climaqa")
    assert len(asked) == 222
    first = next(a for a in asked if a["id"] == "gold/mcq/0")
    question = first["body"]["questions"]["q"]
    assert first["body"]["model"] == "gemini-decision-2" and question["type"] == "choice"
    assert first["body"]["input"].startswith("Why does the reflectivity increase")
    assert list(question["criteria"]) == ["A", "B", "C", "D"]
    assert question["criteria"]["C"].startswith("Due to the reduction in size of snowflakes")
    assert first["key"] == "C" and "key" not in json.dumps(first["body"])


def test_a_storm_request_shows_what_the_prompt_shows_and_never_the_name():
    from ibtracs_storm_v1 import contract
    from ibtracs_storm_v1.taskset import records

    asked = decision.asked("ibtracs")
    items = {r["id"]: r for r in records()}
    assert len(asked) == 100 and {a["key"] for a in asked} == {"1", "2", "3", "4", "5"}
    for a in asked:
        body, item = a["body"], items[a["id"]]
        rows = contract.prompt(item).split("pressure (mb)\n")[1].split("\n\n")[0]
        assert rows in body["input"] and contract.STATUSES in body["input"]
        text = json.dumps(body)
        assert contract.QUESTIONS["peak_category"][1] in text
        assert item["name"] not in text and item["sid"] not in text
        assert list(body["questions"]["q"]["criteria"]) == ["0", "1", "2", "3", "4", "5"]


def test_the_reward_is_the_environments_own():
    a = next(a for a in decision.asked("climaqa") if a["key"] == "C")
    spread = {"A": 0.2, "B": 0.1, "C": 0.6, "D": 0.1}
    row = decision.row("climaqa", a, reply("C", spread, 150))
    assert row == {
        "id": a["id"],
        "answer": "C",
        "reward": 1.0,
        "tokens": [150, 0, 0, 0, 0],
        "probabilities": spread,
    }
    assert decision.row("climaqa", a, reply("A"))["reward"] == 0.0
    storm = next(a for a in decision.asked("ibtracs") if a["key"] == "3")
    even = {str(n): 1 / 6 for n in range(6)}
    assert decision.row("ibtracs", storm, reply("3", even))["reward"] == 1.0
    assert decision.row("ibtracs", storm, reply("4", even))["reward"] == 0.0


@pytest.mark.parametrize(
    "bad",
    [
        reply("E"),
        reply("A", {"A": 1.0}),
        reply("A", {"A": "1", "B": 0, "C": 0, "D": 0}),
        reply(tokens=None),
        {"answers": {}, "usage": {"total_input_tokens": 1}},
    ],
)
def test_a_reply_that_does_not_answer_the_request_is_refused(bad):
    a = decision.asked("climaqa")[0]
    with pytest.raises(decision.CallError):
        decision.row("climaqa", a, bad)


def test_the_call_sends_the_key_in_its_header_and_an_error_never_shows_it():
    sent = []

    def good(request, timeout):
        sent.append(request)
        return io.BytesIO(json.dumps(reply()).encode())

    def refused(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 403, "secret-key", {}, io.BytesIO(b"no"))

    assert decision.call({"a": 1}, "secret-key", good) == reply()
    assert sent[0].full_url == "https://generativelanguage.googleapis.com/v1beta/decisions"
    assert sent[0].get_header("X-goog-api-key") == "secret-key"
    assert "secret-key" not in sent[0].full_url
    with pytest.raises(decision.CallError) as error:
        decision.call({"a": 1}, "secret-key", refused)
    assert "403" in str(error.value) and "secret-key" not in str(error.value)


def test_a_busy_server_is_asked_again_and_a_run_stops_before_its_limit(tmp_path):
    waits, answers = [], [503, 429, None]

    def busy(request, timeout):
        if status := answers.pop(0):
            raise urllib.error.HTTPError(request.full_url, status, "busy", {}, io.BytesIO(b""))
        return io.BytesIO(json.dumps(reply()).encode())

    assert decision.call({}, "k", busy, waits.append) == reply() and waits == [5, 10]

    asked = decision.asked("climaqa")[:3]
    with pytest.raises(RuntimeError, match="limit"):
        decision.collect(asked, "k", tmp_path / "raw.jsonl", limit_usd=1e-9, send=None)


def test_a_stopped_run_goes_on_where_it_stopped(tmp_path):
    asked, raw, calls = decision.asked("climaqa")[:3], tmp_path / "raw.jsonl", []

    def send(body, key):
        calls.append(body)
        if len(calls) == 2:
            raise decision.CallError("down")
        return reply()

    with pytest.raises(decision.CallError):
        decision.collect(asked, "k", raw, send=send)
    replies = decision.collect(asked, "k", raw, send=send)
    assert len(calls) == 4 and list(replies) == [a["id"] for a in asked]


@pytest.mark.parametrize("env", ["climaqa", "ibtracs"])
def test_the_committed_rewards_are_what_the_contract_pays_today(env):
    head, rows = decision.committed()[env]
    items = decision.asked(env)
    assert head["model"] == decision.MODEL and head["items_sha256"] == results.items_sha256(env)
    assert [r["id"] for r in rows] == [a["id"] for a in items]
    assert head["tokens"]["input"] == sum(r["tokens"][0] for r in rows)
    for a, r in zip(items, rows, strict=True):
        answer = {"choice": r["answer"], "probabilities": r["probabilities"]}
        usage = {"total_input_tokens": r["tokens"][0]}
        assert decision.row(env, a, {"answers": {"q": answer}, "usage": usage}) == r


def test_the_report_re_renders_from_the_committed_results():
    report = (decision.FOLDER / f"{decision.NAME}.md").read_text("utf-8")
    assert report == decision.render(decision.committed())


def test_a_perfect_run_has_no_standard_error_and_equal_runs_no_test():
    assert decision.shown({"n": 100, "accuracy": 1.0, "stderr": 0.0}) == "1.000 (100 of 100)"
    said = decision.shown({"n": 222, "accuracy": 204 / 222, "stderr": 0.0184})
    assert said == "0.919 (204 of 222, SE 0.018)"
    same = decision.against([{"id": "a", "reward": 1.0}], {"a": 1.0}, set())
    assert same == "- Sonnet has the same result on every item."


def test_the_scores_of_a_run():
    rows = [
        {"reward": 1.0, "answer": "A", "probabilities": {"A": 0.95, "B": 0.05}},
        {"reward": 0.0, "answer": "A", "probabilities": {"A": 0.6, "B": 0.4}},
    ]
    found = decision.scores(rows, ["A", "B"])
    assert found["accuracy"] == 0.5 and found["confidence"] == pytest.approx(0.775)
    # Brier over the options: (0.05^2 + 0.05^2 + 0.6^2 + 0.6^2) / 2
    assert found["brier"] == pytest.approx(0.3625)
    assert found["sure"] == (1, 1)  # one answer at 0.9 or more, and it is right
