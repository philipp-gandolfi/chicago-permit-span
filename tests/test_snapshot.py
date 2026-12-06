"""Checks on the published Chicago extract (aggregates only; the raw download is not kept)."""

import csv
from pathlib import Path

import pytest

from chicago_permit_span.cli import main

ROOT = Path(__file__).parents[1]
MONTHLY = ROOT / "data/monthly_2024-01_to_2026-11.csv"


@pytest.mark.skipif(not MONTHLY.exists(), reason="extract not present")
def test_monthly_extract_is_complete_and_plausible() -> None:
    with MONTHLY.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    months = sorted({r["month"] for r in rows})
    assert months[0] == "2024-01" and months[-1] == "2026-11" and len(months) == 35
    for r in rows:
        assert int(r["issued"]) > 0 and int(r["open_at_month_end"]) >= 0
        assert 0 <= float(r["median_days"]) <= float(r["p90_days"])


@pytest.mark.skipif(not MONTHLY.exists(), reason="extract not present")
def test_trend_output_matches_the_published_file(capsys: pytest.CaptureFixture[str]) -> None:
    main(["trend", str(MONTHLY), "--review-type", "STANDARD PLAN REVIEW", "--last", "12"])
    published = (ROOT / "results/trend_standard_plan_review.txt").read_text()
    assert capsys.readouterr().out == published
