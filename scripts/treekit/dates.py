"""Read common GEDCOM and vault dates without inventing precision.

An approximate or estimated date gets two years of leeway on either side.
A calculated date gets one. These are screening conventions, not corrections.
Unfamiliar wording and other calendars stay readable, with both bounds open.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class DateValue:
    raw: str
    earliest: date | None
    latest: date | None
    exact_day: bool
    display: str

    @property
    def short(self) -> str:
        """The year, or the nearest thing to one, for a small space."""
        first, last = self.earliest, self.latest
        if first and last:
            years = last.year - first.year
            if years == 0:
                return str(first.year)
            if years == 1:
                return f"{first.year}/{last.year % 100:02d}"
            return f"about {(first.year + last.year) // 2}" if years <= 20 else f"{first.year} or later"
        if last:
            return f"before {(last + _DAY).year}"
        if first:
            return f"after {(first - _DAY).year}"
        return self.raw if len(self.raw) <= 14 else ""


_MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
_MONTH = {name.upper(): i for i, name in enumerate(_MONTHS, 1)}
_DAY = timedelta(days=1)


def _year_shift(day: date, years: int) -> date:
    year = min(9999, max(1, day.year + years))
    return day.replace(year=year, day=min(day.day, calendar.monthrange(year, day.month)[1]))


def _simple(text: str) -> DateValue | None:
    iso = re.fullmatch(r"(\d{3,4})(?:-(\d\d?)(?:-(\d\d?))?)?", text)
    if iso:
        year, month, day = iso.groups()
    else:
        m = re.fullmatch(r"(?:(\d\d?) )?([A-Z]{3}) (\d{3,4})", text)
        if not m or m[2] not in _MONTH:
            return None
        day, month, year = m[1], _MONTH[m[2]], m[3]
    y = int(year)
    lo = date(y, int(month or 1), int(day or 1))
    end_month = int(month or 12)
    hi = date(y, end_month, int(day or calendar.monthrange(y, end_month)[1]))
    label = str(y)
    if month:
        label = f"{_MONTHS[lo.month - 1]} {label}"
    if day:
        label = f"{lo.day} {label}"
    return DateValue(text, lo, hi, bool(day), label)


def _bounds(text: str) -> DateValue | None:
    dual = re.fullmatch(r"(.*?)(\d{3,4})/(\d{1,4})", text)
    if dual:
        prefix, first, suffix = dual.groups()
        second = int(first[:-len(suffix)] + suffix)
        if second < int(first):
            second += 10 ** len(suffix)
        if second != int(first) + 1:
            return None
        a, b = _simple(prefix + first), _simple(prefix + str(second))
        if a and b:
            return DateValue(text, a.earliest, b.latest, False, f"{a.display}/{suffix}")
        return None
    return _simple(text)


def parse_date(text: str) -> DateValue | None:
    """Preserve the original spelling even if the date cannot be compared."""
    raw = (text or "").strip()
    if not raw:
        return None
    unknown = DateValue(raw, None, None, False, raw)
    value = " ".join(raw.upper().split())
    value = value.removeprefix("@#DGREGORIAN@ ").removeprefix("GREGORIAN ")
    value = re.sub(r"^(?:C\.|CIRCA|ABOUT|CA\.)\s*", "ABT ", value)
    try:
        span = re.fullmatch(r"(BET|FROM) (.+?) (AND|TO) (.+)", value)
        either = re.fullmatch(r"(.+?) OR (.+)", value)
        if span or either:
            start, end = (span[2], span[4]) if span else either.groups()
            a, b = _bounds(start), _bounds(end)
            if not a or not b:
                return unknown
            if either:
                label = f"{a.display} or {b.display}"
            elif span[1] == "BET":
                label = f"between {a.display} and {b.display}"
            else:
                label = f"from {a.display} to {b.display}"
            return DateValue(raw, min(a.earliest, b.earliest), max(a.latest, b.latest), False, label)

        labels = {"ABT": "about", "EST": "estimated", "CAL": "calculated",
                  "INT": "interpreted as", "BEF": "before", "AFT": "after",
                  "FROM": "from", "TO": "to"}
        tag, _, rest = value.partition(" ")
        if tag not in labels:
            tag, rest = "", value
        if tag == "INT":
            rest = rest.partition(" (")[0]
        item = _bounds(rest)
        if not item:
            return unknown
        lo, hi = item.earliest, item.latest
        if tag in ("ABT", "EST", "CAL"):
            years = 1 if tag == "CAL" else 2
            lo, hi = _year_shift(lo, -years), _year_shift(hi, years)
        elif tag in ("BEF", "TO"):
            lo, hi = None, lo - _DAY if tag == "BEF" else hi
        elif tag in ("AFT", "FROM"):
            lo, hi = hi + _DAY if tag == "AFT" else lo, None
        label = f"{labels[tag]} {item.display}" if tag else item.display
        return DateValue(raw, lo, hi, item.exact_day and not tag, label)
    except (ValueError, OverflowError):
        return unknown
