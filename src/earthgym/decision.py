"""Gemini Decision 2, Google's decision model, on the questions with a fixed list of answers
(decision 0029): ClimaQA's 222 multiple choice items and the storms' 100 peak categories.

The model writes no text. It picks one of the options it is given and says how sure it is, so it can
answer only questions whose answers can be listed.

uv run python -m earthgym.decision plan                    # the calls and their cost, no key needed
uv run python -m earthgym.decision run <env> <raw replies>  # GEMINI_API_KEY from the environment
uv run python -m earthgym.decision report                  # the report again, from the results
"""

import argparse
import json
import math
import os
import subprocess
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import climaqa_v1.contract
import climaqa_v1.taskset
import ibtracs_storm_v1.contract
import ibtracs_storm_v1.taskset

from earthgym import results
from earthgym.climaqa.jev import OPEN, count
from earthgym.grpo.report import sign_test

URL = "https://generativelanguage.googleapis.com/v1beta/decisions"
MODEL = "gemini-decision-2"  # a preview: Google may change it under the same name
USD_PER_INPUT_TOKEN = 0.10 / 1e6  # ai.google.dev/gemini-api/docs/pricing, 2026-12-28; no output
CHARS_PER_TOKEN = (
    1.4  # the least seen for the other decision model, so an estimate on the high side
)
LIMIT_USD = 0.10
WAITS_S = (5, 10, 20)  # after HTTP 429 and 5xx
ENVS = {  # environment: what the task is called, and the options
    "climaqa": ("climaqa_mcq", list("ABCD")),
    "ibtracs": ("ibtracs_storm peak_category", list("012345")),
}
NAME = "2026-12-28-gemini-decision-2"
FOLDER = Path("reports/decision")


class CallError(RuntimeError):
    """A call with no usable reply. Its text never holds the key."""


def _body(text: str, instructions: str, criteria: dict) -> dict:
    question = {"type": "choice", "instructions": instructions, "criteria": criteria}
    return {"model": MODEL, "input": text, "questions": {"q": question}}


def asked(env: str) -> list[dict]:
    """Every item as its id, its key and the request that asks it. The model sees what the prompt
    of the environment shows, without the line that says how to write the answer."""
    out = []
    if env == "climaqa":
        for item in climaqa_v1.taskset.records():
            if item["task"] == "mcq":
                options = dict(zip(ENVS[env][1], item["options"], strict=True))
                body = _body(item["question"], "Which option answers the question?", options)
                out.append({"id": item["id"], "key": item["answer"], "body": body})
        return out
    contract = ibtracs_storm_v1.contract
    question, rule = contract.QUESTIONS["peak_category"]
    options = {n: f"Category {n}" for n in ENVS[env][1]}
    for item in ibtracs_storm_v1.taskset.records():
        if item["question"] == "peak_category":
            track = contract.prompt(item).split("\n\nRule. ")[0]
            body = _body(track, f"Rule. {rule}\n\n{question}", options)
            out.append({"id": item["id"], "key": str(item["key"]), "body": body})
    return out


def estimate(body: dict) -> int:
    """The input tokens a request may count, on the high side."""
    return math.ceil(len(json.dumps(body, ensure_ascii=False)) / CHARS_PER_TOKEN)


def call(body: dict, key: str, opener=OPEN, sleep=time.sleep) -> dict:
    """The reply to one request. A busy server is asked again after each of WAITS_S."""
    headers = {"x-goog-api-key": key, "Content-Type": "application/json"}
    for wait in (*WAITS_S, None):
        sent = urllib.request.Request(URL, json.dumps(body).encode(), headers, method="POST")
        try:
            with opener(sent, timeout=60) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as error:
            if wait is None or not (error.code == 429 or error.code >= 500):
                raise CallError(f"{URL} answered HTTP {error.code}") from None
        except (OSError, ValueError) as error:
            raise CallError(f"{URL}: {type(error).__name__}") from None
        sleep(wait)
    raise AssertionError("unreachable")


def collect(asked: list[dict], key: str, raw: Path, limit_usd=LIMIT_USD, send=call) -> dict:
    """Every item's reply by id. Each is added to `raw` as it comes, so a run that stopped goes on
    where it stopped, and nothing is sent when the estimate for the rest is above the limit."""
    lines = raw.read_text("utf-8").splitlines() if raw.exists() else []
    replies = {line["id"]: line["reply"] for line in map(json.loads, lines)}
    left = [a for a in asked if a["id"] not in replies]
    if sum(estimate(a["body"]) for a in left) * USD_PER_INPUT_TOKEN > limit_usd:
        raise RuntimeError(f"the estimate is above the limit of ${limit_usd}")
    raw.parent.mkdir(parents=True, exist_ok=True)
    for a in left:
        replies[a["id"]] = send(a["body"], key)
        with raw.open("a", encoding="utf-8") as file:
            file.write(json.dumps({"id": a["id"], "reply": replies[a["id"]]}) + "\n")
    return {a["id"]: replies[a["id"]] for a in asked}


def row(env: str, a: dict, reply: dict) -> dict:
    """An item's result, rewarded by the environment's own contract."""
    options = sorted(a["body"]["questions"]["q"]["criteria"])
    try:
        answer, tokens = reply["answers"]["q"], count(reply["usage"]["total_input_tokens"])
        choice, spread = answer["choice"], answer["probabilities"]
        sound = choice in options and sorted(spread) == options and tokens is not None
        sound = sound and all(isinstance(p, int | float) and 0 <= p <= 1 for p in spread.values())
    except (LookupError, TypeError):
        sound = False
    if not sound:
        raise CallError(f"{a['id']}: the reply does not answer the request")
    line = f"ANSWER: {choice}"
    if env == "climaqa":
        reward = float(climaqa_v1.contract.mcq_correct(line, a["key"]))
    else:
        value = ibtracs_storm_v1.contract.answer(line)
        reward = ibtracs_storm_v1.contract.reward("peak_category", value, int(a["key"]))
    return {
        "id": a["id"],
        "answer": choice,
        "reward": reward,
        "tokens": [tokens, 0, 0, 0, 0],
        "probabilities": spread,
    }


def scores(rows: list[dict], keys: list[str]) -> dict:
    """Accuracy with its standard error, the mean probability of the chosen option, the Brier
    score over all options (0 is perfect), and how many answers were given at 0.9 or more and
    how many of those are right."""
    n, right = len(rows), [r["reward"] for r in rows]
    accuracy = sum(right) / n
    sure = [r["reward"] for r in rows if r["probabilities"][r["answer"]] >= 0.9]
    off = [
        sum((p - (option == key)) ** 2 for option, p in r["probabilities"].items())
        for r, key in zip(rows, keys, strict=True)
    ]
    return {
        "n": n,
        "accuracy": accuracy,
        "stderr": math.sqrt(accuracy * (1 - accuracy) / (n - 1)),
        "confidence": sum(r["probabilities"][r["answer"]] for r in rows) / n,
        "brier": sum(off) / n,
        "sure": (len(sure), int(sum(sure))),
    }


def shown(s: dict) -> str:
    """The accuracy with its count and, unless every item is right or wrong, its error."""
    error = f", SE {s['stderr']:.3f}" if 0 < s["accuracy"] < 1 else ""
    return f"{s['accuracy']:.3f} ({round(s['accuracy'] * s['n'])} of {s['n']}{error})"


def against(rows: list[dict], sonnet: dict[str, float], silent: set[str]) -> str:
    """The run against Sonnet's, item by item; `silent` holds the items on which Sonnet's reply
    had no readable answer, which a model that only picks cannot do."""
    alone = [r["id"] for r in rows if r["reward"] > sonnet[r["id"]]]
    missed = sum(r["reward"] < sonnet[r["id"]] for r in rows)
    if not alone and not missed:
        return "- Sonnet has the same result on every item."
    p = sign_test(len(alone), missed)
    return (
        f"- Against Sonnet, item by item: right alone on {len(alone)}, wrong alone on {missed}"
        f" (two-sided sign test p {'below 0.001' if p < 0.001 else f'{p:.3f}'}). On"
        f" {len(silent & set(alone))} of the {len(alone)}, Sonnet's reply had no readable answer."
    )


def _sonnet(env: str) -> Path:
    part = "-mcq" if env == "climaqa" else ""
    return Path("reports", env, "results", f"2026-11-01-claude-sonnet-5-5{part}.jsonl")


def _others(env: str) -> dict[str, dict[str, float]]:
    """Each other model's mean reward per item on the same items, from its committed results."""
    folder, part = Path("reports", env, "results"), "-mcq" if env == "climaqa" else ""
    files = {
        "Claude Sonnet 5.5": f"2026-11-01-claude-sonnet-5-5{part}",
        "Qwen3.5-2B, mean of 8": f"2026-11-02-qwen3.5-2b-q8_0-8-samples{part}",
        "Granite 4.0 H-1B, mean of 8": f"2026-11-02-granite-4.0-h-1b-q8_0-8-samples{part}",
    }
    if env == "climaqa":
        files = {"Gemini 3.8 Flash": "2026-10-30-gemini-3.8-flash-mcq", **files}
    out = {}
    for model, name in files.items():
        paid: dict[str, list[float]] = {}
        for r in results.read(folder / f"{name}.jsonl")[1]:
            paid.setdefault(r["id"], []).append(r["reward"])
        out[model] = {i: sum(v) / len(v) for i, v in paid.items()}
    return out


def render(runs: dict[str, tuple[dict, list[dict]]]) -> str:
    """The report of both runs, from their results files alone."""
    lines = [
        "# Gemini Decision 2 on the questions with a fixed list of answers",
        "",
        f"Google's decision model `{MODEL}`, a preview, picks one of the options it is given and",
        "returns a probability for each. It writes no text, so it was asked only the questions",
        "whose answers can be listed (decision 0029). One call per item.",
        "",
    ]
    titles = {
        "climaqa": "ClimaQA multiple choice",
        "ibtracs": "Peak category of a storm, rule shown",
    }
    for env, (_, rows) in runs.items():
        items = asked(env)
        keys = [a["key"] for a in items]
        if [r["id"] for r in rows] != [a["id"] for a in items]:
            raise ValueError(f"{env}: the results are not for the bundled items")
        s, others = scores(rows, keys), _others(env)
        constant = max(keys.count(k) for k in keys) / len(keys)
        lines += [
            f"## {titles[env]}, {s['n']} items",
            "",
            "| model | mean reward |",
            "|---|---|",
            f"| Gemini Decision 2 | {shown(s)} |",
            *(
                f"| {model} | {sum(paid[a['id']] for a in items) / len(items):.3f} |"
                for model, paid in others.items()
            ),
            f"| the most common right answer, every time | {constant:.3f} |",
            "",
        ]
        sonnet = others["Claude Sonnet 5.5"]
        silent = {r["id"] for r in results.read(_sonnet(env))[1] if not r["answer"]}
        brier = "below 0.001" if s["brier"] < 0.001 else f"{s['brier']:.3f}"
        lines += [
            against(rows, sonnet, silent),
            f"- Its mean probability for its own answer is {s['confidence']:.3f}, against"
            f" {s['accuracy']:.3f} right. Brier score {brier}, where 0 is perfect.",
            f"- It gave {s['sure'][0]} answers at a probability of 0.9 or more, and"
            f" {s['sure'][1]} of those are right.",
            "",
        ]
    tokens = {env: head["tokens"]["input"] for env, (head, _) in runs.items()}
    days = sorted({head[k][:10] for head, _ in runs.values() for k in ("started", "completed")})
    lines += [
        "## Settings and cost",
        "",
        f"- Google's Decisions API, `{URL}`, called on {' and '.join(days)} (UTC).",
        f"- {sum(tokens.values()):,} input tokens and no output tokens, an estimated"
        f" ${sum(tokens.values()) * USD_PER_INPUT_TOKEN:.4f} at $0.10 per million.",
        "- The options of a storm question are the six categories, 0 to 5. The other models had to",
        "  write the number themselves, so the storm comparison favours the decision model.",
        "- One run, on a preview model that Google may change under the same name.",
        "- ClimaQA is public, so any of these models may have seen its questions, and some of its",
        "  keys look wrong (decision 0028). Its scores here are not a headline.",
        "",
    ]
    return "\n".join(lines)


def committed() -> dict[str, tuple[dict, list[dict]]]:
    return {env: results.read(FOLDER / "results" / f"{NAME}-{env}.jsonl") for env in ENVS}


def run(env: str, raw: Path) -> None:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise SystemExit("GEMINI_API_KEY is not set")
    started = datetime.now(UTC).isoformat(timespec="seconds")
    items = asked(env)
    replies = collect(items, key, raw)
    rows = [row(env, a, replies[a["id"]]) for a in items]
    commit = ["git", "rev-parse", "--short", "HEAD"]
    head = {
        "task": ENVS[env][0],
        "model": MODEL,
        "items_sha256": results.items_sha256(env),
        "started": started,
        "completed": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": subprocess.run(commit, capture_output=True, text=True, check=True).stdout.strip(),
        "tokens": {"input": sum(r["tokens"][0] for r in rows), "output": 0},
        "log_dir": str(raw),
    }
    out = FOLDER / "results" / f"{NAME}-{env}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(x) + "\n" for x in (head, *rows)), "utf-8")
    print(f"{env}: {len(rows)} items, {head['tokens']['input']} input tokens, written to {out}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Gemini Decision 2 on the listed-answer items.")
    parser.add_argument("do", choices=["plan", "run", "report"])
    parser.add_argument("env", nargs="?", choices=sorted(ENVS))
    parser.add_argument("raw", nargs="?", type=Path, help="where the raw replies go, not in git")
    args = parser.parse_args()
    if args.do == "plan":
        for env in ENVS:
            tokens = [estimate(a["body"]) for a in asked(env)]
            usd = sum(tokens) * USD_PER_INPUT_TOKEN
            print(f"{env}: {len(tokens)} calls, at most {sum(tokens)} tokens, ${usd:.4f}")
    elif args.do == "run":
        if not (args.env and args.raw):
            parser.error("run needs an environment and a file for the raw replies")
        run(args.env, args.raw)
    else:
        (FOLDER / f"{NAME}.md").write_text(render(committed()), "utf-8")


if __name__ == "__main__":
    main()
