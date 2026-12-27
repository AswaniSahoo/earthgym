# heat-basis-v1: rules shown against terms only

Model `anthropic/claude-sonnet-5-5` on the same 300 items, once with each question's rule in the prompt and once with the policy terms alone (`-T rules=false`).

| question | n | accuracy, rules shown | accuracy, terms only |
|---|---|---|---|
| trigger_days | 100 | 1.000 | 0.990 |
| events | 100 | 1.000 | 1.000 |
| missed_days | 100 | 0.960 | 0.890 |
| all | 300 | 0.987 | 0.960 |

Wrong answers in the terms only run that equal a careless reading of the rule:

| question | careless reading | misses that match |
|---|---|---|
| trigger_days | above, not at, the threshold | 0 |
| trigger_days | the site's column | 0 |
| events | trigger days, not events | 0 |
| events | every run, whatever its length | 0 |
| events | missing days skipped | 0 |
| events | blocks of k days | 0 |
| events | runs longer than k | 0 |
| events | runs of exactly k | 0 |
| missed_days | both ways | 0 |
| missed_days | every hot site day | 0 |
| missed_days | missing index days left out | 6 |
| missed_days | site strictly above the threshold | 3 |
| missed_days | the other way round | 1 |

## What this means for RL

With the rules shown the model is right on 296 of 300 items. That run is the control: nearly every rollout earns the same reward, so an RL policy this strong gets almost no signal to learn from. Per question, against terms only:

- trigger_days: 1.000 with the rules shown, 0.990 with terms only: a difference of 0.010.
- events: 1.000 with the rules shown, 1.000 with terms only: a difference of 0.000.
- missed_days: 0.960 with the rules shown, 0.890 with terms only. 6 of the 11 misses equal the answer of a careless reading of the rule. A convention that the prompt leaves open is one possible explanation; slips in the counting are another, and the scores do not tell them apart. If it is the convention, an untested guess is that a policy would take it from the reward in a few steps.

Replies that name a season from 2015 to 2024: 0 of 300 with the rules shown, 0 with terms only.

Where 'missing days skipped' gives another answer than the key (events): Phoenix Deer Valley Municipal Airport 2019 (1).

Where 'missing index days left out' gives another answer than the key (missed_days): Phoenix Deer Valley Municipal Airport 2019 (8).
