"""Decision time and the stock of open applications from Chicago's issued-permit data.

Definitions (also in the README):
- decision time: issue date minus application start date, in days, per issued permit;
- open on day D (later issued): permits whose application started on or before D and that
  were issued after D. It is a lower bound of the true stock of open applications, because
  the dataset holds only issued permits.
"""

from __future__ import annotations

import csv
import json
import statistics
import urllib.parse
import urllib.request
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

DATASET = "https://data.cityofchicago.org/resource/ydr8-5enu.json"
FIELDS = ["permit_type", "review_type", "application_start_date", "issue_date", "processing_time"]

CANNOT_SHOW = [
    "Only issued permits are published: applications still waiting, withdrawn or refused are "
    "missing, so the stock of open applications shown is a lower bound, and it is too low for "
    "recent days, whose open applications have mostly not been issued yet.",
    "The clock runs from application start to issue and includes time the applicant spends on "
    "corrections; it does not split the city's time from the applicant's.",
    "Speed is not quality: nothing here shows whether a review caught what it should have.",
]


@dataclass(frozen=True)
class Permit:
    review_type: str
    permit_type: str
    started: date | None
    issued: date | None
    processing_time: int | None


@dataclass(frozen=True)
class Row:
    review_type: str
    count: int
    median_days: float | None
    p90_days: float | None
    mismatches: int  # published processing_time differs from issue minus start


def _day(value: str | None) -> date | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "")[:19]).date()


def from_record(r: dict[str, Any]) -> Permit:
    pt = r.get("processing_time")
    return Permit(
        review_type=str(r.get("review_type") or "UNKNOWN").strip(),
        permit_type=str(r.get("permit_type") or "").strip(),
        started=_day(r.get("application_start_date")),
        issued=_day(r.get("issue_date")),
        processing_time=int(float(pt)) if pt not in (None, "") else None,
    )


def quantile(values: list[int], q: float) -> float:
    ordered = sorted(values)
    k = (len(ordered) - 1) * q
    lo = int(k)
    hi = min(lo + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (k - lo)


@dataclass(frozen=True)
class Summary:
    rows: list[Row]
    total: int
    no_start: int
    negative: int


def summarize(permits: list[Permit]) -> Summary:
    groups: dict[str, list[int]] = defaultdict(list)
    mismatches: dict[str, int] = defaultdict(int)
    no_start = negative = 0
    for p in permits:
        if p.started is None or p.issued is None:
            no_start += 1
            continue
        days = (p.issued - p.started).days
        if days < 0:
            negative += 1
            continue
        groups[p.review_type].append(days)
        if p.processing_time is not None and p.processing_time != days:
            mismatches[p.review_type] += 1
    rows = [
        Row(
            review_type=k,
            count=len(v),
            median_days=float(statistics.median(v)),
            p90_days=round(quantile(v, 0.9), 1),
            mismatches=mismatches[k],
        )
        for k, v in sorted(groups.items(), key=lambda kv: -len(kv[1]))
    ]
    return Summary(rows, len(permits), no_start, negative)


def open_on(permits: list[Permit], day: date) -> dict[str, int]:
    """Permits started on or before `day` and issued after it, by review type (a lower bound)."""
    out: dict[str, int] = defaultdict(int)
    for p in permits:
        if p.started is not None and p.issued is not None and p.started <= day < p.issued:
            out[p.review_type] += 1
    return dict(out)


@dataclass(frozen=True)
class MonthRow:
    month: str  # YYYY-MM of the issue date
    review_type: str
    issued: int
    median_days: float
    p90_days: float
    open_at_month_end: int  # lower bound, see open_on


def monthly(permits: list[Permit], first: date, last: date) -> list[MonthRow]:
    """Decision time by issue month and review type, with the open stock at each month end."""
    by: dict[tuple[str, str], list[int]] = defaultdict(list)
    for p in permits:
        if p.started is None or p.issued is None or p.issued < p.started:
            continue
        if first <= p.issued <= last:
            by[(p.issued.strftime("%Y-%m"), p.review_type)].append((p.issued - p.started).days)
    rows = []
    for (month, review), days in sorted(by.items()):
        y, m = int(month[:4]), int(month[5:])
        end = date(y + (m == 12), m % 12 + 1, 1)
        month_end = date.fromordinal(end.toordinal() - 1)
        rows.append(
            MonthRow(
                month,
                review,
                len(days),
                float(statistics.median(days)),
                round(quantile(days, 0.9), 1),
                open_on(permits, month_end).get(review, 0),
            )
        )
    return rows


def write_monthly(rows: list[MonthRow], path: Path) -> None:
    with path.open("w", newline="") as handle:
        w = csv.writer(handle)
        w.writerow(
            ["month", "review_type", "issued", "median_days", "p90_days", "open_at_month_end"]
        )
        for r in rows:
            w.writerow(
                [r.month, r.review_type, r.issued, r.median_days, r.p90_days, r.open_at_month_end]
            )


def _get_json(url: str, tries: int = 5) -> list[dict[str, Any]]:  # pragma: no cover - network
    """GET with a few retries: the portal answers 503 when it is busy."""
    import time
    import urllib.error

    request = urllib.request.Request(url, headers={"User-Agent": "chicago-permit-span"})
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                data: list[dict[str, Any]] = json.load(response)
                return data
        except urllib.error.HTTPError as error:
            if error.code < 500 or attempt == tries:
                raise
            time.sleep(10 * attempt)
    raise RuntimeError("unreachable")


def fetch(since: str, destination: Path, page: int = 10000) -> Path:
    """Download issued permits since a date (issue date) from the city's portal, page by page.

    Only five columns are requested: no address, contractor or description leaves the portal.
    """
    records: list[dict[str, Any]] = []
    while True:
        query = urllib.parse.urlencode(
            {
                "$select": ",".join(FIELDS),
                "$where": f"issue_date >= '{since}'",
                "$order": "issue_date, id",
                "$limit": str(page),
                "$offset": str(len(records)),
            }
        )
        batch = _get_json(f"{DATASET}?{query}")
        records += batch
        if len(batch) < page:
            break
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / f"chicago_permits_issued_since_{since}.json"
    path.write_text(json.dumps(records))
    return path


def load(path: Path) -> list[Permit]:
    if path.suffix == ".csv":
        with path.open(newline="") as handle:
            return [from_record(r) for r in csv.DictReader(handle)]
    records: list[dict[str, Any]] = json.loads(path.read_text())
    return [from_record(r) for r in records]
