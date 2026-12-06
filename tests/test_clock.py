from datetime import date

import pytest

from chicago_permit_span.cli import main
from chicago_permit_span.clock import Permit, from_record, monthly, open_on, quantile, summarize


def p(review: str, start: date | None, issue: date | None, pt: int | None = None) -> Permit:
    return Permit(review, "X", start, issue, pt)


def test_from_record_parses_socrata_timestamps() -> None:
    r = from_record(
        {
            "review_type": "EASY PERMIT WEB",
            "application_start_date": "2026-01-05T00:00:00.000",
            "issue_date": "2026-01-07T00:00:00.000",
            "processing_time": "2",
        }
    )
    assert r.started == date(2026, 1, 5) and r.issued == date(2026, 1, 7) and r.processing_time == 2


def test_summary_groups_and_flags() -> None:
    s = summarize(
        [
            p("A", date(2026, 1, 1), date(2026, 1, 11), 10),
            p("A", date(2026, 1, 1), date(2026, 1, 21), 19),
            p("B", date(2026, 1, 1), date(2026, 1, 2)),
            p("B", None, date(2026, 1, 2)),
            p("B", date(2026, 1, 5), date(2026, 1, 2)),
        ]
    )
    a = next(r for r in s.rows if r.review_type == "A")
    assert a.count == 2 and a.median_days == 15 and a.mismatches == 1
    assert s.no_start == 1 and s.negative == 1


def test_quantile() -> None:
    assert quantile([1, 2, 3, 4, 5], 0.9) == pytest.approx(4.6)


def test_demo(capsys) -> None:  # type: ignore[no-untyped-def]
    assert main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "lower bound" in out and "Open on 2026-04-30" in out


def test_open_on_counts_started_not_yet_issued() -> None:
    permits = [
        p("A", date(2026, 1, 1), date(2026, 2, 1)),  # open on 1-15
        p("A", date(2026, 1, 15), date(2026, 1, 20)),  # started on the day, issued after: open
        p("A", date(2026, 1, 1), date(2026, 1, 15)),  # issued that day: not open
        p("B", date(2026, 1, 16), date(2026, 2, 1)),  # not started yet
        p("B", None, date(2026, 2, 1)),
    ]
    assert open_on(permits, date(2026, 1, 15)) == {"A": 2}


def test_monthly_rows_with_month_end_stock() -> None:
    permits = [
        p("A", date(2026, 1, 1), date(2026, 1, 11)),
        p("A", date(2026, 1, 1), date(2026, 1, 31)),
        p("A", date(2026, 1, 20), date(2026, 2, 10)),
    ]
    rows = monthly(permits, date(2026, 1, 1), date(2026, 2, 28))
    jan = next(r for r in rows if r.month == "2026-01")
    assert jan.issued == 2 and jan.median_days == 20 and jan.open_at_month_end == 1
    feb = next(r for r in rows if r.month == "2026-02")
    assert feb.issued == 1 and feb.open_at_month_end == 0
