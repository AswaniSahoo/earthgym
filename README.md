# earthgym

RL environments and evals for weather and climate whose rewards a program can check. The forecast,
cyclone and heat items come from pinned data on which this repository's code reproduces published
numbers (Findings, 3), for heat at one insured site only, not at the index stations.

| environment | the model must | reward | trivial baseline | Claude Sonnet 5.5 | Qwen3.5-2B | Granite 4.0 H-1B |
|---|---|---|---|---|---|---|
| [`era5-forecast-v1`](environments/era5_forecast_v1/README.md), 648 items | forecast ERA5 pressure or temperature 24 to 72 h ahead from one grid cell's history | skill over persistence and climatology, from 0 to 1 | 0.118, the midpoint of persistence and climatology; 0.139, a linear rule fitted on the rest of the cell's 2020 record (retrospective) | 0.128 | 0.029 | 0.042 |
| [`ibtracs-storm-v1`](environments/ibtracs_storm_v1/README.md), 300 | compute a storm's ACE, peak category or hours at hurricane strength from its track rows | exact answer | 0.05 to 0.35 per question, the best constant answer | 0.997 with the rules shown (saturated), 0.703 hidden | 0.370 | 0.032 |
| [`heat-basis-v1`](environments/heat_basis_v1/README.md), 300 | count a heat policy's trigger days, payout events or missed days from station data | exact answer | 0.05 to 0.27 per question, the best constant answer | 0.987 with the rules shown (saturated), 0.960 with the terms only | 0.217 | 0.028 |

The small models answered each item 8 times with the rules shown, and their columns give the mean
reward. Saturated means a strong model gets nearly every item right, so a policy that strong gets
almost no signal: those versions stay as controls for the ablations and for small models.
[`SUMMARY.md`](SUMMARY.md) gives the detail behind every row, phase by phase.

A fourth environment, [`climaqa-v1`](environments/climaqa_v1/README.md), asks 350 ClimaQA questions
with the exact-overlap leaks removed. Its scores are not a headline: its own notes call six items
flawed (among them wrong keys in gold/mcq/232 and 247), and its cloze grader rejects right answers
([multiple choice notes](reports/climaqa/runs/2026-10-30-gemini-3.8-flash-mcq-misses.md),
[cloze notes](reports/climaqa/runs/2026-10-30-gemini-3.8-flash-cloze-misses.md)). For the record:
Claude Sonnet 5.5 0.874 multiple choice, 0.508 cloze; Qwen3.5-2B 0.710 multiple choice, 0.145 cloze;
Granite 4.0 H-1B 0.584 multiple choice, 0.020 cloze; 0.25 on multiple choice is chance.

## Findings

1. A train/test leak in ClimaQA (ICLR 2025). 43 Gold test questions appear word for word, case and
   spacing aside, in the same task of Silver, the set the paper fine-tunes on. 34 of them are
   multiple choice or freeform, all marked as validated by the experts; the other 9 are cloze,
   whose file has no such mark. I compared the answers as text (the keyed option's text for
   multiple choice), case, spacing and punctuation at the ends aside. For 29 the answer is the same
   in every copy of the same task; for 14 at least one copy words it differently, which does not
   mean that the answers disagree. 5 more match word for word only in another Silver task, so 48
   distinct questions leak. Reworded copies are not counted, so this is a lower bound
   ([`reports/climaqa/SUMMARY.md`](reports/climaqa/SUMMARY.md)). Of the overlaps, `climaqa-v1`
   removes these exact ones only: 21 near matches of Silver that no one has ruled on stay in, and
   its strict variant of 329 items (`-T strict=true`) leaves them out
   ([environment](environments/climaqa_v1/README.md)).
2. Between a frontier model and a trivial forecast, no clear difference was detected. On ERA5,
   Claude Sonnet 5.5 earns 0.1277 and the midpoint of persistence and climatology 0.1175. The
   difference is +0.0102 (SE 0.0085 if the items were independent, 0.0088 clustered by variable and
   issue time), so two standard errors span -0.007 to +0.028 and a small gain stays possible.
   A linear rule fitted on the same cell's 2020 record earns 0.1393 (SE 0.0104). With clustered
   standard errors that is +0.0218 (0.0101) over the midpoint, and no clear difference from Sonnet,
   +0.0116 (0.0102). Its fit leaves out every value that another item is scored on, but it uses the
   rest of 2020, later dates included, so it is a retrospective estimate, not a forecast that could
   have been issued. IFS HRES earns 0.5555, but it starts from a global analysis and the prompt
   shows one grid cell, so its score does not say how much a better model could earn here. That
   ceiling is unknown
   ([model](reports/era5/2026-11-01-claude-sonnet-5-5.md),
   [baselines](reports/era5/items_v1_baselines.md),
   [linear rule](reports/era5/2026-12-23-single-cell-ridge.md)).
3. The data behind the items matches published references. On the pinned WeatherBench 2 subsets
   that the ERA5 items are checked against, the scoring code (`src/earthgym/era5/scores.py`)
   reproduces WeatherBench 2's IFS HRES MSLP 72 h RMSE, 133.890547 Pa, to within 3.2e-8 Pa
   ([report](reports/era5/2026-10-30-wb2-reproduction.md)), and all 18 of its published global RMSE,
   ACC and bias values for MSLP and 2 m temperature at 24, 48 and 72 h to float32 precision
   ([report](reports/era5/2026-11-13-wb2-reproduction-leads-and-t2m.md)); the reward is a separate
   clipped skill score (`environments/era5_forecast_v1/era5_forecast_v1/contract.py`). The code
   that computes the cyclone keys (`src/earthgym/ibtracs/stats.py`) reproduces NOAA NCEI's North
   Atlantic figures, among them 1933's ACE of 258.6 and 2024's of 161.6
   ([report](reports/ibtracs/2026-11-01-ncei-reproduction.md)). The heat station reader and counts
   (`src/earthgym/heat/data.py` and `stats.py`) reproduce NWS Phoenix's counts: 55 days at 110 F or
   more in 2023 and a 31-day run ([report](reports/heat/2026-11-01-nws-phoenix-reproduction.md)).
   That check reads Phoenix Sky Harbor alone, an insured site
   (`tests/test_heat_reproduction.py:9`). The index stations, Scottsdale and Deer Valley
   (`src/earthgym/heat/items.py:14`), which every heat key reads, are checked against no published
   number. The heat keys come from `src/earthgym/heat/policy.py`, which shares that reader and its
   threshold conversion.

A small GRPO run of Qwen3.5-2B on ClimaQA's multiple choice items learned the train items with no
measurable transfer: train items went from 0.712 to 0.844, held-out items from 0.750 to 0.774, with
both samplings under one stop set. One seed
([write-up](reports/grpo/2026-11-02-phase-7-writeup.md)).

## Not finished

- My review. I have not yet confirmed the decision records or done the hand checks, so read them as
  drafted ([`docs/how-built.md`](docs/how-built.md), [sheets](docs/human-checks/README.md)).
- The expert review of ClimaQA's cloze items: no expert has it yet (decision 0005).
- Tools mode for `ibtracs-storm-v1`. Its Sonnet run stopped at 225 of 300 items when the API's
  credit ran out, so it has no reported result. The numbers from a first version carry a caveat
  ([write-up](reports/ibtracs/2026-11-02-phase-6-writeup.md)).

## Quick start

With [uv](https://docs.astral.sh/uv/) and Python 3.12:

    uv sync --locked --all-groups
    uv run pytest -q tests/test_published_numbers.py   # model-run reports, from committed results
    uv run inspect eval src/earthgym/heat/tasks.py@heat_basis --model mockllm/model --limit 3

Each package in `environments/` is a verifiers v1 taskset with its data inside. Each has an Inspect
task beside it in `src/earthgym/`, scored by the same contract module. Verifiers defaults to its
null harness here, which runs no code the model writes; its own default, `bash`, would give the
model a shell on the host. Each taskset also holds out about one group in five as a test split, the
group being the item for ClimaQA, the ISO week of the init time for ERA5, the storm for IBTrACS and
the season for heat: `split="train"` or `"test"` in its config loads one side (decision 0017).

[`docs/reproduce.md`](docs/reproduce.md) rebuilds the data and the ClimaQA audit and runs the
reproductions on that data, re-renders the model-run reports from the committed per-item results
and the ERA5 baselines from the bundled items, and runs fresh evals. The test above covers the
model-run reports only: the baselines need `earthgym.era5.baselines`, and the reproduction tests
skip until the pinned data is on disk. `tests/test_readme_numbers.py` checks that the headline
numbers it lists appear in their reports; it does not recompute them. The `ci` workflow runs on
every push to `main` and every pull request, and the `reproduce` workflow, every Monday, fetches
the ERA5, IBTrACS and heat data and runs their reproductions and item rebuilds. It fails when no
source serves the pinned data; where there are two, as for heat, one may change unnoticed while the
other still serves it (`.github/workflows/`).

## Where things are

- [`SUMMARY.md`](SUMMARY.md): what each phase found, and what it means for RL.
- [`reports/`](reports/): results, per-item files and write-ups.
  [`reports/spend.md`](reports/spend.md) is the ledger of paid runs.
- [`docs/decisions/`](docs/decisions/): why I chose what I chose, in [plain
  words](docs/human-checks/decisions.md) too.
- [`docs/reviews/`](docs/reviews/): one review per phase, written by an AI agent (Claude Fable 5.1,
  and 5.2 from 2026-11-13), not by a person, and reviews of three later change sets, also by AI
  agents ([index](docs/reviews/README.md)).
- [`docs/how-built.md`](docs/how-built.md): built with Claude Code under my direction, and who
  decided what.
- [`docs/roadmap.md`](docs/roadmap.md), [`docs/log.md`](docs/log.md),
  [`docs/radar.md`](docs/radar.md): what is next, what changed, and which tools I watch.

## License

MIT, copyright 2026 Aswani Kumar Sahoo: see [`LICENSE`](LICENSE). It covers the code in this repo
and in the environment packages. The data they and the reports carry keep their sources' terms:
ClimaQA under Apache-2.0, ERA5 under CC BY 4.0, IBTrACS with "full and open access" and WMO
Resolution 40 for commercial use, and GHCN-Daily, which NOAA gives under CC0-1.0 in its public
bucket while NCEI's own pages name no licence (decisions 0027 and 0028). The pinned IBTrACS file is
published as the `data-v1` release asset; the GHCN-Daily station files are not published, only the
heat items derived from them (decisions 0018 and 0027). [`NOTICE`](NOTICE) says which files carry
what, and each package's own `NOTICE` gives the attribution; `docs/radar.md`, decisions 0018, 0027
and 0028, and the ClimaQA dataset card that the `climaqa-v1` `NOTICE` cites give the sources.
