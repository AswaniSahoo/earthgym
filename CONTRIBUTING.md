# Contributing

The most useful contribution is a wrong answer. If a question's key is wrong, a grader rejects a
right reply, or a number does not reproduce, please
[open an issue](https://github.com/AswaniSahoo/earthgym/issues/new/choose) with the item id or the
command you ran.

## Set up

With [uv](https://docs.astral.sh/uv/) and Python 3.12:

    uv sync --locked --all-groups
    uv run pytest -q            # the tests that need the pinned data skip until it is on disk
    uv run ruff check .
    uv run ruff format --check .

[`docs/reproduce.md`](docs/reproduce.md) fetches the pinned data.

## Rules for a change

- Write the failing test first, then the least code that makes it pass.
- One change per pull request. For anything larger than a fix, open an issue first.
- A number in the README comes from a committed report. Tie it to its line in
  `tests/test_readme_numbers.py`.
- After a change to the results, run `uv run python -m earthgym.chart` and list a new report in
  [`reports/README.md`](reports/README.md).
- Do not change a bundled item, a key or a reward rule without an issue: published scores depend on
  them.
- Pin what can move: data by sha256, GitHub Actions by commit, packages in `uv.lock`.
- A new dependency needs a short record in [`docs/decisions/`](docs/decisions/).

By contributing you agree that your code is under the [MIT licence](LICENSE).
