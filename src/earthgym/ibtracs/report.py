"""Report of a model run on ibtracs-storm-v1, next to the baselines of decision 0011.

uv run python -m earthgym.ibtracs.report <log dir> --out reports/ibtracs/<date>-<model>.md
"""

import argparse
import datetime as dt
import json
import math
import re
import statistics
from pathlib import Path

from ibtracs_storm_v1 import contract
from ibtracs_storm_v1.taskset import records
from inspect_ai.log import EvalLog, list_eval_logs, read_eval_log

from earthgym import ablation, results, spend
from earthgym.ibtracs import stats

TESTS = {  # what a question still tests when its careless reading is right anyway
    "ace": "summing the squares",
    "peak_category": "reading the Saffir-Simpson scale",
    "hurricane_hours": "counting the rows",
}


ROUNDED = (
    "The two durations of the hours question are rounded to whole hours before they are compared "
    "with an answer."
)


def _hours(rows: list) -> dict:
    """Two duration readings of the hours question, each rounded to whole hours: every HU row's
    status held until the next row, and the elapsed time of each spell of consecutive HU rows."""
    times = [dt.datetime.fromisoformat(r[0]) for r in rows]
    hu = [r[1] == "HU" for r in rows]
    gaps = zip(times, times[1:], hu, strict=False)
    holds = sum((later - t).total_seconds() / 3600 for t, later, h in gaps if h)
    spells, start = 0.0, None
    for i, h in enumerate([*hu, False]):
        if h and start is None:
            start = i
        elif not h and start is not None:
            spells += (times[i - 1] - times[start]).total_seconds() / 3600
            start = None
    return {
        "each row's status holds until the next row": round(holds),
        "elapsed time of each hurricane spell": round(spells),
    }


def careless(item: dict) -> dict:
    """The answer each careless reading of the item's rule gives (decision 0011)."""
    rows = item["rows"]
    synoptic = [r for r in rows if r[0][11:] in stats.SYNOPTIC]
    if item["question"] == "ace":
        every = sum(w * w for _, s, w, _ in rows if s in stats.NAMED and w >= 34)
        any_status = sum(w * w for _, _, w, _ in synoptic if w >= 34)
        no_ss = sum(w * w for _, s, w, _ in synoptic if s in ("TS", "HU") and w >= 34)
        return {
            "ACE over every row": round(every / 1e4, 1),
            "ACE ignoring status": round(any_status / 1e4, 1),
            "ACE from TS and HU only": round(no_ss / 1e4, 1),
        }
    if item["question"] == "peak_category":
        peak = max((w for _, s, w, _ in rows if s == "HU"), default=0)
        return {
            "category ignoring status": stats.scale(max(w for _, _, w, _ in rows)),
            "category from synoptic rows only": stats.scale(
                max((w for _, s, w, _ in synoptic if s == "HU"), default=0)
            ),
            "category by the mph thresholds": stats.scale(peak, stats.MPH),
        }
    return {"hours over every HU row": 6 * sum(r[1] == "HU" for r in rows)} | _hours(rows)


def names_storm(reply: str, meta: dict) -> bool:
    """Whether a reply names the storm or its season, words the prompt leaves out."""
    name, season = meta.get("name", ""), str(meta.get("season", ""))
    named = name not in ("", "UNNAMED", "NOT_NAMED") and re.search(
        rf"\b{re.escape(name)}\b", reply, re.I
    )
    return bool(named or (season and re.search(rf"\b{season}\b", reply)))


def best_constant(items: list[dict]) -> tuple[float, float]:
    """The single answer right on the most items of one question, and its accuracy."""
    question, keys = items[0]["question"], [i["key"] for i in items]
    candidates = sorted({round(k, 1) if question == "ace" else k for k in keys})

    def right(value: float) -> float:
        return sum(contract.reward(question, value, k) for k in keys)

    best = max(candidates, key=lambda v: (right(v), -v))
    return best, right(best) / len(keys)


def tool_use(sample) -> dict:
    """How a tools-mode sample used the query tool (decision 0023): its queries, the replies that
    came back as an error, the limit it hit if any, and whether it submitted the number alone."""
    calls = [
        c
        for m in sample.messages
        if m.role == "assistant"
        for c in m.tool_calls or []
        if c.function == "query"
    ]
    replies = [m for m in sample.messages if m.role == "tool" and m.function == "query"]
    turns = [
        m
        for m in sample.messages
        if m.role == "assistant" and any(c.function == "query" for c in m.tool_calls or [])
    ]
    done = sample.output.completion
    return {
        "queries": len(calls),
        "tool_turns": len(turns),
        "query_errors": sum(m.error is not None or m.text.startswith("error:") for m in replies),
        "limit": sample.limit.type if sample.limit else None,
        "bare": contract.answer(done) is None and contract.final_answer(done) is not None,
    }


def rows(log: EvalLog, items: list[dict] | None = None) -> list[dict]:
    """The run's per-item results (earthgym.results), with whether each reply names the storm or
    its season; items defaults to the bundled set. In tools mode the scored completion is the
    submission alone, so the name is looked for in everything the model wrote, and each row
    adds how the item used the tool."""
    by_id = {i["id"]: i for i in (records() if items is None else items)}
    tools = bool(log.eval.task_args.get("tools"))
    out = []
    for s in log.samples or []:
        if s.metadata["key"] != by_id[s.id]["key"]:
            raise ValueError(f"{s.id}: the log's key differs from the item's")
        text = s.output.completion
        if tools:
            text = "\n".join([*(m.text for m in s.messages if m.role == "assistant"), text])
        row = results.row(s) | {"recognized": names_storm(text, s.metadata)}
        out.append(row | tool_use(s) if tools else row)
    return out


def summarize(log: EvalLog, items: list[dict]) -> dict:
    """Accuracy per question with the baselines, the traps the misses fell into, tokens and
    cost of one run."""
    return from_results(results.header(log), rows(log, items), items)


def from_results(head: dict, rows: list[dict], items: list[dict]) -> dict:
    """The summary of a run from its per-item results, read from a log or from the committed
    file (earthgym.results)."""
    by_id = {i["id"]: i for i in items}
    batch = bool(head["settings"].get("batch"))
    answers, paid, item_costs = {}, {}, []
    parse_failures = errors = recognized = 0
    for r in rows:
        recognized += r["recognized"]
        item_costs.append(spend.cost(dict(zip(spend.KINDS, r["tokens"], strict=True)), batch))
        if r.get("error"):
            errors += 1
            answers[r["id"]], paid[r["id"]] = None, 0.0
            continue
        answers[r["id"]] = float(r["answer"]) if r["answer"] else None
        paid[r["id"]] = r["reward"]
        parse_failures += answers[r["id"]] is None
    questions = []
    for q in contract.QUESTIONS:
        group = [by_id[i] for i in paid if by_id[i]["question"] == q]
        if not group:
            continue
        names = list(careless(group[0]))
        misses = [i for i in group if paid[i["id"]] == 0 and answers[i["id"]] is not None]
        questions.append(
            {"question": q, "n": len(group)}
            | {"accuracy": statistics.fmean(paid[i["id"]] for i in group)}
            | {"best_constant": best_constant(group)}
            | {
                "baselines": {
                    name: statistics.fmean(
                        contract.reward(q, careless(i)[name], i["key"]) for i in group
                    )
                    for name in names
                },
                "traps": {
                    name: sum(
                        contract.reward(q, answers[i["id"]], careless(i)[name]) == 1.0
                        for i in misses
                    )
                    for name in names
                },
                "explained": sum(
                    any(
                        contract.reward(q, answers[i["id"]], careless(i)[name]) == 1.0
                        for name in names
                    )
                    for i in misses
                ),
            }
        )
    rewards = list(paid.values())
    t, settings = head["tokens"], head["settings"]
    tools = bool(head["task_args"].get("tools"))
    summary = {
        "model": head["model"],
        "label": head["model"].split("/")[-1],
        "n": len(rewards),
        "ids": [r["id"] for r in rows],
        "parse_failures": parse_failures,
        "errors": errors,
        "rules": head["task_args"].get("rules", True) and not tools,
        "recognized": recognized,
        "recognized_what": "name the storm or its season",
        "reward": statistics.fmean(rewards),
        "stderr": statistics.stdev(rewards) / len(rewards) ** 0.5 if len(rewards) > 1 else 0.0,
        "questions": questions,
        "tokens": t,
        "batch": batch,
        "cost": spend.cost(t, batch),
        "item_costs": item_costs,
        "commit": head["commit"],
        "generate_config": ", ".join(f"{k} {v}" for k, v in settings.items()) or "none",
        "inspect_ai": head["inspect_ai"],
        "started": head["started"],
        "completed": head["completed"],
        "log": head["log"],
    }
    if not tools:
        return summary
    queries = [r["queries"] for r in rows]
    return summary | {
        "tools": True,
        "tool_use": {
            "queries": sum(queries),
            "median": statistics.median(queries),
            "max": max(queries),
            "none": queries.count(0),
            **(
                {"multi_turn": sum(r["tool_turns"] > 1 for r in rows)}
                if all("tool_turns" in r for r in rows)
                else {}
            ),
            "errors": sum(r["query_errors"] for r in rows),
            "items_with_errors": sum(r["query_errors"] > 0 for r in rows),
            "limit": sum(r["limit"] is not None for r in rows),
            "limit_paid": sum(r["limit"] is not None and r.get("reward") == 1.0 for r in rows),
            "bare": sum(r["bare"] for r in rows),
        },
    }


def render(s: dict) -> str:
    t, n, tools = s["tokens"], s["n"], s.get("tools", False)
    mode = " (tools mode)" if tools else "" if s["rules"] else " (rules hidden)"
    how = ", with each question's rule left out of the prompt."
    if tools:
        how = (
            ", with each storm's rows behind the query tool and each question's rule left out "
            "of the prompt (decision 0023)."
        )
    lines = [
        f"# ibtracs-storm-v1 on {s['label']}{mode}",
        "",
        f"Model `{s['model']}` on {n} items, scored by ibtracs_storm_v1/contract.py at commit "
        f"{s['commit']}" + ("." if s["rules"] else how),
        "",
        "## Result",
        "",
        f"Accuracy {s['reward']:.3f} (stderr {s['stderr']:.3f}) over all {n} items, parse "
        "failures and errors scored 0. Each answer is right or wrong against the exact key "
        "(decision 0011).",
        "",
        (
            f"Final replies without a parseable answer: {s['parse_failures']} of {n}."
            if tools
            else f"Replies without a parseable answer line: {s['parse_failures']} of {n}."
        )
        + f" Samples that errored: {s['errors']}.",
        "",
        "Accuracy per question, with the best constant answer and each careless reading of the "
        "rule as baselines:",
        "",
        "| question | answer by | n | accuracy |",
        "|---|---|---|---|",
    ]
    for r in s["questions"]:
        q, k = r["question"], r["n"]
        value, constant = r["best_constant"]
        lines.append(f"| {q} | model | {k} | {r['accuracy']:.3f} |")
        lines.append(f"| {q} | best constant ({value:g}) | {k} | {constant:.3f} |")
        lines += [f"| {q} | {name} | {k} | {acc:.3f} |" for name, acc in r["baselines"].items()]
    lines += [
        "",
        "Wrong answers by the model that equal a careless reading of the rule:",
        "",
        "| question | careless reading | model misses that match |",
        "|---|---|---|",
    ]
    for r in s["questions"]:
        lines += [f"| {r['question']} | {name} | {c} |" for name, c in r["traps"].items()]
    if tools:
        u = s["tool_use"]
        lines += [
            "",
            "## Tool use",
            "",
            f"{u['queries']} queries in all, a median of {u['median']:g} an item and at most "
            f"{u['max']}; {u['none']} of {n} items answered without a query. "
            + (
                f"{u['multi_turn']} of {n} items queried in more than one turn. "
                if "multi_turn" in u
                else ""
            )
            + f"{u['errors']} queries came back as an error, on {u['items_with_errors']} items. "
            f"{u['limit']} of {n} items stopped at a limit before a final reply; they are scored "
            f"on their last reply ({u['limit_paid']} right). {u['bare']} of {n} final replies "
            "were the number alone, without the answer line, which tools mode accepts (decision "
            "0023).",
        ]
    api = "the Batch API, at half price" if s["batch"] else "the standard API"
    lines += [
        "",
        "## Tokens and cost",
        "",
        f"{t['input']} input and {t['output']} output tokens, {t['reasoning']} of the output "
        f"reasoning; cache writes {t['cache_write']}, cache reads {t['cache_read']}. Sent "
        f"through {api}. At the prices in reports/spend.md (Anthropic's pricing page, fetched "
        f"2026-11-01): ${s['cost']:.4f}, or ${s['cost'] / n:.5f} an item.",
        "",
        "## Run config",
        "",
        f"- Generate settings: {s['generate_config']}; the rest are the provider's defaults "
        "(decision 0010).",
        f"- inspect_ai {s['inspect_ai']}; run from {s['started']} to {s['completed']}.",
        f"- Log `{s['log']}` (not in git).",
        "- Prompt, rules, answer parser and reward: environments/ibtracs_storm_v1/"
        "ibtracs_storm_v1/contract.py at the commit above.",
        "",
        "## Limits",
        "",
        "- One reply per item, with no seed or temperature set, so a rerun gives other replies;",
        "  the run-to-run spread is not measured.",
        f"- The prompt leaves out the name and year, yet {s['recognized']} of {n} "
        f"{'transcripts' if tools else 'replies'} name the storm or its season: a model can "
        "recognize a famous track.",
        "- North Atlantic storms from 1980 to 2025 only. "
        + (
            "Each storm's rows are behind the query tool and each rule is left out of the "
            "prompt: the rules-hidden run, with the rows in the prompt, is the comparison "
            "(decision 0023)."
            if tools
            else "The rules are in the prompt: this run is the control for the rules-hidden "
            "ablation."
            if s["rules"]
            else "Each rule is left out of the prompt; the rules-shown run is the control."
        ),
        "- The cost uses the token counts in the log; the Anthropic Console's bill is not read.",
    ]
    for r in s[
        "questions"
    ]:  # a careless reading that is mostly right shows a trap that rarely bites
        for name, acc in r["baselines"].items():
            if acc >= 0.9:
                lines.append(
                    f"- {r['question']}: '{name}' is right on {round(acc * r['n'])} of {r['n']} "
                    f"items, so on these storms the question mostly tests {TESTS[r['question']]}, "
                    "not the rule's choice of rows (decision 0011)."
                )
    return "\n".join([*lines, ""])


def render_pair(shown: dict, hidden: dict) -> str:
    """The rules-shown and rules-hidden runs side by side (the ablation in decision 0011)."""
    text = ablation.render_pair(
        shown,
        hidden,
        "ibtracs-storm-v1",
        "rules hidden",
        "the rule left out (`-T rules=false`)",
        "hidden",
    )
    return f"{text}\n{ROUNDED}\n"


def flips(hidden: list[dict], tools: list[dict], items: list[dict]) -> dict:
    """Per question, the items right only with the rows in the prompt and right only with the
    tool, from two runs' per-item results, with the exact two-sided McNemar p-value on those
    discordant pairs (a binomial test at one half); and how many the tool run gets right, with
    how many of those were the number alone, which only tools mode reads. An errored item counts
    as wrong."""
    h, t = ({r["id"]: r.get("reward") == 1.0 for r in run} for run in (hidden, tools))
    alone = {r["id"] for r in tools if r.get("bare")}
    if set(h) != set(t):
        raise ValueError("the runs are not over the same items")
    question = {i["id"]: i["question"] for i in items}
    out = {}
    for q in dict.fromkeys(question[i] for i in h):
        ids = [i for i in h if question[i] == q]
        a = sum(h[i] and not t[i] for i in ids)
        b = sum(t[i] and not h[i] for i in ids)
        tail = sum(math.comb(a + b, k) for k in range(min(a, b) + 1)) / 2 ** (a + b)
        right = [i for i in ids if t[i]]
        out[q] = {"prompt_only": a, "tool_only": b, "p": min(1.0, 2 * tail)}
        out[q] |= {"tool_right": len(right), "bare": len(alone.intersection(right))}
    return out


def render_tools(
    shown: dict, hidden: dict, tools: dict, pairs: dict | None = None, also: str | None = None
) -> str:
    """The tools-mode run beside the two prompt runs of one model over the same items (decision
    0023): the rules and rows in the prompt, the rule left out, and the rule left out with the
    rows behind the query tool. Rules hidden and tools differ in where the rows are and in the
    replies they accept, and in `also` when it names something more; pairs, when given, are
    their paired counts."""
    if not tools.get("tools"):
        raise ValueError("the third run is not a tools-mode run")
    runs = (shown, hidden, tools)
    if len({r["model"] for r in runs}) > 1:
        raise ValueError(f"the runs are of different models: {[r['model'] for r in runs]}")
    if any(len(set(r["ids"])) != len(r["ids"]) for r in runs):
        raise ValueError("a run repeats an item id")
    if any(set(r["ids"]) != set(shown["ids"]) for r in runs):
        raise ValueError("the runs are not over the same items")
    by = [{q["question"]: q for q in r["questions"]} for r in runs]
    names = [q["question"] for q in shown["questions"] if all(q["question"] in b for b in by)]
    lines = [
        "# ibtracs-storm-v1: the rows in the prompt against a query tool",
        "",
        f"Model `{shown['model']}` on the same {shown['n']} items three ways: the rules and the "
        "rows in the prompt; the rule left out (`-T rules=false`); and the rule left out with "
        "the rows behind the query tool (`-T tools=true`, decision 0023).",
        "",
        "| question | n | rules shown | rules hidden | tools |",
        "|---|---|---|---|---|",
    ]
    for q in names:
        a, h, t = (b[q]["accuracy"] for b in by)
        lines.append(f"| {q} | {by[0][q]['n']} | {a:.3f} | {h:.3f} | {t:.3f} |")
    lines += [
        f"| all | {shown['n']} | {shown['reward']:.3f} | {hidden['reward']:.3f} | "
        f"{tools['reward']:.3f} |",
        "",
        "Wrong answers that equal a careless reading of the rule, with the rows in the prompt "
        "and with the tool:",
        "",
        "| question | careless reading | rules hidden | tools |",
        "|---|---|---|---|",
    ]
    for q in names:
        lines += [
            f"| {q} | {name} | {c} | {by[2][q]['traps'].get(name, 0)} |"
            for name, c in by[1][q]["traps"].items()
        ]
    second = f" and in {also}" if also else ""
    lines += [
        "",
        ROUNDED,
        "",
        "## What the tool changes",
        "",
        f"Both runs leave the rule out. They differ in where the rows are{second}. They are also "
        "scored differently: tools mode also accepts a reply that is the number alone, and the "
        "prompt runs want the answer line. The rule for the number once it is read is the same. "
        "Per question:",
        "",
    ]
    for q in names:
        h, t = by[1][q]["accuracy"], by[2][q]["accuracy"]
        verdict = (
            "about the same (within five points)"
            if abs(t - h) < 0.05
            else f"lower by {h - t:.3f}"
            if t < h
            else f"higher by {t - h:.3f}"
        )
        lines.append(
            f"- {q}: {h:.3f} with the rows in the prompt, {t:.3f} with the tool: {verdict}."
        )
    if pairs:
        lines += [
            "",
            "Items that only one of the two runs gets right, per question, with an exact "
            "two-sided McNemar test on them (each run answers each item once):",
            "",
            "| question | right only with the rows in the prompt | right only with the tool | p |",
            "|---|---|---|---|",
        ]
        lines += [
            f"| {q} | {pairs[q]['prompt_only']} | {pairs[q]['tool_only']} | {pairs[q]['p']:.3f} |"
            for q in names
        ]
        lines += [
            "",
            "Right answers of the tool run that were the number alone, which the prompt runs would "
            "not accept:",
            "",
            "| question | right with the tool | of them the number alone |",
            "|---|---|---|",
        ]
        lines += [f"| {q} | {pairs[q]['tool_right']} | {pairs[q]['bare']} |" for q in names]
    return "\n".join([*lines, ""])


def main() -> None:
    parser = argparse.ArgumentParser(description="Report a model run on ibtracs-storm-v1.")
    parser.add_argument("log_dir")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--hidden", help="log dir of the rules-hidden run: write the pair")
    parser.add_argument(
        "--tools", help="log dir of the tools-mode run: with --hidden, write all three"
    )
    parser.add_argument("--also", help="with --tools: a second difference between the two runs")
    args = parser.parse_args()

    def one(path: str) -> EvalLog:
        logs = [read_eval_log(info) for info in list_eval_logs(path)]
        if [x.status for x in logs] != ["success"]:
            raise SystemExit(f"want one successful log in {path}")
        return logs[0]

    s = summarize(one(args.log_dir), records())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.tools:
        if not args.hidden:
            raise SystemExit("--tools needs --hidden")
        hidden, tools = one(args.hidden), one(args.tools)
        pairs = flips(rows(hidden), rows(tools), records())
        text = render_tools(
            s, summarize(hidden, records()), summarize(tools, records()), pairs, args.also
        )
        args.out.write_text(text, "utf-8")
        print(f"three-run report written to {args.out}")
        return
    if args.hidden:
        args.out.write_text(render_pair(s, summarize(one(args.hidden), records())), "utf-8")
        print(f"pair report written to {args.out}")
        return
    args.out.write_text(render(s), "utf-8")
    args.out.with_suffix(".json").write_text(json.dumps(s, indent=1, default=str), "utf-8")
    print(f"{s['n']} items, accuracy {s['reward']:.3f}, written to {args.out}")


if __name__ == "__main__":
    main()
