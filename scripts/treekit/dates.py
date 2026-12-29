"""Read common GEDCOM and vault dates without inventing precision.

An approximate or estimated date gets two years of leeway on either side.
A calculated date gets one. These are screening conventions, not corrections.
A Julian date can fall up to 13 days later in our calendar. Hebrew and French
Republican dates are placed by year only. A date like 03/05/1901 keeps both
readings. Unfamiliar wording stays readable, with both bounds open.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass, replace
from datetime import date, timedelta

_DAY = timedelta(days=1)
_JULIAN = timedelta(days=13)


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
            # The Julian allowance must not turn one year into two.
            years = max(0, (last - _JULIAN).year - first.year)
            if years == 0:
                return str(first.year)
            if years == 1:
                return f"{first.year}/{(first.year + 1) % 100:02d}"
            return f"about {(first.year + last.year) // 2}" if years <= 20 else f"{first.year} or later"
        if last:
            return f"before {(last + _DAY).year}"
        if first:
            return f"after {(first - _DAY).year}"
        return ""  # Words in a date field can name somebody.


_MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
_MONTH = {name.upper(): i for i, name in enumerate(_MONTHS, 1)}
_MONTH.update({name.upper(): i for i, name in enumerate(calendar.month_name) if i}, SEPT=9)
_LABELS = {"ABT": "about", "EST": "estimated", "CAL": "calculated", "INT": "interpreted as",
           "BEF": "before", "AFT": "after", "FROM": "from", "TO": "to"}
_WORDS = {"ABOUT": "ABT", "APPROX": "ABT", "APPROXIMATELY": "ABT", "AROUND": "ABT",
          "CIRCA": "ABT", "CA": "ABT", "C": "ABT", "ESTIMATED": "EST", "CALC": "CAL", "CALCULATED": "CAL",
          "BEFORE": "BEF", "AFTER": "AFT", "BETWEEN": "BET", "BTW": "BET"}


def _year_shift(day: date, years: int) -> date:
    year = min(9999, max(1, day.year + years))
    return day.replace(year=year, day=min(day.day, calendar.monthrange(year, day.month)[1]))


def _simple(text: str) -> DateValue | None:
    iso = re.fullmatch(r"(\d{3,4})(?:-(\d\d?)(?:-(\d\d?))?)?", text)
    if iso:
        year, month, day = iso.groups()
    else:
        m = re.fullmatch(r"(?:(\d\d?) )?([A-Z]{3,9}) (\d{3,4})", text)
        us = re.fullmatch(r"([A-Z]{3,9}) (\d\d?) (\d{3,4})", text)
        if m:
            day, month, year = m.groups()
        elif us:
            month, day, year = us.groups()
        else:
            return None
        if month not in _MONTH:
            return None
        month = _MONTH[month]
    y, month, day = int(year), int(month or 0), int(day or 0)
    if not 100 <= y <= 2999 or month > 12:
        return None
    label = " ".join(filter(None, [str(day or ""), _MONTHS[month - 1] if month else "", str(y)]))
    if (month, day) == (2, 29) and not calendar.isleap(y):
        # A leap day in the Julian calendar, or a slip of one day.
        return DateValue(text, date(y, 2, 28), date(y, 3, 1), True, label)
    end = month or 12
    return DateValue(text, date(y, month or 1, day or 1),
                     date(y, end, day or calendar.monthrange(y, end)[1]), bool(day), label)


def _numbers(text: str) -> DateValue | None:
    """Read 03/05/1901, where some countries write the day first and some the month."""
    year_first = re.fullmatch(r"(\d{4})([/.])(\d\d?)\2(\d\d?)", text)
    if year_first:
        return _simple(f"{year_first[1]}-{year_first[3]}-{year_first[4]}")
    m = re.fullmatch(r"(\d\d?)([/.-])(\d\d?)\2(\d{4})", text)
    if not m:
        return None
    a, b, year = int(m[1]), int(m[3]), m[4]
    pairs = {(month, day) for month, day in ((a, b), (b, a)) if 1 <= month <= 12}
    readings = list(filter(None, (_simple(f"{year}-{month}-{day}") for month, day in pairs)))
    if len(readings) == 1:
        return readings[0]
    if not readings:
        return None
    return DateValue(text, min(r.earliest for r in readings), max(r.latest for r in readings), True, text)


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
    decade = re.fullmatch(r"(\d{3}0)'?S", text)
    if decade:
        a = _simple(decade[1])
        return a and DateValue(text, a.earliest, _year_shift(a.latest, 9), False, f"{decade[1]}s")
    # Birth indexes give a quarter, such as JAN-FEB-MAR 1850.
    quarter = re.fullmatch(r"([A-Z]{3,9})(?:[-/][A-Z]{3,9})?[-/]([A-Z]{3,9}) (\d{3,4})", text)
    if quarter:
        a, b = _simple(f"{quarter[1]} {quarter[3]}"), _simple(f"{quarter[2]} {quarter[3]}")
        if a and b and a.earliest < b.earliest:
            return DateValue(text, a.earliest, b.latest, False, f"{a.display.split()[0]} to {b.display}")
        return None
    return _simple(text) or _numbers(text)


_OTHER_MONTHS = {"HEBREW": "TSH CSH KSL TVT SHV ADR ADS NSN IYR SVN TMZ AAV ELL".split(),
                 "FRENCH": "VEND BRUM FRIM NIVO PLUV VENT GERM FLOR PRAI MESS THER FRUC COMP".split()}


def _other_calendar(raw: str, value: str) -> DateValue | None:
    m = re.fullmatch(r"(?:@#D)?(FRENCH[ _]R|HEBREW)@? ((?:\d\d? )?(?:([A-Z]{3,4}) )?(\d{1,4}))", value)
    if not m or m[3] and m[3] not in _OTHER_MONTHS[m[1][:6]]:
        return None
    year, exact = int(m[4]), m[2].count(" ") == 2
    if m[1] == "HEBREW":
        if not 4000 <= year <= 6500:
            return None
        span, name = (date(year - 3761, 9, 1), date(year - 3760, 10, 10)), "Hebrew"
    else:
        if not 1 <= year <= 14:
            return None
        span, name = (date(1791 + year, 9, 22), date(1792 + year, 9, 24)), "French Republican"
    return DateValue(raw, *span, exact, f"{m[2].title()} ({name} calendar)")


def _tidy(text: str) -> str:
    """Bring the spellings used by different programs to the GEDCOM form."""
    value = re.sub(r"(?<=[A-Z])\.|(?<=\d)\.(?= )|,", " ", text.upper())
    # "199?" is the 1990s with an unknown last digit, not the year 199.
    value = re.sub(r"(?<!\d)([12]\d\d)\s*\?+", r"\g<1>0S ", value)
    value = re.sub(r"\s*[-\u2010-\u2015]\s*", "-", value)
    value = " ".join(value.split())
    if value.startswith("(") and value.endswith(")"):
        value = value[1:-1].strip()
    value = re.sub(r"^(?:~ ?|CA?(?=\d))", "ABT ", value)
    first, _, rest = value.partition(" ")
    value = f"{_WORDS.get(first, first)} {rest}".strip()
    if value.endswith("?"):
        value = value.rstrip("? ")
        if value.partition(" ")[0] not in {*_LABELS, "BET"}:
            value = "ABT " + value
    return value


def _read(raw: str, value: str) -> DateValue | None:
    span = (re.fullmatch(r"(BET|FROM) (.+?) (?:AND|TO|&) (.+)", value)
            or re.fullmatch(r"(?:(BET|FROM) )?(.*?\d{4})-(.*\d{4})", value))
    either = re.fullmatch(r"(.+?) OR (.+)", value)
    if span or either:
        start, end = span.groups()[1:] if span else either.groups()
        a, b = _bounds(start), _bounds(end)
        if not a or not b:
            return None
        if either and not span:
            label = f"{a.display} or {b.display}"
        elif span[1] == "BET":
            label = f"between {a.display} and {b.display}"
        else:
            label = f"{'from ' if span[1] else ''}{a.display} to {b.display}"
        return DateValue(raw, min(a.earliest, b.earliest), max(a.latest, b.latest), False, label)

    tag, _, rest = value.partition(" ")
    if tag not in _LABELS:
        tag, rest = "", value
    if tag == "INT":
        rest = rest.partition(" (")[0]
    item = _bounds(rest)
    if not item:
        return None
    lo, hi = item.earliest, item.latest
    # For 03/05/1901 "after" starts from the first reading and "before" ends at the last.
    first, last = (lo, hi) if item.exact_day else (hi, lo)
    if tag in ("ABT", "EST", "CAL"):
        years = 1 if tag == "CAL" else 2
        lo, hi = _year_shift(lo, -years), _year_shift(hi, years)
    elif tag in ("BEF", "TO"):
        lo, hi = None, last - _DAY if tag == "BEF" else hi
    elif tag in ("AFT", "FROM"):
        lo, hi = first + _DAY if tag == "AFT" else lo, None
    label = f"{_LABELS[tag]} {item.display}" if tag else item.display
    return DateValue(raw, lo, hi, item.exact_day and not tag, label)


def parse_date(text: str) -> DateValue | None:
    """Preserve the original spelling even if the date cannot be compared."""
    raw = (text or "").strip()
    if not raw:
        return None
    value, julian = re.subn(r"@#DJULIAN@ ?|\bJULIAN ", "", _tidy(raw))
    value = re.sub(r"@#DGREGORIAN@ ?|\bGREGORIAN ", "", value)
    try:
        found = _read(raw, value) or _other_calendar(raw, value)
        if found and julian:
            found = replace(found, latest=found.latest and found.latest + _JULIAN,
                            display=f"{found.display} (Julian calendar)")
    except (ValueError, OverflowError):
        found = None
    return found or DateValue(raw, None, None, False, raw)
