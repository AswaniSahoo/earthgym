# Reviews

One review per phase, written before the phase closed by a separate reviewer agent (Claude Fable
5.1, defined in `.claude/agents/reviewer.md`, which is pinned to Claude Fable 5.2 from 2026-11-13).
Each review ran the tests and the pipeline, checked results against the raw data, rated the phase
and listed what was missing. The issues it raised were fixed test-first before the phase closed,
except the ones that needed my decision (a licence and a data release, decisions 0015 and 0018), so
the ratings describe the state before those fixes.

`2026-11-13-go-public.md` is not a phase review: it covers the change set that recorded the
repository going public, and its session reported its model as Claude Fable 5.2.

`2026-11-19-jev-provider.md` is not a phase review either: it is an EGM-lite Goldfish diff review
of the Jev provider change (the 2026-11-19 amendment to 0008), by an agent of Google's
Elephant-Goldfish Model plugin, not by `.claude/agents/reviewer.md`.

`2026-12-23-trust-clean-up.md` is not a phase review: it covers the change set of decision 0028, by
Codex (GPT-6.3 Astra) in three independent contexts, the second and the third each after the fixes
that the one before led to. It gives each finding, what came of reproducing it, and the fix.

The reviews cite files and line numbers as they were at the time. `WORKBOARD.md`, which several
of them cite, was later removed; its open items are in `docs/roadmap.md`.
