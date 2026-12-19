"""The analysis reproduces from its snapshot: the chart and the spec byte for byte, and every number
the claims state.

analysis/noise_weekly.py is a Marimo notebook whose functions import as plain Python. These tests
read only the committed snapshot; nothing here reads the network.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest
from conftest import ROOT

sys.path.insert(0, str(ROOT / "analysis"))
import noise_weekly

ANALYSIS = ROOT / "analysis"
SNAPSHOT = ANALYSIS / "data" / "noise-daily-2025.json"
PIN = ANALYSIS / "data" / "noise-daily-2025.json.pin.json"
CLAIMS = ROOT / "claims"

THOUSANDS = re.compile(r"\b\d{1,3}(?:,\d{3})+\b")
DAY = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


@pytest.fixture(scope="module")
def daily() -> dict[date, int]:
    return noise_weekly.load_daily(SNAPSHOT)


def test_the_snapshot_is_the_bytes_its_pin_describes() -> None:
    entry = json.loads(PIN.read_text(encoding="utf-8"))
    body = SNAPSHOT.read_bytes()
    assert entry["operationType"] == "retrieve" and entry["datasetId"] == "erm2-nwe9"
    assert entry["arguments"]["url"].startswith("https://data.cityofnewyork.us/resource/erm2-nwe9.json?")
    assert entry["arguments"]["httpStatus"] == 200
    assert entry["arguments"]["bytes"] == len(body)
    assert entry["arguments"]["sha256"] == hashlib.sha256(body).hexdigest()


def test_the_snapshot_holds_every_day_of_51_monday_weeks(daily: dict[date, int]) -> None:
    assert len(daily) == 357 and min(daily) == date(2025, 1, 6) and max(daily) == date(2025, 12, 28)
    weeks = noise_weekly.weekly_totals(daily)
    assert len(weeks) == 51 and all(first.weekday() == 0 for first, _ in weeks)
    assert sum(total for _, total in weeks) == sum(daily.values())


def test_the_chart_and_the_spec_equal_a_fresh_render(daily: dict[date, int]) -> None:
    weeks = noise_weekly.weekly_totals(daily)
    assert (ANALYSIS / "weekly.svg").read_text(encoding="utf-8") == noise_weekly.render_svg(weeks)
    assert (ANALYSIS / "dashboard.vl.json").read_text(encoding="utf-8") == noise_weekly.vega_lite(weeks)
    spec = json.loads((ANALYSIS / "dashboard.vl.json").read_text(encoding="utf-8"))
    assert [(v["week"], v["complaints"]) for v in spec["data"]["values"]] == [(f.isoformat(), t) for f, t in weeks]


def test_running_the_notebook_writes_the_same_bytes(tmp_path: Path) -> None:
    """The whole Marimo app, run as a script in a copy of analysis/, rewrites both files unchanged."""
    copy = tmp_path / "analysis"
    shutil.copytree(ANALYSIS, copy, ignore=shutil.ignore_patterns("__pycache__"))
    (copy / "weekly.svg").unlink()
    (copy / "dashboard.vl.json").unlink()
    ran = subprocess.run([sys.executable, str(copy / "noise_weekly.py")], capture_output=True, text=True, check=False)
    assert ran.returncode == 0, ran.stdout + ran.stderr
    for name in ("weekly.svg", "dashboard.vl.json"):
        assert (copy / name).read_bytes() == (ANALYSIS / name).read_bytes(), name


def numbers_in(path: Path) -> tuple[set[int], set[str]]:
    text = path.read_text(encoding="utf-8")
    return {int(n.replace(",", "")) for n in THOUSANDS.findall(text)}, set(DAY.findall(text))


def test_every_number_in_the_claims_is_the_snapshots_sum(daily: dict[date, int]) -> None:
    monday = noise_weekly.findings(noise_weekly.weekly_totals(daily))
    sunday = noise_weekly.findings(noise_weekly.weekly_totals(daily, week_starts_on=6))
    expected = {
        # The claim withdrawn on purpose counts Sunday weeks; the notebook and the others, Monday weeks.
        "peak-week.md": ({sunday["peak"]}, {sunday["peak_week"].isoformat()}),
        "peak-week-restated.md": ({monday["peak"]}, {monday["peak_week"].isoformat()}),
        "low-week.md": ({monday["low"]}, {monday["low_week"].isoformat()}),
        "total.md": ({monday["total"]}, {"2025-01-06", "2025-12-28"}),
    }
    assert sorted(p.name for p in CLAIMS.glob("*.md")) == sorted(expected)
    for name, (counts, days) in expected.items():
        assert numbers_in(CLAIMS / name) == (counts, days), name
    assert sunday["peak_week"].weekday() == 6 and sunday["peak"] != monday["peak"]
    assert f"the {monday['weeks']} Monday-to-Sunday weeks" in (CLAIMS / "total.md").read_text(encoding="utf-8")


def test_a_changed_number_is_caught(tmp_path: Path, daily: dict[date, int]) -> None:
    """The claim check reads the numbers: one digit changed in a claim no longer matches."""
    text = (CLAIMS / "low-week.md").read_text(encoding="utf-8")
    changed = tmp_path / "low-week.md"
    changed.write_text(text.replace("9,000", "9,001"), encoding="utf-8")
    monday = noise_weekly.findings(noise_weekly.weekly_totals(daily))
    assert numbers_in(changed)[0] != {monday["low"]}
