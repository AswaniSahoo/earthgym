# Changelog

What each version of earthgym holds. The day-by-day record is in [`docs/log.md`](docs/log.md).

## 0.1.1, 2026-12-28

- Results for Gemini Decision 2, Google's decision model, on the questions whose answers can be
  listed: it matches 204 of ClimaQA's 222 multiple choice keys and all 100 storm categories
  ([report](reports/decision/2026-12-28-gemini-decision-2.md)). `src/earthgym/decision.py` runs it.

## 0.1.0, 2026-12-28

The first version.

- Three environments with exact, program-checked rewards, each as a verifiers taskset with an
  Inspect task beside it: `era5-forecast-v1` (648 items), `ibtracs-storm-v1` (300) and
  `heat-basis-v1` (300).
- An audit of ClimaQA's released files, which finds 48 test questions word for word, case and
  spacing aside, in Silver, the set its paper fine-tunes on, and `climaqa-v1`, 350 questions with those overlaps removed.
- Results for Claude Sonnet 5.5, Qwen3.5-2B and Granite 4.0 H-1B on all four, for Gemini 3.8 Flash
  on ClimaQA, and trivial baselines ([`reports/`](reports/README.md)).
- Reproductions of numbers published by WeatherBench 2, NOAA NCEI and NWS Phoenix, run again every
  Monday.
- One small GRPO training run on ClimaQA's multiple choice questions, with no reliable gain on
  held-out ones.

Known gaps: my own review of the decision records and the hand checks is not done, no expert has
checked ClimaQA's flagged items, and the current tools mode for the storms has no finished run.

## data-v1, 2026-11-02

Not a version of the code: the [release](https://github.com/AswaniSahoo/earthgym/releases/tag/data-v1)
that keeps the pinned IBTrACS file, so that the storm items can be rebuilt after NOAA updates its
own copy.
