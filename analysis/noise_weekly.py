# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo==0.26.1"]
# ///
"""How weekly noise complaints to 311 moved across 2025: a Marimo notebook.

It reads one pinned snapshot from disk, ``data/noise-daily-2025.json``: daily counts of 311 service
requests whose complaint type starts with "Noise", 2025-01-06 to 2025-12-28, as the NYC Open Data
portal (dataset ``erm2-nwe9``) returned them to one SoQL query. ``data/noise-daily-2025.json.pin.json``
records that query's URL, the body's SHA-256 and byte length, and when it was fetched. Nothing here
reads the network.

It sums the days into 51 Monday-to-Sunday weeks, states three claims from those sums, and writes two
files beside itself: ``weekly.svg`` (the chart) and ``dashboard.vl.json`` (a Vega-Lite spec of the same
series). Both are byte-stable: the same snapshot always writes the same bytes.

    uv run marimo edit analysis/noise_weekly.py   # open it
    uv run analysis/noise_weekly.py               # run it as a script: rewrites the two files
"""

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    import json
    from datetime import date, timedelta
    from pathlib import Path

    #: The window: Monday 2025-01-06 to Sunday 2025-12-28, 357 days, 51 weeks.
    FIRST_DAY = date(2025, 1, 6)
    LAST_DAY = date(2025, 12, 28)
    SNAPSHOT = "data/noise-daily-2025.json"
    CHART = "weekly.svg"
    SPEC = "dashboard.vl.json"


@app.function
def load_daily(path: Path) -> dict[date, int]:
    """The snapshot's daily counts, one per day of the window, refusing a gap or a stray day."""
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    daily: dict[date, int] = {}
    for row in rows:
        day = date.fromisoformat(row["day"][:10])
        if row["day"][10:] != "T00:00:00.000" or day in daily:
            raise ValueError(f"unexpected row {row!r}")
        daily[day] = int(row["complaints"])
    expected = {FIRST_DAY + timedelta(days=n) for n in range((LAST_DAY - FIRST_DAY).days + 1)}
    if set(daily) != expected:
        raise ValueError(f"the snapshot does not hold exactly the days {FIRST_DAY} to {LAST_DAY}")
    return daily


@app.function
def weekly_totals(daily: dict[date, int], week_starts_on: int = 0) -> list[tuple[date, int]]:
    """Seven-day sums ``(first day, total)``, for every whole week inside the window.

    ``week_starts_on`` is a ``date.weekday()``: 0 for Monday weeks (the notebook's), 6 for Sunday weeks.
    """
    first = min(daily)
    while first.weekday() != week_starts_on:
        first += timedelta(days=1)
    weeks = []
    while first + timedelta(days=6) <= max(daily):
        weeks.append((first, sum(daily[first + timedelta(days=n)] for n in range(7))))
        first += timedelta(days=7)
    return weeks


@app.function
def findings(weeks: list[tuple[date, int]]) -> dict[str, object]:
    """The numbers the claims state: the peak week, the low week and the total."""
    peak = max(weeks, key=lambda week: week[1])
    low = min(weeks, key=lambda week: week[1])
    return {
        "weeks": len(weeks),
        "peak_week": peak[0],
        "peak": peak[1],
        "low_week": low[0],
        "low": low[1],
        "total": sum(total for _, total in weeks),
    }


@app.function
def render_svg(weeks: list[tuple[date, int]]) -> str:
    """The weekly series as an SVG bar chart: integer arithmetic and fixed formatting only, so the
    bytes do not depend on the platform, a font or a plotting library."""
    width, height, left, right, top, bottom = 760, 360, 64, 16, 40, 48
    plot_w, plot_h = width - left - right, height - top - bottom
    step = 1000
    ceiling = -(-max(total for _, total in weeks) // step) * step
    bar = plot_w / len(weeks)

    def y(value: int) -> str:
        return f"{top + plot_h - plot_h * value / ceiling:.1f}"

    lines = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" font-family="sans-serif" font-size="11">'
        ),
        f"<title>311 noise complaints per week, Monday weeks from {weeks[0][0]} to {weeks[-1][0]}</title>",
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="{left}" y="24" font-size="14">311 noise complaints per week, NYC, 2025 (Monday weeks)</text>',
    ]
    for tick in range(0, ceiling + 1, ceiling // 5):
        lines.append(
            f'<line x1="{left}" y1="{y(tick)}" x2="{width - right}" y2="{y(tick)}" stroke="#dddddd"/>'
            f'<text x="{left - 6}" y="{y(tick)}" text-anchor="end" dominant-baseline="middle">{tick:,}</text>'
        )
    for i, (first, total) in enumerate(weeks):
        x = left + i * bar
        lines.append(
            f'<rect x="{x + 1:.1f}" y="{y(total)}" width="{bar - 2:.1f}" height="{plot_h * total / ceiling:.1f}" '
            f'fill="#3b6ea5"><title>week of {first}: {total:,}</title></rect>'
        )
        if first.day <= 7:
            lines.append(f'<text x="{x + 1:.1f}" y="{top + plot_h + 16}">{first.strftime("%b")}</text>')
    lines.append(f'<line x1="{left}" y1="{top + plot_h}" x2="{width - right}" y2="{top + plot_h}" stroke="#333333"/>')
    lines.append(
        f'<text x="{left}" y="{height - 10}" fill="#555555">Source: NYC Open Data, 311 Service Requests '
        f"(erm2-nwe9), complaint types starting &quot;Noise&quot;; daily counts summed by week.</text>"
    )
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


@app.function
def vega_lite(weeks: list[tuple[date, int]]) -> str:
    """A Vega-Lite spec of the weekly series, with the data inline, as stable JSON text."""
    spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "description": "311 noise complaints per week, NYC, 2025: Monday weeks summed from daily counts.",
        "title": "311 noise complaints per week, NYC, 2025 (Monday weeks)",
        "width": 680,
        "height": 280,
        "data": {"values": [{"week": first.isoformat(), "complaints": total} for first, total in weeks]},
        "mark": {"type": "bar", "tooltip": True},
        "encoding": {
            "x": {"field": "week", "type": "temporal", "timeUnit": "yearmonthdate", "title": "Week starting (Monday)"},
            "y": {"field": "complaints", "type": "quantitative", "title": "Complaints"},
        },
    }
    return json.dumps(spec, indent=2, ensure_ascii=False) + "\n"


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    here = Path(mo.notebook_dir() or Path(__file__).resolve().parent)
    daily = load_daily(here / SNAPSHOT)
    weeks = weekly_totals(daily)
    found = findings(weeks)
    return found, here, weeks


@app.cell
def _(here, weeks):
    (here / CHART).write_text(render_svg(weeks), encoding="utf-8")
    (here / SPEC).write_text(vega_lite(weeks), encoding="utf-8")


@app.cell
def _(found, mo, weeks):
    mo.md(
        f"""
        # How weekly noise complaints to 311 moved across 2025

        The snapshot holds {sum(total for _, total in weeks):,} noise complaints over
        {found["weeks"]} Monday-to-Sunday weeks, {FIRST_DAY} to {LAST_DAY}.

        1. **The peak week** began on Monday {found["peak_week"]}, with {found["peak"]:,} complaints.
        2. **The low week** began on Monday {found["low_week"]}, with {found["low"]:,} complaints.
        3. **The total** across the {found["weeks"]} weeks is {found["total"]:,} complaints.

        ![weekly chart]({CHART})
        """
    )


if __name__ == "__main__":
    app.run()
