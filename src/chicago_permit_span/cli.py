"""Command line: chicago-permit-span demo | fetch | report FILE."""

from __future__ import annotations

import argparse
from datetime import date
from importlib import resources
from pathlib import Path

from chicago_permit_span import __version__
from chicago_permit_span.clock import (
    CANNOT_SHOW,
    Summary,
    fetch,
    load,
    monthly,
    open_on,
    summarize,
    write_monthly,
)


def render(s: Summary) -> str:
    lines = [f"{'Review type':<34}{'Permits':>8}{'Median':>8}{'P90':>8}{'Mismatch':>10}"]
    for r in s.rows:
        lines.append(
            f"{r.review_type[:33]:<34}{r.count:>8}{r.median_days or 0:>8.0f}"
            f"{r.p90_days or 0:>8.0f}{r.mismatches:>10}"
        )
    lines.append(
        f"Decision time: days from application start to issue. {s.total} records; {s.no_start} "
        f"without both dates and {s.negative} with issue before start were left out."
    )
    lines.append("What this data cannot show:")
    lines += [f"- {c}" for c in CANNOT_SHOW]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="chicago-permit-span")
    parser.add_argument("--version", action="version", version=f"chicago-permit-span {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="report on bundled MODEL records")
    f = sub.add_parser("fetch", help="download issued permits from the city's portal")
    f.add_argument("--since", required=True, help="issue date, YYYY-MM-DD")
    f.add_argument("--destination", type=Path, default=Path("fetched"))
    r = sub.add_parser("report", help="report on a fetched JSON or CSV file")
    r.add_argument("path", type=Path)
    r.add_argument("--open-on", help="YYYY-MM-DD: also count applications open on that day")
    m = sub.add_parser("monthly", help="write decision time and open stock by month to a CSV")
    m.add_argument("path", type=Path)
    m.add_argument("--first", required=True, help="first issue day, YYYY-MM-DD")
    m.add_argument("--last", required=True, help="last issue day, YYYY-MM-DD")
    m.add_argument("--out", type=Path, required=True)
    t = sub.add_parser("trend", help="print one review type from a monthly CSV")
    t.add_argument("path", type=Path)
    t.add_argument("--review-type", required=True)
    t.add_argument("--last", type=int, default=12, help="number of months to print")
    args = parser.parse_args(argv)
    if args.command == "trend":
        import csv

        with args.path.open(newline="") as handle:
            found = [x for x in csv.DictReader(handle) if x["review_type"] == args.review_type]
        print(f"{args.review_type}: decision time in days by issue month; open = lower bound")
        print(f"{'Month':<9}{'Issued':>8}{'Median':>8}{'P90':>8}{'Open at month end':>19}")
        for row in found[-args.last :]:
            print(
                f"{row['month']:<9}{int(row['issued']):>8}{float(row['median_days']):>8.0f}"
                f"{float(row['p90_days']):>8.0f}{int(row['open_at_month_end']):>19}"
            )
        return 0
    if args.command == "fetch":
        print(f"Wrote {fetch(args.since, args.destination)}")
        return 0
    if args.command == "report":
        permits = load(args.path)
        print(render(summarize(permits)))
        if args.open_on:
            day = date.fromisoformat(args.open_on)
            counts = open_on(permits, day)
            print(f"Open on {day} and issued later (lower bound): {sum(counts.values())}")
            for k, v in sorted(counts.items(), key=lambda kv: -kv[1]):
                print(f"  {k[:40]:<42}{v:>7}")
        return 0
    if args.command == "monthly":
        rows = monthly(
            load(args.path), date.fromisoformat(args.first), date.fromisoformat(args.last)
        )
        write_monthly(rows, args.out)
        print(f"Wrote {len(rows)} rows to {args.out}")
        return 0
    with resources.as_file(
        resources.files("chicago_permit_span").joinpath("examples/model_permits.csv")
    ) as path:
        print("SYNTHETIC data: invented permits in the city's column layout.")
        permits = load(path)
        print(render(summarize(permits)))
        day = date(2026, 4, 30)
        print(
            f"Open on {day} and issued later (lower bound): {sum(open_on(permits, day).values())}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
