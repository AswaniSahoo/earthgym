# 0028: trust clean-up: stricter number reading, a heat pin that lasts, and plainer claims

Date: 2026-12-23. Status: accepted, 2026-12-23, and built, except one point that waits for my
choice (Held back, below). Amends 0016, 0018 and 0027. Three independent reviews on 2026-12-23
(`docs/reviews/2026-12-23-trust-clean-up.md`) changed the parser, the ridge fit, the heat fallback
and the wording of several claims; this record describes the result.

Context: an audit on 2026-12-22 computed the keys again and found none wrong in the ERA5, storm and
heat environments. It found these faults around them:

- The numeric graders deleted every asterisk, so `ANSWER: 7*2` read as 72. They also read an answer
  inside a `<think>` block that never closes.
- The weekly heat job had checked nothing since 2026-11-02. The pin was the sha256 of a whole
  station file, which changes as days are added, and the job turned the failed fetch into a
  warning.
- The README said that IFS HRES's reward shows headroom in the ERA5 environment. HRES starts from a
  global analysis; the prompt shows one grid cell.
- The leak count said 6 more questions leak across tasks. gold/mcq/2 is in both counts, so it is 5
  more, and 48 distinct questions.
- The first table gave ClimaQA scores with no word about the items I had already called flawed.

## Reading the answer

Decision: one parser, `answer_line.py`, for the numeric answers of ERA5, IBTrACS and heat.

- The answer line rule of 0016 stays: the reply's last line with text, and nothing else on it.
  Blank lines, code fences (three backticks or more) and a rule of three asterisks or more hold no
  text. A lone or mixed mark is text, so `72` and a `*` below it are two lines. One stray mark is
  still skipped, a last line of `**` after the answer line (Kept, below).
- Marks come off only as a pair around the line or the number: `*`, backticks and `\boxed{}` around
  either, `$...$` around the number alone. A leading `##`, `- ` or `* ` goes too, and one full stop
  at the end. Any other mark makes it no answer: `7*2`, `72*`, `72..`, a range, a list, two
  answers.
- A decimal point has a digit after it. `72.` at the end of the line is 72 and a full stop, but
  `72.e0` and `101281. Pa` are no answer, though the old graders read both. No logged reply has
  either form.
- Any horizontal space may stand around the parts, a no-break space included, and none inside the
  number.
- A unit is read only if it fits the question: days or events for heat, K for temperature, Pa or
  hPa for pressure. 1 hPa is 100 Pa, and that factor goes into the written exponent before the
  number becomes a float, so `1024.168 hPa` and `102416.8 Pa` are the same forecast. The first
  version multiplied the float by 100, and 34 baselines copied in hPa then earned a reward just
  above 0, which counts as a pass. Symbols are matched by case, since pA is another unit. Any other
  unit is no answer.
- Reasoning is not the reply: text before a closing think tag, or after one that never closes, is
  left out. The tags must pair by name and depth, and may have space before the `>`. One closing
  tag may lack its opener, because a chat template can open the block itself.
- A number must be finite, and a number that is not 0 must not become 0 as a float. For the counts
  and ACE, whose answers are exact, the number must be the one written: `72.00000000000000001` is
  no answer, not 72. ACE pays the permitted tenths and nothing near them.
- Every pattern matches a text in one way, so a long line that fails does so in time that grows
  with its length alone. The first version took 3.8 s on 16,000 digits.
- The packages ship one by one, so each carries its own copy of the file. A test fails if the
  copies differ. The alternative, a shared package, would be one more thing to publish and pin.
- ClimaQA's parser is unchanged. Its answers are letters and words, not numbers.

Held back: four more forms should count as answers, but each one would raise a published score of
Granite 4.0 H-1B or lower its count of replies without an answer. They were held back after their
effect was known. The published scores stand until I choose, so these forms still earn 0, and
`tests/test_answer_lines.py` says so.

| form | run | answers read | rewards that change | mean reward |
|---|---|---|---|---|
| `<72>` | ERA5 | 303 | 67 | 0.0424 to 0.0476 |
| `<72>` | storm | 13 | 0 | 0.0321, unchanged |
| `72,000` | ERA5 | 35 | 9 | 0.0424 to 0.0429 |
| `72 hours` | storm | 201 | 1 | 0.0321 to 0.0325 |
| a `---` line after the answer | storm | 12 | 1 | 0.0321 to 0.0325 |
| a `---` line after the answer | heat | 1 | 0 | 0.0275, unchanged |
| all four | ERA5 | 338 | 76 | 0.0424 to 0.0481 |
| all four | storm | 226 | 2 | 0.0321 to 0.0329 |

No score of Claude Sonnet 5.5 or Qwen3.5-2B moves. Taking them means new results files, reports and
README numbers for Granite's ERA5 and storm runs, and a new count in its heat report. A whole line
in dollar signs, `$ANSWER: 9.9$`, is held back too: one Qwen ERA5 reply has it, for a reward of 0,
and the published count of replies with no answer would go from 1,984 to 1,983.

Kept: the second review asked that a lone mark on the last line make the reply no answer. For `**`
that would lower published scores: 133 replies of Granite 4.0 H-1B are an answer line and then a
line of `**`, with nothing that opens it. Without them 20 answers and 3 rewards go in ERA5 (0.04244
to 0.04237), 54 and 5 in heat (0.0275 to 0.0254), and 59 and 0 in the storm run. So this one form
is read as published, only after a labelled answer, and it waits for the same choice as the
held-back forms. In tools mode a bare `72` followed by `**` is no answer.

Check that no score moves: the 22,398 logged replies behind the committed numeric results were
graded again with the parser as it is now. That leaves out 74 samples that ended in an error and 73
replies to items the gold check dropped. No reward and no count of replies without an answer
differs in any reported run. 5 answers differ, all in the unpublished tools probe of 2026-11-02,
whose replies are bare numbers from before 0023 allowed them; they earn 0 either way. The replies
are in local logs that are not in git, so nobody else can repeat this check. What the repository
can show is narrower: every stored answer earns its stored reward, leaving out those 74 and 73 rows
(`tests/test_regrade.py`).

## The heat pin

Decision: pin the rows the items use, not the file.

- `earthgym.heat.data.STATIONS` holds, for each station, a sha256 over its TMAX rows for 2015-01-01
  to 2024-12-31, in date order: station, date, element, value and the three flags. A new day in the
  file changes nothing; a changed value or flag in those years does. The observation time is left
  out, because no item reads it.
- The files come from NOAA's public bucket, https://noaa-ghcn-pds.s3.amazonaws.com/, and from NCEI
  if the bucket does not serve the pinned rows. An answer cut short, a file that is not whole, a
  row without eight columns and a quoting error that Python's strict CSV reader detects are
  failures of that source alone, and a damaged copy on disk is fetched again. The reader does not
  detect a quote inside an unquoted field, such as `24"00`. One in the observation time passes; one
  in a pinned column changes the sha256.
- The `heat` job in `.github/workflows/reproduce.yml` fetches and tests in plain steps. It fails
  when neither source supplies the pinned rows. If one source changes and the other does not, it
  passes.

Checked on 2026-12-23: the four files I pinned on 2026-11-01, the bucket's files and NCEI's files
hold the same 14,040 rows in that window, in all eight columns. Outside it, 7 rows of USC00028499
(2026-10-04 to 2026-10-10) have another source flag and the same values. A fetch into an empty
folder took all four files from the bucket, the items rebuilt from them byte for byte, and the NWS
Phoenix counts came out the same.

The licence. The bucket's page in the Registry of Open Data on AWS
(https://registry.opendata.aws/noaa-ghcn/; source `datasets/noaa-ghcn.yaml` in
`awslabs/open-data-registry`, read 2026-12-23) says: "NOAA data disseminated through NODD is made
available under the Creative Commons 1.0 Universal Public Domain Dedication (CC0-1.0) license,
which is well-known and internationally recognized. There are no restrictions on the use of the
data. The data are open to the public and can be used as desired." It also says: "NOAA requests
attribution for the use or dissemination of unaltered NOAA data." and "If you modify NOAA data, you
may not state or imply that it is original, unaltered NOAA data." 0027 left open whether that
covers files fetched from NCEI. The items can now be built from the bucket's own files, with the
same result. NCEI's own pages still name no licence. The station files stay unpublished; nothing
needs them published.

## What one grid cell is worth

Decision: say what HRES's 0.5555 means, and add a baseline that sees only what the prompt shows.

`earthgym.era5.ridge` forecasts the climatology plus a weighted sum of the cell's own departures
from it at 0, 12, 24, 36, 48 and 72 h before the init. For each item it fits the weights at that
cell, variable and lead, on the 2020 inits at least 15 days away. The penalty, 0.02, is the value
the audit had already used on these items; it was not tuned here. numpy was already in the `era5`
group.

The review found that 93 of the 648 fits read a value that another item is scored on. So there are
two estimates in `reports/era5/2026-12-23-single-cell-ridge.md`. The reported one leaves out every
training row that touches such a value at the same cell and variable. That choice was made before
its number was computed. The first estimate leaves none out. Both use the rest of 2020, later dates
included, so both are retrospective: they say what the inputs carry, not what a forecaster could
have issued.

- The reported estimate earns 0.1393 (SE 0.0104) on the 648 items. The first one earned 0.1391 (SE
  0.0103).
- That is +0.0218 over the midpoint of persistence and climatology, with a standard error of 0.0101
  clustered by variable and init. No clear difference from Claude Sonnet 5.5 was detected: +0.0116
  (0.0102).
- The lead over the midpoint depends on the penalty: at 0.2 instead of 0.02 it is +0.0096 (0.0090).
- The per-item forecasts are in `reports/era5/2026-12-23-single-cell-ridge.csv`, so the paired
  errors can be computed again without the subsets.

So the rule earns about 0.02 more from one cell than the midpoint does. How much more a better
method could get is unknown. Sonnet against the midpoint is +0.0102 (0.0088 clustered, 0.0085 if
the items were independent), a range of about -0.007 to +0.028. The README said the two tie. It now
says that no clear difference was detected, since a small gain stays possible.

## ClimaQA and the leak count

Decision: the leak stays a headline finding, as 43 and 5 more, 48 distinct questions. The text now
says only what was compared. Of the 48, 39 are multiple choice or freeform and all marked as
validated; the other 9 are cloze, whose file has no such mark. "Same answer" compares text: the
keyed option's text for multiple choice and the answer itself for the other two, case and spacing
folded and punctuation at the ends removed, against every Silver copy in the same task. It holds
for 29 of the 43. For 14 at least one copy has another text, often the same answer in other words.
The claim is about the released splits; which rows the paper's own runs used is not known. The
`climaqa-v1` scores move below the first table, with what is wrong with them: my own notes call six
items flawed (wrong keys in gold/mcq/232 and 247), and the cloze grader rejects right answers. The
environment, its items and its results stay as they are, and the expert review of 0005 is still
open.

## Tools mode and the prompt runs

The react run of Phase 6 scores 0.747 against 0.703 with the rows in the prompt. The second review
found a difference that the comparison did not name: tools mode accepts the number alone (0023),
the prompt runs want the answer line. 180 of its 224 right answers, and all 25 on hours, were the
number alone. Decision: the scores stay as reported, and the report, the write-up and `SUMMARY.md`
now name that difference beside react's system prompt and submit tool. Only the rule for the number
once it is read is the same in both modes.

## How it is tested

- `tests/test_answer_lines.py`: the audit's and the review's probes through every numeric contract,
  the units, the same forecast from Pa and hPa on all 324 pressure items, the held-back and kept
  forms, 100,000-character lines that must fail within half a second, and that the three copies are
  the same bytes.
- `tests/test_regrade.py`: every stored answer, written back as the line its scorer read, earns its
  stored reward, the tools runs through the tools parser. The rows left out are the 74 errors,
  which hold no answer, and 73 replies to the 72 items dropped from the ERA5 draw; a row of any
  other unknown item fails the test. It proves nothing about how a reply is read; the local check
  above does that.
- `tests/test_heat_data.py`: a new day passes, a changed value or flag is refused, NCEI is asked
  when the bucket fails or sends a damaged file, and nothing is kept when both fail.
- `tests/test_era5_ridge.py`: the rule on made-up data where the answer is known, that the reported
  fit reads no scored value, the report rendered again byte for byte from the committed forecasts,
  and those forecasts computed again where the pinned subsets are on disk.
- `tests/test_readme_numbers.py`: the README's new numbers against their reports, the leak counts
  from `reports/climaqa/findings.json`, the storm misses and the bare numbers in tools mode from
  the committed results, no ClimaQA score in the first table, and no headroom claim.

## Consequences

- `ANSWER: 7*2` earns 0, as does a number with a unit that does not fit.
- The heat items can be rebuilt by a stranger again. If neither source serves the pinned rows, for
  example after NOAA revises a TMAX value or flag of 2015 to 2024, the weekly job fails, and I
  decide then what to pin.
- `reports/heat/items_v1_manifest.json` carries the new pins. The items did not change.
