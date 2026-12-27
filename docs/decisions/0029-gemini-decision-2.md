# 0029: Gemini Decision 2 on the questions with a fixed list of answers

Date: 2026-12-28. Status: accepted, 2026-12-28: I asked for Google's decision model to be added. The
method below was fixed before the first call.

Context: a decision model writes no text. It gets a question and a list of options, and returns one
of them with a probability for each. Google released Gemini Decision 2 in December 2026 as a preview
(docs.cloud.google.com/gemini/platform/models/gemini/decision, read 2026-12-28). All models tested
here so far write their answers.

Decision:

- It gets only the questions whose answers can be listed: ClimaQA's 222 multiple choice items and
  the storms' 100 peak categories, 0 to 5. A forecast, an ACE or a count of hours or days has no
  short list, so the other questions are left out.
- It sees what the environment's prompt shows, the storm rule included, without the line that says
  how to write the answer. The key never enters a request, and neither does a storm's name.
- Each environment's own contract pays the reward, on the line `ANSWER: <the option>`.
- One call per item. The report gives the mean reward beside the other models' on the same items, a
  sign test against Claude Sonnet 5.5, and how well its probabilities match how often it is right.
- The storm comparison favours it: the other models had to write the number, and it picks from six.
- Plain `urllib`, so no new dependency. The key comes from `GEMINI_API_KEY` in the environment only.
  Raw replies stay under `logs/`, which is not in git.
- Spend: $0.10 per million input tokens and no output (ai.google.dev/gemini-api/docs/pricing, read
  2026-12-28). The plan is at most 327,511 tokens, about $0.03, and a run stops at an estimate of
  $0.10.

This amends 0010 for this one model: the rule of 2026-11-01 allowed no Gemini calls.
