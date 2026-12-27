# earthgym: what each phase found

[`README.md`](README.md) gives the short version. This page has the main findings in full, then what
each phase found, with the report each number comes from. The seven phases were built from
2026-10-30 to 2026-11-03, and later corrections are in place.

## Main findings, in full

1. A train/test leak in ClimaQA (ICLR 2025). 43 Gold test questions appear word for word, case and
   spacing aside, in the same task of Silver, the set the paper fine-tunes on. 34 of them are
   multiple choice or freeform, all marked as validated by the experts; the other 9 are cloze,
   whose file has no such mark. The claim is about the released files: which Silver rows the paper's
   own runs used is not known. I compared the answers as text (the keyed option's text for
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

### The scores behind the README's table

- The trivial baseline of the storm and heat rows is the best constant answer, 0.05 to 0.35 per
  storm question and 0.05 to 0.27 per heat question; the README gives the mean over the three
  questions. For the forecasts it is the midpoint of persistence and climatology.
- With the rules hidden, Sonnet 5.5 falls from 0.997 to 0.703 on the storms. With the policy terms
  only, it falls from 0.987 to 0.960 on heat.

### `climaqa-v1`, for the record

The fourth environment, [`climaqa-v1`](environments/climaqa_v1/README.md), asks 350 ClimaQA questions
with the exact-overlap leaks removed. Its scores are not a headline: its own notes call six items
flawed (among them wrong keys in gold/mcq/232 and 247), and its cloze grader rejects right answers
([multiple choice notes](reports/climaqa/runs/2026-10-30-gemini-3.8-flash-mcq-misses.md),
[cloze notes](reports/climaqa/runs/2026-10-30-gemini-3.8-flash-cloze-misses.md)). For the record:
Claude Sonnet 5.5 0.874 multiple choice, 0.508 cloze; Qwen3.5-2B 0.710 multiple choice, 0.145 cloze;
Granite 4.0 H-1B 0.584 multiple choice, 0.020 cloze; 0.25 on multiple choice is chance.

## Phase 1: checking ClimaQA before trusting it

[Write-up](reports/climaqa/2026-11-01-phase-1-writeup.md).

- The audit sorts what it finds into defects and flags. Defects break an item: option labels other
  than a) to d), a key that is not an option, empty or identical options, a cloze item with no
  `<MASK>`, an empty cloze answer, and a Gold question that also appears in Silver. Silver is the
  set the paper fine-tunes on (arXiv 2410.16701v2, A.3.2), so an overlap is a train/test leak. Flags
  go to a human: the keyed option repeated in the question, a cloze answer repeated outside the
  blank, several masks for one answer, "all/none of the above" options, and repeated questions
  within a split, noting when the keyed answer text differs.
- The 43 leaked Gold questions are 17 multiple choice, 9 cloze and 17 freeform. The 5 that match
  word for word only in another Silver task are 1 multiple choice and 4 freeform, which makes 48
  distinct questions. The 39 multiple choice and freeform ones all have `Validation=True`; the cloze
  file has no such column. The audit lists 6 across tasks, because gold/mcq/2 leaks both ways
  (`reports/climaqa/SUMMARY.md`, Findings).
- The Gold multiple choice and freeform files still hold the items the experts rejected
  (`Validation=False`: 47 multiple choice, 20 freeform). The authors' evaluation notebooks keep only
  `Validation=True`, which matches the paper's counts, so any other loader has to filter the same
  way. The later ClimaQA scores I checked, OpenCompass's and SciEvalKit's, use the unfiltered
  multiple choice file (`reports/climaqa/SUMMARY.md`, Inventory; `docs/radar.md`).
- The paper's statistics table matches the released files on all six rows I could compare.

## Phase 2: a filtered ClimaQA, and two models on it

[Write-up](reports/climaqa/2026-11-01-phase-2-writeup.md); both models in
`reports/climaqa/2026-11-01-sonnet-vs-gemini.md`.

- These scores are kept for the record and are not a headline: the environment's own notes call six
  items flawed (among them wrong keys in gold/mcq/232 and 247), and its cloze grader rejects right
  answers (`reports/climaqa/runs/2026-10-30-gemini-3.8-flash-mcq-misses.md` and
  `-cloze-misses.md`, decision 0028).
- Clean set v1 keeps 350 items after removing exact overlaps with Silver; 21 near matches stay in,
  unresolved (`reports/climaqa/clean_v1_manifest.json`). On the strict variant without them, 329
  items, the scores barely move: multiple choice 0.871 for both models, cloze 0.739 against 0.513.
- Multiple choice: Gemini 3.8 Flash and Claude Sonnet 5.5 each score 194 of 222, 0.874. 188 items
  are right for both, 22 wrong for both, and 6 right for each model alone (McNemar p 1.0). Cloze:
  0.742 against 0.508; on 18 of Sonnet's 63 misses the last line alone is the key, and crediting
  those still leaves 0.648.
- Both models give the same wrong answer on 18 multiple choice and 11 cloze items: candidates for a
  wrong key, for the expert review.

## Phase 3: forecasts rewarded by skill, checked with WeatherBench 2 metrics

[Write-up](reports/era5/2026-11-01-phase-3-writeup.md).

- Beside the RMSE, the grader reproduces WB2's published ACC for IFS HRES mean sea level pressure at
  72 h, 0.981878, and its bias, -0.406578 Pa (`reports/era5/2026-10-30-wb2-reproduction.md`).
- On 2026-11-13 the same check covered 2 m temperature and the 24 and 48 h leads: all 18 published
  RMSE, ACC and bias values, both variables at 24, 48 and 72 h, agree to float32 precision, the
  largest relative difference 3.0e-9 (`reports/era5/2026-11-13-wb2-reproduction-leads-and-t2m.md`).
- 648 ERA5 point forecasts pass the gold check, of 720 drawn (decision 0021). Against the midpoint,
  item by item, Sonnet 5.5 is higher on 121, lower on 89 and tied on 438. The mean difference is
  +0.0102, with a clustered standard error of 0.0088: no clear difference from a trivial statistical
  forecast was detected. The model used no extended thinking
  (`reports/era5/2026-11-01-claude-sonnet-5-5.md`; baselines, with a mixture fitted on a train
  split, in `reports/era5/items_v1_baselines.md`).
- A linear rule on the numbers the prompt shows, its weights fitted on the same cell's 2020 record,
  earns 0.1393 (SE 0.0104), against 0.1175 for the midpoint and 0.1277 for Sonnet. No clear
  difference from Sonnet was detected, and its lead over the midpoint shrinks at a heavier penalty.
  The fit leaves out every value that another item is scored on but uses dates after the item's, so
  the estimate is retrospective (`reports/era5/2026-12-23-single-cell-ridge.md`).
- IFS HRES earns 0.34 to 0.71 per variable and lead, but it starts from a global analysis and the
  prompt shows one grid cell. Its reward says what the weather allowed, not how much a better model
  could earn from this prompt, which is unknown.

## Phase 4: counting hurricanes by NOAA's rules

[Write-up](reports/ibtracs/2026-11-01-phase-4-writeup.md).

- Beside the ACE figures, the counting code reproduces NCEI's 18 named storms, 11 hurricanes, 5
  major and 2 category 5 hurricanes for 2024 (`reports/ibtracs/2026-11-01-ncei-reproduction.md`).
- With the rules hidden, hours at hurricane strength change the most, from 100 right of 100 to 13;
  peak category goes from 100 to 99, and ACE is 99 both times. The category items test less than
  they seem to: ignoring a row's status gives all 100 keys as well. Of the 87 hours misses, 63
  equal one of two durations rounded to whole hours, and 24 equal neither. The question does not
  say which convention it wants, which is one possible explanation
  (`reports/ibtracs/2026-11-01-rules-shown-vs-hidden.md`).
- Without a name or year in the prompt, 2 of 300 rules-shown replies and 4 of 300 rules-hidden ones
  still name the storm or its season (same report).

## Phase 5: a heat policy's payouts and its basis risk

[Write-up](reports/heat/2026-11-01-phase-5-writeup.md).

- Beside the 2023 counts, the counting code reproduces NWS Phoenix's 70 days in 2024, a 113-day run
  at 100 F, and 145 days at 100 F in 2020 (`reports/heat/2026-11-01-nws-phoenix-reproduction.md`).
- The basis risk is in the data: with Scottsdale's airport as the index, the urban core at Sky
  Harbor has 7 to 42 days a season at 110 F that the index misses (decision 0013).
- With the policy terms alone, missed days drop from 0.96 to 0.89. The model misses 7 of the 8
  items where a missing index value decides the key, all at Deer Valley in 2019: on 6 its answer
  equals the other reading of that missing value, which the terms leave open (on 4 of these it
  equals another misreading too), and on the seventh it is one day from that reading
  (`reports/heat/2026-11-01-rules-shown-vs-terms-only.md`).

## Phase 6: the storm's rows behind a query tool

[Write-up](reports/ibtracs/2026-11-02-phase-6-writeup.md).

- Tools mode asks the same 300 IBTrACS items with the rule left out and each storm's rows behind
  one read-only SQL tool (decision 0023). A first version, run under Inspect's react agent, scores
  0.747 on Sonnet 5.5 against 0.703 with the rows in the prompt. ACE is 99 of 100 again, peak
  category goes back from 99 to 100, and hours rise from 13 to 25, with 16 items right only in that
  run and 4 only with the rows in the prompt, an exact McNemar p of 0.012
  (`reports/ibtracs/2026-11-02-rows-in-prompt-vs-tool-react.md`). The comparison cannot isolate the
  tool's contribution. React also has a system prompt and a submit tool
  (`docs/reviews/phase-6-tools.md`, M1), and tools mode accepts a number with no label, which the
  prompt runs do not: 253 of the 300 submissions, 180 of the 224 right ones, and all 25 right hours
  answers were the number alone.
- Tools mode now runs as a plain tool loop in both harnesses. Its Sonnet run has no reported result
  until it finishes.

## A decision model on the questions with listed answers

[Report](reports/decision/2026-12-28-gemini-decision-2.md), decision 0029.

- Gemini Decision 2 picks one of the options it is given, with a probability for each, and writes no
  text. On ClimaQA's multiple choice it scores 0.919, 204 of 222, against 194 for Claude Sonnet 5.5
  and for Gemini 3.8 Flash. Against Sonnet it is right alone on 12 items and wrong alone on 2 (sign
  test p 0.013); on 1 of the 12, Sonnet's reply had no readable answer.
- On the storms' peak category, with the rule shown, it gets all 100, as Sonnet does. The storm
  questions list six options, while the other models had to write the number.
- It is slightly too modest on ClimaQA: its mean probability for its own answer is 0.875, and it is
  right on 0.919. Of the 143 answers it gave at 0.9 or more, 139 are right.
- One run of a preview model. ClimaQA is public, so any model may have seen its questions, and its
  scores stay off the headline here as well.

## Small open models: where the reward varies

Qwen3.5-2B and Granite 4.0 H-1B, 8 samples an item (decisions 0022 and 0025). An item whose reward
varies across its samples is one a GRPO-style update can learn from, and pass@8 is the chance that
any of 8 samples passes.

| environment | Qwen3.5-2B: items that vary | pass@8 | Granite 4.0 H-1B: items that vary | pass@8 | report |
|---|---|---|---|---|---|
| ClimaQA | 0.417 | 0.711 | 0.151 | 0.463 | `reports/climaqa/2026-11-02-small-models.md` |
| IBTrACS | 0.317 | 0.537 | 0.120 | 0.120 | `reports/ibtracs/2026-11-02-small-models.md` |
| heat | 0.487 | 0.523 | 0.163 | 0.163 | `reports/heat/2026-11-02-small-models.md` |
| ERA5 | 0.352 | 0.352 | 0.304 | 0.304 | `reports/era5/2026-11-02-small-models.md` |

ERA5's rows pass at a reward above 0, the others at reward 1. Qwen3.5-2B writes long replies and
Granite very short ones: each report gives the replies cut at the 4,096-token cap and those with no
parseable answer.

## Phase 7: a small GRPO run

[Write-up](reports/grpo/2026-11-02-phase-7-writeup.md).

- Qwen3.5-2B with a LoRA on climaqa-v1 MCQ, 250 steps on a Kaggle T4, then 8 samples an item with
  the adapter disabled and enabled, under one stop set. On the first 52 train items the mean reward
  went from 0.712 to 0.844: 23 got better, 4 worse and 25 stayed the same (sign test p 0.0003, from the per-item rows; the report rounds it to 0.000). On
  the 52 held-out items, 0.750 to 0.774: 14, 10 and 28 (p 0.54)
  (`reports/grpo/2026-11-13-resample.md`).
- Replies nearly doubled in length, from a median of 380.5 tokens to 688.5 on train and 353.5 to 669
  on test, while the replies cut at the 1,024-token cap fell from 40 to 7 and 39 to 25. The first
  samplings did not share a stop set (`docs/reviews/phase-7-grpo.md`, H1) and gave the same
  headline: 0.728 to 0.832 on train, 0.740 to 0.750 held out (`reports/grpo/2026-11-02-run.md`).

## What it means for RL

- The exact-answer environments of Phases 4 and 5 are saturated for a model as strong as Sonnet
  5.5: told the rules, it gets nearly every item right, so nearly every rollout earns the same
  reward. Not told them, it still gets 0.99 or more on ACE, peak category, trigger days and payout
  events; how it gets there was not looked at. Two questions lose more. One is hours at hurricane
  strength: 55 of the 87 misses are three or six hours short, the rest run from 30 hours short to
  57 too long, and 63 equal one of two durations rounded to whole hours. The other is missed days,
  where 7 of the 11 misses are at Deer Valley in 2019, the one season where a missing index value
  changes the key. A convention that the prompt leaves open is one possible explanation for both;
  slips in the counting are another, and the scores do not tell them apart. If it is the
  convention, my untested guess is that a policy would take it from the reward in a few steps; no
  training run has checked it.
- In its first version, tools mode adds no headroom for Sonnet 5.5 on ACE or peak category. What it
  adds is a rollout whose transcript records how the model read the data, on the same items and
  with the same rule for the number once it is read. The two modes do not accept the same replies:
  tools mode also takes the number alone.
- In the forecasting environment of Phase 3 no language model tested here has shown skill over a
  trivial forecast. How much one could is unknown: the prompt shows one cell, and the one rule fitted
  to such a cell so far earns 0.1393, about 0.02 more than the trivial forecast.

## Spend

$12.2793 of a managed $20 budget on the Anthropic key over 16 runs (a probe projected each run's
cost before it started; the ledger is checked after each run), probes included, all through the
Batch API but the two Phase 6 probes (`reports/spend.md`). Sonnet 5.5 is the only model on that key
(decision 0010). The account ran out of credit during the last run, at a ledger total under $20.
That says nothing about the bill, since the credit it started with is not recorded. The actual bill
is UNKNOWN here. The small models ran on Kaggle's free GPUs. The Gemini 3.8 Flash runs on Vertex AI
are separate and stay as recorded in their reports; so do the 322 calls of Gemini Decision 2 on
2026-12-28, an estimated $0.0248 (decision 0029).

## Limits

- One run per model and condition. The evaluation runs of Phases 2 to 6 and of the small models set
  no seed, and the GRPO result is one training run with one seed, 3407. So the run-to-run spread is
  not measured, and one Phase 4 storm drew two different hours answers from the same model.
- One paid model on the Anthropic key; the Gemini numbers come from runs that cannot be repeated.
