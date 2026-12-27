"""The results chart of README.md, drawn as SVG from the committed reports and the bundled items.

uv run python -m earthgym.chart  # writes docs/img/results-light.svg and results-dark.svg
"""

import json
from pathlib import Path

from earthgym.era5 import baselines, items

SERIES = ["Trivial baseline", "Claude Sonnet 5.5", "Qwen3.5-2B", "Granite 4.0 H-1B"]
SONNET = "2026-11-01-claude-sonnet-5-5.json"
SMALL = "2026-11-02-small-models.md"
COLORS = {  # a palette checked for colour-blind readers on GitHub's own backgrounds
    "light": {
        "bars": ["#8c959f", "#257de0", "#f47230", "#00b894"],
        "text": "#1f2328",
        "quiet": "#59636e",
        "line": "#d1d9e0",
    },
    "dark": {
        "bars": ["#7d8590", "#338ced", "#e76624", "#00a888"],
        "text": "#f0f6fc",
        "quiet": "#9198a1",
        "line": "#3d444d",
    },
}
WIDTH, LEFT, RIGHT, TOP = 760, 190, 60, 74
BAR, GAP, SPACE = 14, 2, 26  # bar height, gap between bars, space between environments


def path(mode: str) -> Path:
    return Path(f"docs/img/results-{mode}.svg")


def _cell(report: Path, row: str, column: int) -> float:
    """One number of the first table row of a report that starts with `row`."""
    line = next(x for x in report.read_text("utf-8").splitlines() if x.startswith(row))
    return float(line.split("|")[column])


def results(root: Path = Path(".")) -> list[dict]:
    """Mean reward per environment, in the order of SERIES, rules shown."""
    out = []
    for env, name, note in (
        ("era5", "Forecast", "skill score"),
        ("ibtracs", "Cyclones", "share of exact answers"),
        ("heat", "Heat policy", "share of exact answers"),
    ):
        folder = root / "reports" / env
        sonnet = json.loads((folder / SONNET).read_text("utf-8"))
        if env == "era5":
            records = map(json.loads, (root / items.OUT).read_text("utf-8").splitlines())
            midpoint = baselines.BASELINES["midpoint"]
            paid = [baselines.reward(item, midpoint(item)) for item in records]
            baseline = sum(paid) / len(paid)
        else:  # the best constant answer to each question, every question having 100 items
            best = [q["best_constant"][1] for q in sonnet["questions"]]
            baseline = sum(best) / len(best)
        small = [
            _cell(folder / SMALL, f"| openai-api/llamacpp/{model}", 4)
            for model in ("qwen3.5-2b", "granite-4.0-h-1b")
        ]
        values = [baseline, sonnet["reward"], *small]
        out.append({"name": name, "note": note, "items": sonnet["n"], "values": values})
    return out


def bar(x: float, y: float, width: float, color: str) -> str:
    """A bar that is square at the baseline and rounded at its end."""
    r = min(4, width)
    return (
        f'<path fill="{color}" d="M{x} {y}h{width - r:.1f}a{r:.1f} {min(r, BAR / 2):.1f} 0 0 1 '
        f"{r:.1f} {min(r, BAR / 2):.1f}v{BAR - 2 * min(r, BAR / 2):.1f}a{r:.1f} "
        f'{min(r, BAR / 2):.1f} 0 0 1 -{r:.1f} {min(r, BAR / 2):.1f}h-{width - r:.1f}z"/>'
    )


def render(rows: list[dict], mode: str) -> str:
    c = COLORS[mode]
    group = len(SERIES) * (BAR + GAP) - GAP
    bottom = TOP + len(rows) * (group + SPACE) - SPACE
    plot = WIDTH - LEFT - RIGHT
    alt = "; ".join(
        f"{r['name']}: "
        + ", ".join(f"{s} {v:.3f}" for s, v in zip(SERIES, r["values"], strict=True))
        for r in rows
    )
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {bottom + 34}" role="img" '
        'font-family="system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif">',
        f"<title>Mean reward from 0 to 1. {alt}</title>",
        f'<text x="0" y="18" font-size="16" font-weight="600" fill="{c["text"]}">'
        "Mean reward per environment, from 0 to 1</text>",
    ]
    x = 0
    for name, color in zip(SERIES, c["bars"], strict=True):
        svg.append(f'<rect x="{x}" y="35" width="12" height="12" rx="3" fill="{color}"/>')
        svg.append(f'<text x="{x + 18}" y="46" font-size="13" fill="{c["quiet"]}">{name}</text>')
        x += 42 + round(6.6 * len(name))
    for tick in (0, 0.5, 1):
        at = LEFT + tick * plot
        svg.append(f'<path stroke="{c["line"]}" d="M{at} {TOP - 8}V{bottom + 8}"/>')
        svg.append(
            f'<text x="{at}" y="{bottom + 26}" font-size="12" text-anchor="middle" '
            f'fill="{c["quiet"]}">{tick:g}</text>'
        )
    for i, row in enumerate(rows):
        y = TOP + i * (group + SPACE)
        middle = y + group / 2
        svg.append(
            f'<text x="0" y="{middle - 3}" font-size="14" font-weight="600" fill="{c["text"]}">'
            f"{row['name']}</text>"
        )
        svg.append(
            f'<text x="0" y="{middle + 15}" font-size="12" fill="{c["quiet"]}">{row["note"]}</text>'
        )
        for j, value in enumerate(row["values"]):
            top = y + j * (BAR + GAP)
            svg.append(bar(LEFT, top, value * plot, c["bars"][j]))
            svg.append(
                f'<text x="{LEFT + value * plot + 6:.1f}" y="{top + 11.5}" font-size="12" '
                f'fill="{c["text"]}">{value:.3f}</text>'
            )
    return "\n".join([*svg, "</svg>", ""])


def main() -> None:
    for mode in COLORS:
        path(mode).parent.mkdir(parents=True, exist_ok=True)
        path(mode).write_text(render(results(), mode), "utf-8")


if __name__ == "__main__":
    main()
