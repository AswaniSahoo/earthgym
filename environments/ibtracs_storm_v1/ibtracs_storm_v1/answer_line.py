"""How a numeric reply is read (decisions 0016 and 0028): the number on its last line.

The environment packages ship one by one, so each carries its own copy of this file, and
tests/test_answer_lines.py checks that the copies are byte-identical. Edit them together.

Every pattern here has one way to match a text, so a long line that fails still fails in a time
that grows with its length alone.
"""

import math
import re
from collections.abc import Iterator
from decimal import Decimal, InvalidOperation

EMPHASIS = (("*", "*"), ("`", "`"))  # Markdown bold, italics and code
LINE_MARKS = (*EMPHASIS, ("\\boxed{", "}"))
VALUE_MARKS = (*LINE_MARKS, ("$", "$"))
DEEPEST = 12  # marks around one answer; no real reply comes near
TAG = re.compile(r"<(/?)(think(?:ing)?)\s*>", re.IGNORECASE)
NO_TEXT = re.compile(r"`{3,}|\*(?:\s*\*){2,}")  # a code fence, or a rule of asterisks
STRAY = "**"  # after the answer line it is skipped, as in the published runs (decision 0028)
STOP = re.compile(r"\.(?=[\s*`$}]*$)")  # a full stop at the end, inside closing marks or not
LEAD = re.compile(r"\s*(?:#+|[-*]\s)")  # a heading's or a bullet's mark
LABEL = re.compile(  # the marks around the label come as a pair, with the colon inside or outside
    r"(?P<mark>\*+|`+|)ANSWER(?:(?P=mark)\s*:|\s*:(?P=mark))(?P<value>.*)", re.IGNORECASE
)
# a decimal point has a digit after it, so 72.e0 is no number
NUMBER = re.compile(r"[-+]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][-+]?\d+)?")


def _said(reply: str) -> str:
    """The reply without its reasoning: what follows the last think block, up to one that never
    closes. The chat template may have opened the first block, so one closing tag may lack its
    opener. Tags paired in any other way leave nothing."""
    start, lone, opened = 0, 0, []
    for tag in TAG.finditer(reply):
        if not tag[1]:
            opened.append(tag)
            continue
        if not opened:
            lone += 1
        elif opened.pop()[2].lower() != tag[2].lower():
            return ""
        if not opened:
            start = tag.end()
    return "" if lone > 1 else reply[start : opened[0].start() if opened else len(reply)]


def _lines(reply: str) -> list[str]:
    """The lines that hold text, without the space around them and with the Unicode minus read as
    '-'. Blank lines, code fences and rules hold none; a lone or mixed mark is text."""
    lines = [line.strip() for line in _said(reply).replace("\u2212", "-").splitlines()]
    return [line for line in lines if line and not NO_TEXT.fullmatch(line)]


def _peel(text: str, marks: tuple) -> Iterator[str]:
    """The text without the space around it, then again after each pair of marks taken off."""
    for _ in range(DEEPEST):
        text = text.strip()
        yield text
        for left, right in marks:
            if text.startswith(left) and text.endswith(right) and len(text) > len(left):
                text = text[len(left) : -len(right)]
                break
        else:
            return


def _is(text: str, unit: str) -> bool:
    """A symbol such as Pa is matched by case, since pA is another unit; a word is not."""
    return (text if unit != unit.lower() else text.lower()) == unit


def _measured(text: str, units: dict[str, int]) -> tuple[str, int]:
    """The text before its unit and the unit's power of ten; the whole text and 0 without one."""
    if len(parts := text.rsplit(None, 1)) == 2:
        word = list(_peel(parts[1], EMPHASIS))[-1]
        for unit, power in units.items():
            if _is(word, unit):
                return parts[0], power
    for unit in sorted(units, key=len, reverse=True):  # hPa before Pa
        if _is(text[-len(unit) :], unit):
            return text[: -len(unit)], units[unit]
    return text, 0


def _number(text: str, units: dict[str, int], exact: bool) -> float | None:
    """The finite number the text is, inside marks or not, alone or followed by one of the units,
    times that unit's power of ten; None when the text holds anything else."""
    for outer in _peel(text, VALUE_MARKS):
        head, power = _measured(outer, units)
        found = NUMBER.fullmatch(list(_peel(head, VALUE_MARKS))[-1])
        if found:
            return _value(found.group(), exact, power)
    return None


def _value(digits: str, exact: bool, power: int) -> float | None:
    """The digits times that power of ten, as a float. The power goes into the written exponent,
    so 1024.168 hPa and 102416.8 Pa are one number, which two roundings would not make sure of.
    None when it is not finite, when a float turns a number that is not 0 into 0, or, for an
    exact answer, when a float cannot hold the number as written."""
    try:
        number = Decimal(digits)
    except InvalidOperation:  # an exponent of twenty digits
        return None
    if not number.is_finite():  # the same, where the caller's decimal context does not raise
        return None
    sign, figures, exponent = number.as_tuple()
    written = Decimal((sign, figures, exponent + power))
    value = float(written)
    kept = written == Decimal(repr(value)) if exact else bool(written) == bool(value)
    return value if kept and math.isfinite(value) else None


def answer(reply: str, units: dict[str, int] | None = None, exact: bool = False) -> float | None:
    """The number on the reply's last line when that line is only 'ANSWER: <number>', with one
    of the units ({name: power of ten}) after it or none. None otherwise. Exact is for a count or
    a figure with one right value: no rounding may make another number right."""
    lines = _lines(reply)
    if lines and lines[-1] == STRAY:
        lines.pop()
    if not lines:
        return None
    last = STOP.sub("", lines[-1], count=1)
    lead = LEAD.match(last)
    for line in _peel(last[lead.end() if lead else 0 :], LINE_MARKS):
        found = LABEL.fullmatch(line)
        if found:
            return _number(found["value"], units or {}, exact)
    return None


def bare_number(reply: str, exact: bool = False) -> float | None:
    """The number a one-line reply is, with no label. None for any other reply."""
    lines = _lines(reply)
    return _number(STOP.sub("", lines[0], count=1), {}, exact) if len(lines) == 1 else None
