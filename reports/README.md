# Results

Every report of this repository, by environment. The date in a file name is the day of the run or the
check, except where the report says otherwise. `<env>/results/` holds the per-item results that the
model-run reports are rebuilt from (decision 0019), and [`SUMMARY.md`](../SUMMARY.md) says what the
results mean.

State: **final** means that nothing is left to run, **superseded** that a later report replaces its
numbers, and **open** that a step is missing.

## Forecast: `era5-forecast-v1`

| report | what it shows | state |
|---|---|---|
| [Write-up](era5/2026-11-01-phase-3-writeup.md) | how the environment works and what it found, on the 720 items first drawn | superseded by the reports below for the numbers |
| [Claude Sonnet 5.5](era5/2026-11-01-claude-sonnet-5-5.md) | 720 forecasts, of which the 648 kept items count | final |
| [Small models](era5/2026-11-02-small-models.md) | Qwen3.5-2B and Granite 4.0 H-1B, 8 samples an item | final |
| [Baselines](era5/items_v1_baselines.md) | persistence, climatology, their midpoint and IFS HRES | final |
| [Linear rule](era5/2026-12-23-single-cell-ridge.md) | a rule fitted on one cell's year, retrospective | final |
| [Reproduction, first scores](era5/2026-10-30-wb2-reproduction.md) | three WeatherBench 2 scores for one variable at one lead time | final |
| [Reproduction, all 18 scores](era5/2026-11-13-wb2-reproduction-leads-and-t2m.md) | two variables at three lead times | final |

## Cyclones: `ibtracs-storm-v1`

| report | what it shows | state |
|---|---|---|
| [Write-up](ibtracs/2026-11-01-phase-4-writeup.md) | how the environment works and what it found | final |
| [Claude Sonnet 5.5](ibtracs/2026-11-01-claude-sonnet-5-5.md) | 300 questions, rules shown | final |
| [Claude Sonnet 5.5, rules hidden](ibtracs/2026-11-01-claude-sonnet-5-5-rules-hidden.md) | the same questions without the rules | final |
| [Rules shown against hidden](ibtracs/2026-11-01-rules-shown-vs-hidden.md) | the two runs side by side | final |
| [Small models](ibtracs/2026-11-02-small-models.md) | Qwen3.5-2B and Granite 4.0 H-1B, 8 samples an item | final |
| [Reproduction](ibtracs/2026-11-01-ncei-reproduction.md) | NOAA NCEI's published season figures | final |
| [Query tool, write-up](ibtracs/2026-11-02-phase-6-writeup.md) | the storm's rows behind an SQL tool | open: the run of the current version stopped at 225 of 300 items |
| [Query tool, first version](ibtracs/2026-11-02-claude-sonnet-5-5-tools-react.md) | 300 questions, read with the caveats in the write-up | final |
| [Rows in the prompt against the tool](ibtracs/2026-11-02-rows-in-prompt-vs-tool-react.md) | the three runs side by side | final |

## Heat policy: `heat-basis-v1`

| report | what it shows | state |
|---|---|---|
| [Write-up](heat/2026-11-01-phase-5-writeup.md) | how the environment works and what it found | final |
| [Claude Sonnet 5.5](heat/2026-11-01-claude-sonnet-5-5.md) | 300 questions, rules shown | final |
| [Claude Sonnet 5.5, terms only](heat/2026-11-01-claude-sonnet-5-5-terms-only.md) | the same questions with the policy terms alone | final |
| [Rules shown against terms only](heat/2026-11-01-rules-shown-vs-terms-only.md) | the two runs side by side | final |
| [Small models](heat/2026-11-02-small-models.md) | Qwen3.5-2B and Granite 4.0 H-1B, 8 samples an item | final |
| [Reproduction](heat/2026-11-01-nws-phoenix-reproduction.md) | NWS Phoenix's published counts, at Sky Harbor only | final |

## ClimaQA: the audit and `climaqa-v1`

The scores are for the record and not a headline: an AI reader marked six items as flawed, no expert
has confirmed that, and the cloze grader rejects some right answers.

| report | what it shows | state |
|---|---|---|
| [Audit](climaqa/SUMMARY.md) | test questions that are also in the released training set, and every other fault found | final |
| [Audit, write-up](climaqa/2026-11-01-phase-1-writeup.md) | the same in plain prose | final |
| [Filtered set, write-up](climaqa/2026-11-01-phase-2-writeup.md) | what was removed, and two models on what is left | final |
| [Claude Sonnet 5.5](climaqa/runs/2026-11-01-claude-sonnet-5-5.md) | 350 questions | final |
| [Gemini 3.8 Flash](climaqa/runs/2026-10-30-gemini-3.8-flash.md) | 350 questions | final |
| [Sonnet against Gemini](climaqa/2026-11-01-sonnet-vs-gemini.md) | the two runs side by side | final |
| [Missed multiple choice](climaqa/runs/2026-10-30-gemini-3.8-flash-mcq-misses.md) | each of Gemini's misses, read one by one | final |
| [Missed cloze](climaqa/runs/2026-10-30-gemini-3.8-flash-cloze-misses.md) | the same for the fill-in-the-blank questions | final |
| [Small models](climaqa/2026-11-02-small-models.md) | Qwen3.5-2B and Granite 4.0 H-1B, 8 samples an item | final |
| [Third reader](climaqa/runs/2026-10-31-jev-third-reader.md) | a third model sorts 83 questions: 61 misses, 2 flagged ones and 20 that were answered right | final |
| [Sheet for an expert](climaqa/expert_review_v2.md) | what a domain expert is asked to check | open: no expert has it yet |

## Training: a small GRPO run on `climaqa-v1`

| report | what it shows | state |
|---|---|---|
| [Write-up](grpo/2026-11-02-phase-7-writeup.md) | what the model learned, and why no transfer is claimed | final |
| [Before and after, one stop set](grpo/2026-11-13-resample.md) | the numbers the write-up uses | final |
| [The training run](grpo/2026-11-02-run.md) | 250 steps, with its own before and after | superseded by the report above for the before and after |
| [Smoke run](grpo/2026-11-02-smoke.md) | 10 steps, to test the set-up | final |

## Decision model: Gemini Decision 2

| report | what it shows | state |
|---|---|---|
| [Report](decision/2026-12-28-gemini-decision-2.md) | 222 ClimaQA multiple choice questions and 100 storm categories, beside the other models | final |

## Cost

[`spend.md`](spend.md) lists every run on the Anthropic key with its tokens and price: an estimate of
$12.2793 from the logged tokens. The actual bill is not known, and the Gemini runs are not included.
The decision model's run is an estimated $0.0248, in its own report.
