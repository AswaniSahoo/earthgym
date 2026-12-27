import pytest

from earthgym import ablation


def run(model="anthropic/claude-sonnet-5-5", ids=("a", "b")):
    q = {"question": "q", "n": len(ids), "accuracy": 1.0, "traps": {}}
    return {"model": model, "n": len(ids), "reward": 1.0, "questions": [q], "ids": list(ids)}


def render(shown, hidden):
    return ablation.render_pair(shown, hidden, "env", "rules hidden", "flag", "hidden")


def test_a_pair_renders_when_both_runs_cover_the_same_items_on_one_model():
    assert render(run(ids=("a", "b")), run(ids=("b", "a"))).startswith("# env: rules shown")


def scored(accuracy, explained=0):
    q = {"question": "q", "n": 100, "accuracy": accuracy, "traps": {}, "explained": explained}
    return run() | {"n": 100, "reward": accuracy, "questions": [q]}


@pytest.mark.parametrize(("shown", "hidden"), [(0.0, 0.0), (0.03, 0.01), (1.0, 0.99)])
def test_a_small_difference_is_reported_as_the_difference_alone(shown, hidden):
    text = render(scored(shown), scored(hidden))
    line = f"- q: {shown:.3f} with the rules shown, {hidden:.3f} hidden: a difference of "
    assert f"{line}{shown - hidden:.3f}.\n" in text
    assert "ceiling" not in text and "costs little" not in text


def test_matching_misses_are_counted_and_convention_is_one_possible_explanation():
    text = render(scored(1.0), scored(0.13, explained=63))
    assert "63 of the 87 misses equal the answer of a careless reading of the rule" in text
    assert "one possible explanation" in text and "slips in the counting are another" in text
    assert "convention gap" not in text and "rather than learn as a skill" not in text


@pytest.mark.parametrize(
    ("hidden", "message"),
    [
        (run(ids=("a", "c")), "not over the same items"),
        (run(ids=("a", "b", "b")), "repeats an item id"),
        (run(model="anthropic/claude-opus-5-5"), "different models"),
    ],
)
def test_a_pair_is_refused_unless_the_runs_match(hidden, message):
    with pytest.raises(ValueError, match=message):
        render(run(), hidden)
