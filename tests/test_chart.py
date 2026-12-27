"""The chart in README.md shows the committed results, and so does the table under it."""

import re
from pathlib import Path

import pytest

from earthgym import chart

ROOT = Path(__file__).resolve().parents[1]


def test_the_chart_reads_the_reports():
    rows = chart.results(ROOT)
    assert [row["name"] for row in rows] == ["Forecast", "Cyclones", "Heat policy"]
    forecast, cyclones, heat = ([f"{v:.3f}" for v in row["values"]] for row in rows)
    assert forecast == ["0.118", "0.128", "0.029", "0.042"]
    assert cyclones == ["0.173", "0.997", "0.370", "0.032"]  # 0.173 is (0.05 + 0.35 + 0.12) / 3
    assert heat == ["0.137", "0.987", "0.217", "0.028"]  # 0.137 is (0.05 + 0.27 + 0.09) / 3


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_the_committed_chart_is_current(mode):
    committed = (ROOT / chart.path(mode)).read_text("utf-8")
    assert committed == chart.render(chart.results(ROOT), mode)


def test_a_bar_ends_at_its_value():
    for width in (3.2, 14.7, 180, 509):
        flat, rounded = re.search(r"h([\d.]+)a([\d.]+)", chart.bar(0, 0, width, "#000")).groups()
        assert float(flat) + float(rounded) == pytest.approx(width, abs=0.11)


def test_the_readme_table_shows_the_same_numbers():
    readme = (ROOT / "README.md").read_text("utf-8")
    columns = " | ".join(
        x[0].lower() + x[1:] if x == "Trivial baseline" else x for x in chart.SERIES
    )
    assert f"| environment | the model must | items | {columns} |" in readme
    for row in chart.results(ROOT):
        line = next(x for x in readme.splitlines() if x.startswith(f"| [{row['name']}]"))
        cells = [x.strip() for x in line.strip("|").split("|")]
        assert cells[2:] == [str(row["items"]), *(f"{v:.3f}" for v in row["values"])]
