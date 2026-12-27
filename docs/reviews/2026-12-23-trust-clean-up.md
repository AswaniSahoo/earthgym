# Review: the trust clean-up, 2026-12-23

Not a phase review. It covers the first version of the change set behind decision 0028: the numeric
answer parser, the heat pin, the single-cell ridge, the regrade test and the corrected claims.

The reviewer was Codex (GPT-6.3 Astra), independent context: it got a copy of the tree and the
diff, no session history and no network, and it changed no code. Its verdict was "Not ready", with
13 findings: one blocker, four high, six medium and two low. The copy had no logged replies and no
pinned WeatherBench 2 subsets, so it could not check the replay or the ridge numbers on real data.

Each finding was reproduced in the working tree before anything changed, and each code fix landed
test-first. One finding came from the copy itself and needed no change.

| # | severity | finding | resolution |
|---|---|---|---|
| 1 | blocker | The human-checks digest lists decision 0029, which is not in the tree. | No change to the code. 0029 is a separate piece of work, and its digest row is committed with it. |
| 2 | high | `ANSWER: 1e308` crashes the ACE reward, and `1.000000001` earns a permitted tenth. | Fixed. |
| 3 | high | A long malformed last line takes quadratic time. | Fixed. |
| 4 | high | Some ridge fits read values that other items are scored on. | Fixed: a stricter fit is now the reported one, and both are called retrospective. |
| 5 | high | The regrade test misses real scoring paths. | Fixed, and its claim narrowed. |
| 6 | medium | Hidden reasoning and unpaired marks still earn credit. | Fixed. |
| 7 | medium | Units: pA passes as Pa, and correct spacing is refused. | Fixed. |
| 8 | medium | A nonzero number that underflows earns a key of zero. | Fixed. |
| 9 | medium | Some failures of the first heat source stop the fetch. | Fixed. |
| 10 | medium | The leak claims say more than was compared. | Fixed. |
| 11 | medium | "Ties" and "no model" say more than the ERA5 numbers do. | Fixed. |
| 12 | low | The storm misses are not a constant offset. | Fixed. |
| 13 | low | "No seed" is wrong for the GRPO run. | Fixed. |

## 1. Decision 0029 missing

Not reproduced in the working tree, which holds 0029 and passes `tests/test_human_checks.py`. The
file was left out of the review copy. 0029 is a separate piece of work, so the record and its digest
row are committed with that work and not with this one. The reviewer's three
other failures came from its sandbox: no git HEAD, and no permission to open a local socket.

## 2. The ACE reward

Reproduced: `ANSWER: 1e308` raised `OverflowError` in `contract.reward`, and `ANSWER: 1.000000001`
earned 1 on a key of 1.05, whose permitted tenths are 1.0 and 1.1. The crash on the plain line is
older than this change set. The reward multiplied by ten and rounded. It now compares the parsed
value with the permitted tenths themselves (`tests/test_ibtracs_contract.py`).

## 3. Quadratic time

Reproduced: 4,000, 8,000 and 16,000 digits followed by an X took 0.19, 0.74 and 3.8 s, 32,000
passed 5 s, and `#` with 32,000 spaces took 3.1 s. The patterns let one text match in many ways.
Each now matches in one way: 32,000 digits take 0.0015 s. 18 kinds of failing line, 100,000
characters each, must finish within 0.5 s of processor time; the slowest took 0.26 s
(`tests/test_answer_lines.py`).

The number pattern is a little stricter than the one the reviewer proposed: it wants a digit after
the decimal point, and `72.` is read by dropping one full stop at the end.

## 4. Ridge fits that read scored values

Reproduced: 93 of the 648 fits read another item's truth, through 96 ordered pairs. In 94 pairs the
truth is also a training target, in 14 a train item's fit reads a test item's truth, and 626 fits
use later inits.

The stricter fit leaves out every training row whose inputs or target touch, at the same cell and
variable, the truth of any other scored item: 660 rows over those 93 fits. It was made the reported
number before it was computed. It earns 0.1393 (SE 0.0104); the first fit earned 0.1391 (SE
0.0103). So the overlap had not raised the score. The first fit stays in the report as the
retrospective estimate it is.

Both use the rest of 2020, dates after the item's included. The README, decision 0028 and the
report now say that both are retrospective. The per-item forecasts are in
`reports/era5/2026-12-23-single-cell-ridge.csv`.

## 5. The regrade test

Reproduced: with `final_answer` replaced by a function that returns None, the old test still passed
all 22 files. 5,540 of the 22,398 stored rows have no answer, and the react run has 253 bare rows,
180 of them rewarded.

The test now sends the tools runs through `final_answer`, writes bare rows back as bare numbers,
and has a second test that breaks `final_answer` and expects the rewarded rows to fail. Its
docstring and 0028 say what it proves: stored answers earn stored rewards. It says nothing about
how a reply is read. The replay of the logged replies does, but those logs are local, so nobody
else can repeat it.

Not done: committing the replies' last lines, failures included, which the reviewer suggested. It
would change every results file. The reviewer is also right that 0028 held some answer forms back
after their effect on Granite's scores was known; 0028 now says so.

## 6. Hidden reasoning and unpaired marks

Reproduced, all of them: `<think><think>x</think>`, `<thinking>x</think>`, `72*`, `72..` and
`3*events` earned 1. Think tags are now matched by name and depth, and only one closing tag may
lack its opener, since a chat template can open the block. Marks come off in pairs, and one full
stop comes off at the end.

## 7. Units and spaces

Reproduced: `101281.0 pA` earned 1 as pascals; a no-break or narrow space before the unit, and
`\boxed{ANSWER: 72}`, were no answer. SI symbols are now matched by case and words are not. Any
horizontal Unicode space may stand around the parts. A boxed whole line is read.

## 8. Underflow

Reproduced: `1e-400` and `-1e-999` earned 1 on a key of zero, and 34 heat keys are zero. A number
that is not zero and becomes zero as a float is now no answer. For counts and ACE the number must
be the one written, so `72.00000000000000001` is no answer. The old test held that last case as a
72; it was wrong and is gone.

## 9. The heat fallback

Reproduced: a body cut short raised `IncompleteRead`, a blank row `IndexError` and a damaged copy
on disk `BadGzipFile`, and the second source was not asked. Each is now a failure of that source
only, and a damaged copy counts as a miss (`tests/test_heat_data.py`). The README,
`docs/reproduce.md` and 0028 say that the job fails when neither source serves the pinned rows, and
that one source may change unnoticed.

## 10. What the leak count shows

Reproduced from `reports/climaqa/findings.json` and the pinned files: 43 same-task Gold questions
(17 multiple choice, 9 cloze, 17 freeform), 6 across tasks, 5 of them new, 48 in all.

- "Validated" held for 39 of the 48. The Gold cloze file has no `Validation` column.
- "The same answer" is the same text, case and spacing aside, in every matching Silver row: 29 of
  the 43. For 14 at least one row has another text. Read side by side, most look like the same
  answer in other words (gold/mcq/158 may not be), so "a different answer" was not established.
- `climaqa-v1` also leaves out items for reasons that are not leaks. The README now says that, of
  the overlaps, only the exact ones are removed.

The README, `SUMMARY.md`, the phase 1 write-up, the environment's README and the draft issue to the
authors, which has not been sent, are corrected.

## 11. The ERA5 comparison

Reproduced: Sonnet minus the midpoint is +0.0102, SE 0.0085 with the items as independent and
0.0088 clustered by variable and init (521 groups), so two clustered errors span -0.0074 to
+0.0278. The README says that no clear difference was detected and gives the interval. `SUMMARY.md`
says "no language model tested here". The ridge report gives both errors for each comparison.

## 12. The storm misses

Reproduced: of 87 misses on the hours question with the rule hidden, 29 are short by six hours and
26 by three, 12 are too high, and they run from 30 hours short to 57 too long. The two duration
readings match 15 and 48. `SUMMARY.md` now says 55 of 87 and keeps the 63. The report's "constant
offset" is gone, from its generator as well.

## 13. The seed

Reproduced: `reports/grpo/results/2026-11-13-resample-metrics.json` has seed 3407. `SUMMARY.md` now
limits "no seed" to the runs that set none, and names the GRPO result as one training run with one
seed.

## After the fixes

The 22,398 logged replies were graded again after the parser was rewritten and again after the
exact and ACE changes. The parser fixes went in together, so they were replayed together, not one
by one. No reward differs, and no published count of replies without an answer moves, so no form
had to join the held-back table in 0028. 5 stored answers differ, all in the unpublished tools
probe of 2026-11-02.

The reviewer has not seen the fixes; a second one has, below.

## Second review, 2026-12-23

A second reviewer, again Codex (GPT-6.3 Astra) in a new independent context, got a copy of the tree
with the fixes above, the raw data and the first review, and was told not to trust this file. Its
verdict was "Ready after fixes". It reproduced all 13 first findings: 11 are fixed, and 6 and 10
only in part. It also solved the ridge fits again with its own code, and all 2,592 forecasts agree
with the committed file. It then listed four blocking findings and seven minor ones. Each was
reproduced in the working tree before anything changed, and each fix landed test-first.

| # | severity | finding | resolution |
|---|---|---|---|
| 1 | blocking | A baseline copied in hPa can earn a reward above 0. | Fixed. |
| 2 | blocking | Stray marks are dropped, and `<think >` is not read as a tag. | Fixed, except a last line of `**`, which published scores rest on. |
| 3 | blocking | The comparison as described gives 28 and 15, not 29 and 14. | Fixed: the comparison is named in full. |
| 4 | blocking | The tools comparison leaves out a scoring difference. | Fixed. |
| 5 | minor | The regrade test loses rows of unknown items without a word. | Fixed. |
| 6 | minor | `72.e0` and `101281. Pa` are no longer read, and no text says so. | Documented and tested. |
| 7 | minor | The 63 duration matches depend on rounding, and the text guesses at the model's method. | Fixed. |
| 8 | minor | Broken CSV quoting passes the heat check. | Fixed. |
| 9 | minor | Equal scores are called a tie item for item. | Fixed. |
| 10 | minor | The spend note infers a gap to a bill nobody read. | Fixed. |
| 11 | minor | The README counts two later reviews, not three. | Fixed. |

- **1, hPa.** Reproduced on the 324 pressure items: 16 copies of persistence and 18 of climatology
  earned a reward just above 0 in hPa and 0 in Pa, and 55 truths earned a little less than 1. The
  float was multiplied by 100 after it was rounded. The factor now goes into the written exponent
  first, and a test compares both units on every pressure item. No logged reply gives its answer in
  hPa, so no result was touched.
- **2, marks and tags.** Reproduced: `<think >`, a `*` or a backtick under the answer, and a tools
  reply of `72` and `*` on two lines all earned 1. A tag may now have space before it closes, and
  only blank lines, code fences and rules of asterisks are skipped. One form stays as published.
  133 replies of Granite 4.0 H-1B are an answer line and then a lone `**`; to refuse them would
  lower its published ERA5 and heat scores and raise its counts of replies without an answer in all
  three environments. Decision 0028 gives the numbers under "Kept". A `---` line, which is also a
  Markdown rule, was never skipped; to skip it would raise a published score, so 0028 lists it as
  held back.
- **3, the leak comparison.** Reproduced: with case and spacing folded alone, gold/cloze/78
  ("emissions," against "emissions") differs, which gives 28 and 15. The code also removes the
  punctuation at the ends of an answer. The README, 0028 and the draft issue now name the whole
  comparison: the keyed option's text for multiple choice, copies in the same task only, case and
  spacing folded, punctuation at the ends removed. Finding 10 above described it without the last
  step. The draft issue, not sent, now claims an overlap in the released splits and no more.
- **4, the tools comparison.** Reproduced: read by the tools parser the react submissions earn 224
  of 300, and read by the prompt parser 44, with none on hours. All 25 right hours answers were the
  number alone. The three-run report now says so and counts them per question, and `SUMMARY.md` and
  the Phase 6 write-up say that only the rule for the number once it is read is the same. The
  scores stay. How the model would have answered under the other rule is not known.
- **5, unknown items.** Reproduced: a rewarded row given an unknown id went unseen in all three
  environments. The test now draws the 720 ERA5 ids again from the seed and lets only the 72
  dropped ones be absent. It also checks that a row with an error holds no answer.
- **6, a trailing decimal point.** Reproduced. No logged reply has the form, so the stricter rule
  stays, and 0028 states it.
- **7, the durations.** Reproduced: 63 with rounding and 65 without. The pair reports now say that
  the durations are rounded, and "follow a careless reading" became "equal the answer of a careless
  reading". "The model fills in this rule itself" and "it still applies NOAA's ACE convention" are
  gone, since the scores do not show how an answer was reached. `SUMMARY.md` adds that ignoring
  status gives all 100 category keys and that 24 of the 87 misses equal neither duration. Decision
  0011 has a dated correction.
- **8, CSV quoting.** Reproduced: `"2400"oops` in the observation time was read. The reader is now
  strict, so that is a failure of that source. The pinned rows and the items did not change.
- **9 to 11.** Reproduced: 188 items right for both models, 22 for neither and 6 for each alone; 16
  ledger rows that sum to $12.2793 with no bill to set them against; three dated reviews. The texts
  now say 194 of 222 each, that the actual bill is UNKNOWN, and "three later change sets".

After the last change to the parser, the 22,398 logged replies were graded once more: no reward and
no published count of replies without an answer moved. The 5 answers that differ are those of the
unpublished probe named above. These two reviewers have not seen the fixes; a third one has, below.

## Third review, 2026-12-23

A third reviewer, Codex (GPT-6.3 Astra) in another new independent context, got a copy of the tree
with the second round of fixes, the raw data and both earlier reviews. Its verdict was "Ready after
fixes", with no changed reward. Of the second review's 11 findings, 9 are fixed and 7 and 8 only in
part. It regraded 22,398 stored answers and blanks, rebuilt the three storm and heat comparison
reports byte for byte, and solved the 2,592 ridge forecasts again with its own code. It then listed
three blocking findings and four minor ones. Each but the third was reproduced against the committed
results or the code before anything changed, and each code fix landed test-first.

| # | severity | finding | resolution |
|---|---|---|---|
| 1 | blocking | Peak category changed in both comparisons, and the prose says it did not. | Fixed. |
| 2 | blocking | Misses that match another reading do not show why the model missed. | Fixed in the generator, both pair reports and the prose. |
| 3 | blocking | Decision 0029 cites a report that is not in the copy. | Not part of this change set: 0029 and its report are committed together, later. |
| 4 | minor | With the decimal trap off, a twenty-digit exponent raises an error. | Fixed. |
| 5 | minor | The heat check is narrower than 0028 says. | Fixed: the text now says what is detected. |
| 6 | minor | A pair at 0.000 and 0.000 is called near the ceiling. | Fixed. |
| 7 | minor | The cloze comparison tests one change of format, and "in bold" has no source. | Fixed. |

- **1, peak category.** Reproduced from the three result files: 100, 99 and 100 right of 100 with
  the rules shown, with them hidden, and in the react run. One item differs,
  `peak_category/2015229N10331`, with the answers 3, 4 and 3. ACE is 99 of 100 in each run, not on
  the same items. `SUMMARY.md` and the Phase 4 and Phase 6 write-ups now give these counts, say that
  hours changed the most, and say that the comparison cannot isolate the tool's contribution.
  Decisions 0011 and 0023 have dated corrections. No table or score changed.
- **2, why the model missed.** Reproduced: 24 of the 87 hidden hours misses equal neither rounded
  duration. Of the 11 missed-days misses, 6 equal the count with missing index days left out, and 4
  of those 6 equal another careless reading too. The report generator keeps the counts, calls an
  open convention one possible explanation and names slips in the counting as another. "Not a
  missing skill" and "not a counting skill" are gone from the write-ups.
- **4, the exponent.** Reproduced in all three contracts and the tools parser, for a positive and a
  negative exponent: `ANSWER: 1e9999999999999999999` raised a `TypeError` when the caller's decimal
  context does not trap `InvalidOperation`. By default it was no answer, and it now is in both.
- **5, the heat check.** Reproduced: `24"00` and `2400"` in the observation time pass, and the
  pinned rows are the same. A quote inside a value or a flag changes the sha256. 0028 now says that
  only a quoting error that Python's strict reader detects is a failure of that source, and that the
  job fails when neither source supplies the pinned rows.
- **6, the ceiling.** Reproduced on the two missed-days items that both heat runs miss. A drop of
  less than five points is now reported as the difference alone. In the published reports that
  sentence stood only beside scores of 0.99 and 1.00.
- **7, cloze.** Reproduced: 34 of Sonnet's 128 replies have more than one line, and 18 misses have a
  right last line, which gives 83 of 128 against Gemini's 95. The Phase 2 write-up now gives that
  gap of 12 items and says that it tests one change of format.

After the parser change, the 22,398 logged replies were graded once more: no reward differs, and the
5 answers that differ are those of the same unpublished probe. The third reviewer has not seen these
fixes.
