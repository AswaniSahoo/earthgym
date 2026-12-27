# earthgym

[![ci](https://github.com/AswaniSahoo/earthgym/actions/workflows/ci.yml/badge.svg)](https://github.com/AswaniSahoo/earthgym/actions/workflows/ci.yml)
[![reproduce](https://github.com/AswaniSahoo/earthgym/actions/workflows/reproduce.yml/badge.svg)](https://github.com/AswaniSahoo/earthgym/actions/workflows/reproduce.yml)
[![licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)

Weather and climate tests for language models, where a program checks every answer. Each test is
also a reinforcement learning environment: the score is the reward.

The questions come from real data: ERA5 for the weather, NOAA's storm archive for hurricanes and
Phoenix weather stations for heat. The code that reads that data reproduces numbers published by
WeatherBench 2, NOAA and the US National Weather Service, and a job on GitHub checks that every
Monday. For heat that covers one station, Phoenix Sky Harbor. The two airports whose readings decide
the answers have no published number to compare with here.

## Results

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/results-dark.svg">
  <img alt="Mean reward of a trivial baseline and three models in three environments. The table below has the same numbers." src="docs/img/results-light.svg">
</picture>

| environment | the model must | items | trivial baseline | Claude Sonnet 5.5 | Qwen3.5-2B | Granite 4.0 H-1B |
|---|---|---|---|---|---|---|
| [Forecast](environments/era5_forecast_v1/README.md) | forecast pressure or temperature 24 to 72 hours ahead, from one place's recent history | 648 | 0.118 | 0.128 | 0.029 | 0.042 |
| [Cyclones](environments/ibtracs_storm_v1/README.md) | work out a storm's energy, peak category or hours at hurricane strength | 300 | 0.173 | 0.997 | 0.370 | 0.032 |
| [Heat policy](environments/heat_basis_v1/README.md) | count a heat insurance policy's trigger days, payouts or missed days | 300 | 0.137 | 0.987 | 0.217 | 0.028 |

The numbers are mean rewards from 0 to 1 over all items, not over the held-out part alone.

- **Forecast:** the reward grows as the forecast gets closer to the truth than both "no change"
  (persistence) and the usual weather for the date (climatology). The trivial baseline is the
  midpoint of those two.
- **Cyclones and heat policy:** 1 for the exact answer, 0 for anything else, with the counting rules
  in the prompt. The trivial baseline always gives the most common right answer to that kind of
  question.

The small models were asked each item 8 times and Sonnet once. A reply with no readable answer scores
0. That was 9% to 39% of the small models' replies, depending on the model and the environment.

## What I found

1. **48 test questions of a published benchmark are also in its training set.** In the released files
   of ClimaQA (ICLR 2025), 43 Gold test questions appear word for word in the same task of Silver,
   the set its paper fine-tunes on. 5 more appear in another Silver task, which makes 48 distinct
   questions. Case and spacing are not compared. Which Silver rows the paper's own runs used is not known
   ([audit](reports/climaqa/SUMMARY.md)).
2. **A strong model did not clearly beat a trivial forecast.** Claude Sonnet 5.5 earns 0.128
   and the midpoint 0.118: no clear difference was detected. A linear regression fitted on the
   same place's other 2020 data earns 0.139, but it is retrospective, since it also saw later dates
   ([run](reports/era5/2026-11-01-claude-sonnet-5-5.md),
   [rule](reports/era5/2026-12-23-single-cell-ridge.md)).
3. **Two of the three tests are too easy for a strong model.** Told the rules, Sonnet gets nearly
   every storm and heat question right, so they give a model that strong almost nothing to learn
   from. With the storm rules hidden it drops from 0.997 to 0.703
   ([comparison](reports/ibtracs/2026-11-01-rules-shown-vs-hidden.md)).
4. **Training improved the training questions, with no reliable gain on new ones.** In a small
   reinforcement learning run (GRPO) on 170 of ClimaQA's multiple choice questions, Qwen3.5-2B went
   from 0.712 to 0.844 on 52 of them. On 52 held-out questions it went from 0.750 to 0.774, which is
   within the noise. One seed ([write-up](reports/grpo/2026-11-02-phase-7-writeup.md)).
5. **A model that only picks from a list did well where a list exists.** Google's Gemini Decision 2
   writes no text: it gets the possible answers and picks one. It matched the key on 204 of ClimaQA's
   222 multiple choice questions, against 194 for Claude Sonnet 5.5, and got all 100 storm categories
   right, as Sonnet did. The other questions have no short list of answers, so it was not asked them.
   This is one run of a preview model. Some ClimaQA keys look wrong, and any model may have seen its
   public questions before
   ([report](reports/decision/2026-12-28-gemini-decision-2.md)).

[`SUMMARY.md`](SUMMARY.md) has each finding in full, with its limits, and
[`reports/`](reports/README.md) lists every report.

## Status

As of 2026-12-28, version 0.1.1.

| part | state |
|---|---|
| Forecast, cyclone and heat environments | done, each with a train and a test split |
| Checks against published numbers | done for forecasts and cyclones; for heat at one of the four stations |
| ClimaQA audit | done; no climate expert has checked the flagged questions yet |
| [`climaqa-v1`](environments/climaqa_v1/README.md), 350 cleaned ClimaQA questions | usable, but not a headline: an AI reader marked six items as flawed, and the grader rejects some right answers |
| Cyclones with a query tool | unfinished: the current version's run stopped at 225 of 300 items; an earlier version finished, with [caveats](reports/ibtracs/2026-11-02-phase-6-writeup.md) |
| My own review of the design decisions and hand checks | [not done yet](docs/human-checks/README.md), so read those records as drafts |

[`docs/roadmap.md`](docs/roadmap.md) says what is next and [`CHANGELOG.md`](CHANGELOG.md) what each
version holds.

## Quick start

With [uv](https://docs.astral.sh/uv/) and Python 3.12. None of this needs an API key:

    git clone https://github.com/AswaniSahoo/earthgym.git
    cd earthgym
    uv sync --locked --all-groups
    uv run pytest -q tests/test_published_numbers.py   # rebuilds the model reports from the per-item results
    uv run inspect eval src/earthgym/heat/tasks.py@heat_basis --model mockllm/model --limit 3

To test a real model, replace `mockllm/model` with its [Inspect](https://inspect.aisi.org.uk/) name.
Each environment is also a [verifiers](https://github.com/PrimeIntellect-ai/verifiers) package with
its data inside, for training; its own page has the commands. [`docs/reproduce.md`](docs/reproduce.md)
rebuilds the items from the original sources and the reports from the committed results.

## How it is checked

- One module per environment decides every reward, for Inspect and for verifiers alike.
- On every push to `main`, the model-run reports are rebuilt from the committed answers and rewards, byte for
  byte. The models' full replies are not in the repository.
- Tests tie each score on this page to a report (`tests/test_readme_numbers.py`,
  `tests/test_chart.py`). Most compare text and do not compute the score again.
- A separate AI agent wrote a second program that answers the storm and heat questions from the
  prompts alone, and all 600 answers match. That tests the answers, not the source data
  ([decision 0026](docs/decisions/0026-key-oracle.md)).
- AI agents, not people, wrote one [review](docs/reviews/README.md) per phase and reviews of three
  later change sets.

I built this with Claude Code under my direction. [`docs/how-built.md`](docs/how-built.md) says who
decided what.

## Where things are

| path | what |
|---|---|
| [`environments/`](environments/) | the four environments, one installable package each |
| [`src/earthgym/`](src/earthgym/) | the code that reads the data, builds the items and writes the reports |
| [`reports/`](reports/README.md) | every report, with per-item files and [the estimated cost](reports/spend.md) |
| [`docs/decisions/`](docs/decisions/) | why each choice was made |
| [`docs/log.md`](docs/log.md) | what changed, newest first |

## Contributing and citing

Found a wrong answer or a number you cannot reproduce? Please
[open an issue](https://github.com/AswaniSahoo/earthgym/issues/new/choose).
[`CONTRIBUTING.md`](CONTRIBUTING.md) has the set-up and the rules. To cite this work, use
[`CITATION.cff`](CITATION.cff) or GitHub's "Cite this repository" button.

## Licence

The code is under the [MIT licence](LICENSE), copyright 2026 Aswani Kumar Sahoo. The data keeps its
sources' terms: ClimaQA is under Apache-2.0 and ERA5 under CC BY 4.0; for the NOAA records see
[`NOTICE`](NOTICE), which says which files carry what.
