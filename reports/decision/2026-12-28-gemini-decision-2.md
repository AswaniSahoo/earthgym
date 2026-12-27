# Gemini Decision 2 on the questions with a fixed list of answers

Google's decision model `gemini-decision-2`, a preview, picks one of the options it is given and
returns a probability for each. It writes no text, so it was asked only the questions
whose answers can be listed (decision 0029). One call per item.

## ClimaQA multiple choice, 222 items

| model | mean reward |
|---|---|
| Gemini Decision 2 | 0.919 (204 of 222, SE 0.018) |
| Gemini 3.8 Flash | 0.874 |
| Claude Sonnet 5.5 | 0.874 |
| Qwen3.5-2B, mean of 8 | 0.710 |
| Granite 4.0 H-1B, mean of 8 | 0.584 |
| the most common right answer, every time | 0.270 |

- Against Sonnet, item by item: right alone on 12, wrong alone on 2 (two-sided sign test p 0.013). On 1 of the 12, Sonnet's reply had no readable answer.
- Its mean probability for its own answer is 0.875, against 0.919 right. Brier score 0.128, where 0 is perfect.
- It gave 143 answers at a probability of 0.9 or more, and 139 of those are right.

## Peak category of a storm, rule shown, 100 items

| model | mean reward |
|---|---|
| Gemini Decision 2 | 1.000 (100 of 100) |
| Claude Sonnet 5.5 | 1.000 |
| Qwen3.5-2B, mean of 8 | 0.925 |
| Granite 4.0 H-1B, mean of 8 | 0.066 |
| the most common right answer, every time | 0.350 |

- Sonnet has the same result on every item.
- Its mean probability for its own answer is 0.998, against 1.000 right. Brier score below 0.001, where 0 is perfect.
- It gave 100 answers at a probability of 0.9 or more, and 100 of those are right.

## Settings and cost

- Google's Decisions API, `https://generativelanguage.googleapis.com/v1beta/decisions`, called on 2026-12-27 (UTC).
- 247,642 input tokens and no output tokens, an estimated $0.0248 at $0.10 per million.
- The options of a storm question are the six categories, 0 to 5. The other models had to
  write the number themselves, so the storm comparison favours the decision model.
- One run, on a preview model that Google may change under the same name.
- ClimaQA is public, so any of these models may have seen its questions, and some of its
  keys look wrong (decision 0028). Its scores here are not a headline.
