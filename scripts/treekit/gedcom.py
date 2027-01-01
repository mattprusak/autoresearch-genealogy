"""Export a loaded Tree to a GEDCOM 5.5.1 (UTF-8) file, offline.

Designed for importing vault notes (or round-tripping a GEDCOM file) into
genealogy programs such as MyHeritage, Ancestry or FamilySearch.

Privacy is strict by default: living people are anonymized to ``Living`` with
no dates, places, notes, sources or contacts. About people who have died the
file holds names, dates, places and grades, like the family page. Jobs and the
titles of sources can tell about the living, so they need
``include_details=True``, and notes need ``include_notes=True``. Only
``living="include"`` exports jobs and sources without asking.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Iterable

from .dates import DateValue, parse_date
from .model import COUPLE_EVENTS, TIERS, Event, ParentLink, Person, Tree
from .private import PLAIN_EVENTS, Living, any_living, own_events

LIVING_MODES = ("hide", "names", "exclude", "include")
_TIER_RANK = {tier: index for index, tier in enumerate(TIERS)}
_GEDCOM_MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
_EVENT_TO_TAG = {
    "birth": "BIRT",
    "death": "DEAT",
    "burial": "BURI",
    "cremation": "CREM",
    "baptism": "BAPM",
    "christening": "CHR",
    "marriage": "MARR",
    "divorce": "DIV",
    "emigration": "EMIG",
    "immigration": "IMMI",
    "naturalization": "NATU",
    "occupation": "OCCU",
    "residence": "RESI",
    "census": "CENS",
    "education": "EDUC",
    "religion": "RELI",
    "will": "WILL",
    "probate": "PROB",
    "adoption": "ADOP",
    "event": "EVEN",
    "graduation": "GRAD",
    "retirement": "RETI",
    "military": "_MILT",
    "bar mitzvah": "BARM",
    "confirmation": "CONF",
    "bat mitzvah": "BASM",
    "blessing": "BLES",
    "first communion": "FCOM",
    "ordination": "ORDN",
    "engagement": "ENGA",
    "marriage banns": "MARB",
    "marriage contract": "MARC",
    "marriage licence": "MARL",
    "marriage settlement": "MARS",
    "annulment": "ANUL",
    "divorce filing": "DIVF",
    "property record": "PROP",
    "recorded fact": "FACT",
}
_PEDIGREE_TAGS = {"birth": "birth", "adopted": "adopted", "foster": "foster", "step": "step"}
_MAX_LINE_BYTES = 248  # Margin below the GEDCOM 5.5.1 limit of 255 characters/bytes.


@dataclass(frozen=True)
class GedcomOptions:
    """Configuration controlling privacy, filtering and metadata of the export."""

    living: str = "hide"
    include_sources: bool = True
    include_notes: bool = False
    include_details: bool = False  # Jobs and sources, when living people are left out.
    min_tier: str = "unsourced"
    mark_unproven: bool = True
    transliterate: bool = False
    source_name: str = "autoresearch-genealogy"

    def __post_init__(self) -> None:
        if self.living not in LIVING_MODES:
            choices = ", ".join(LIVING_MODES)
            raise ValueError(f"Unsupported living mode {self.living!r}. Choose one of: {choices}.")
        if self.min_tier not in _TIER_RANK:
            choices = ", ".join(TIERS)
            raise ValueError(f"Unsupported min_tier {self.min_tier!r}. Choose one of: {choices}.")


@dataclass(frozen=True)
class ExportStats:
    """Summary counts produced alongside a GEDCOM export."""

    people_exported: int = 0
    people_excluded: int = 0
    living_masked: int = 0
    families_exported: int = 0
    sources_exported: int = 0
    links_filtered: int = 0


@dataclass
class _FamilyBucket:
    """Intermediate representation of a GEDCOM FAM record."""

    id: str
    husb: str | None = None
    wife: str | None = None
    extra_parents: list[str] | None = None
    children: list[str] | None = None
    child_links: dict[str, list[ParentLink]] | None = None
    events: list[Event] | None = None

    def __post_init__(self) -> None:
        if self.extra_parents is None:
            self.extra_parents = []
        if self.children is None:
            self.children = []
        if self.child_links is None:
            self.child_links = {}
        if self.events is None:
            self.events = []

    @property
    def partner_ids(self) -> list[str]:
        return [pid for pid in (self.husb, self.wife, *self.extra_parents) if pid]


def _escape_value(value: str) -> str:
    """Escape literal ``@`` characters as required by GEDCOM 5.5.1."""
    if value.startswith("@"):
        return "@" + value
    return value


def _split_utf8(text: str, max_bytes: int) -> list[str]:
    """Split a string into chunks that each fit within ``max_bytes`` of UTF-8."""
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive.")
    if not text:
        return [""]
    chunks: list[str] = []
    current: list[str] = []
    size = 0
    for ch in text:
        ch_size = len(ch.encode("utf-8"))
        if current and size + ch_size > max_bytes:
            # No line may begin with an @, because that would start a link to a record.
            line = [*current, ch]
            keep = next((i for i in range(len(current), 0, -1) if line[i] != "@"), 0)
            if keep:
                chunks.append("".join(line[:keep]))
                current = line[keep:]
                size = len("".join(current).encode("utf-8"))
                continue
        current.append(ch)
        size += ch_size
    if current:
        chunks.append("".join(current))
    return chunks


class GedcomWriter:
    """Low-level GEDCOM 5.5.1 line serializer with UTF-8 safe CONC/CONT folding."""

    def __init__(self, max_line_bytes: int = _MAX_LINE_BYTES) -> None:
        self._max_line_bytes = max_line_bytes
        self._lines: list[str] = []

    def line(self, level: int, tag: str, value: str = "", *, xref: str | None = None) -> None:
        prefix = f"{level} @{xref}@ {tag}" if xref else f"{level} {tag}"
        if value:
            self._lines.append(f"{prefix} {value}")
        else:
            self._lines.append(prefix)

    def text(self, level: int, tag: str, value: str, *, escape: bool = True) -> None:
        """Emit a possibly multi-line, long text value using ``CONT`` and ``CONC``."""
        cleaned = value.replace("\r\n", "\n").replace("\r", "\n")
        paragraphs = cleaned.split("\n")
        for index, paragraph in enumerate(paragraphs):
            current_level = level if index == 0 else level + 1
            current_tag = tag if index == 0 else "CONT"
            payload = _escape_value(paragraph) if escape else paragraph
            prefix_bytes = len(f"{current_level} {current_tag} ".encode("utf-8"))
            budget = max(16, self._max_line_bytes - prefix_bytes)
            chunks = _split_utf8(payload, budget)
            self.line(current_level, current_tag, chunks[0])
            cont_prefix_bytes = len(f"{level + 1} CONC ".encode("utf-8"))
            cont_budget = max(16, self._max_line_bytes - cont_prefix_bytes)
            for remainder in _split_utf8("".join(chunks[1:]), cont_budget) if len(chunks) > 1 else ():
                self.line(level + 1, "CONC", remainder)

    def render(self) -> str:
        return "\n".join(self._lines) + "\n"


@dataclass(frozen=True)
class ParsedName:
    """Structured GEDCOM 5.5.1 name components derived from a person's display name."""

    gedcom: str
    givn: str = ""
    surn: str = ""
    marnm: str = ""


_MAIDEN_MARKER_RE = re.compile(
    r"\(\s*(?:урожд\.?|урожд[её]нная|n[eé]e|born)\s+([^)]+?)\s*\)",
    re.IGNORECASE,
)
_MAIDEN_UNKNOWN_RE = re.compile(
    r"\(\s*(?:девичья\s+фамилия\s+неизвестна|maiden\s+name\s+unknown)\s*\)",
    re.IGNORECASE,
)
_EDITORIAL_PAREN_RE = re.compile(
    r"\(\s*(?:по\s+рождению|девичья\s+фамилия[^)]*|жена\s+[^)]*|ошибочно\s+[^)]*)\s*\)",
    re.IGNORECASE,
)
_BRACKETS_RE = re.compile(r"\([^()]*\)?|\[[^\[\]]*\]?")
_MARKDOWN_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")
_MARKDOWN_CODE_RE = re.compile(r"`([^`]+)`")


_CYRILLIC_RE = re.compile(r"[А-Яа-яЁёІіЇїЎўЄєҐґ]")
_CYRILLIC_TO_LATIN = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d",
    "е": "e", "ё": "e", "ж": "zh", "з": "z", "и": "i",
    "й": "y", "к": "k", "л": "l", "м": "m", "н": "n",
    "о": "o", "п": "p", "р": "r", "с": "s", "т": "t",
    "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch",
    "ш": "sh", "щ": "shch", "ъ": "", "ы": "y", "ь": "",
    "э": "e", "ю": "yu", "я": "ya",
    "і": "i", "ї": "yi", "ў": "u", "є": "ye", "ґ": "g",
}


def transliterate_cyrillic(text: str) -> str:
    """Transliterate Russian/Belarusian/Ukrainian Cyrillic text into Latin script."""
    if not text or not _CYRILLIC_RE.search(text):
        return text
    out: list[str] = []
    for i, ch in enumerate(text):
        low = ch.lower()
        if low not in _CYRILLIC_TO_LATIN:
            out.append(ch)
            continue
        mapped = _CYRILLIC_TO_LATIN[low]
        if ch.isupper() and mapped:
            next_ch = text[i + 1] if i + 1 < len(text) else ""
            if next_ch.isupper() and len(mapped) > 1:
                mapped = mapped.upper()
            else:
                mapped = mapped[0].upper() + mapped[1:]
        out.append(mapped)
    return "".join(out)


def _clean_place(place: str) -> str:
    """Strip inline Markdown emphasis/code markers from a GEDCOM PLAC value."""
    cleaned = _MARKDOWN_BOLD_RE.sub(r"\1", place)
    cleaned = _MARKDOWN_CODE_RE.sub(r"\1", cleaned)
    return " ".join(cleaned.split())


def _split_surname_candidates(surname: str | None) -> list[str]:
    """Split a possibly multi-variant surname field (e.g. ``A / B``) into clean tokens."""
    if not surname:
        return []
    parts = [p.strip() for p in surname.split("/")]
    result: list[str] = []
    for part in parts:
        clean = " ".join(part.split())
        if not clean:
            continue
        # Skip editorial annotations like "Не Огаркова (описка 1840 г.)".
        if "(" in clean or ")" in clean or len(clean.split()) > 2:
            continue
        result.append(clean)
    return result


def _surname_variants(surname: str) -> list[str]:
    """Return case-insensitive Russian gendered variants for matching a surname in text."""
    variants = [surname]
    low = surname.lower()
    if low.endswith(("ов", "ев", "ёв", "ин", "ын")):
        variants.append(surname + "а")
    elif low.endswith(("ова", "ева", "ёва", "ина", "ына")):
        variants.append(surname[:-1])
    elif low.endswith(("ский", "цкий")):
        variants.append(surname[:-2] + "ая")
    elif low.endswith(("ская", "цкая")):
        variants.append(surname[:-2] + "ий")
    elif low.endswith(("ой", "ый", "ий")) and len(surname) > 3:
        variants.append(surname[:-2] + "ая")
    return variants


def _fold_yo(text: str) -> str:
    """Fold Russian ``ё``/``Ё`` to ``е``/``Е`` for 1:1 index-preserving surname matching."""
    return text.replace("ё", "е").replace("Ё", "Е")


def _find_surname_token(text: str, candidates: Iterable[str]) -> tuple[int, int, str] | None:
    """Find the first matching surname token (including Russian gendered and е/ё variants) in ``text``."""
    folded_text = _fold_yo(text)
    for candidate in candidates:
        for variant in _surname_variants(candidate):
            pattern = re.compile(rf"(?<!\S){re.escape(_fold_yo(variant))}(?!\S)", re.IGNORECASE)
            match = pattern.search(folded_text)
            if match:
                return match.start(), match.end(), text[match.start():match.end()]
    return None


def parse_gedcom_name(name: str, surname: str | None = None) -> ParsedName:
    """Parse a personal display name into GEDCOM 5.5.1 ``NAME``, ``GIVN``, ``SURN``, and ``_MARNM``."""
    clean_name = " ".join((name or "").split())
    candidates = _split_surname_candidates(surname)
    fallback_surn = candidates[0] if candidates else ""

    if not clean_name:
        if fallback_surn:
            return ParsedName(gedcom=f"/{fallback_surn}/", surn=fallback_surn)
        return ParsedName(gedcom="/Unknown/")
    if "/" in clean_name:
        return ParsedName(gedcom=clean_name)

    # 1. Explicit maiden name marker: e.g. "Анна Трофимовна Агаркова (урожд. Беседина)".
    maiden_match = _MAIDEN_MARKER_RE.search(clean_name)
    if maiden_match:
        maiden = " ".join(maiden_match.group(1).replace("/", " ").split())
        base = " ".join((clean_name[:maiden_match.start()] + " " + clean_name[maiden_match.end():]).split())
        married = ""
        givn = base
        maiden_folded = {_fold_yo(v.lower()) for v in _surname_variants(maiden)}
        hit = _find_surname_token(base, candidates)
        if hit:
            start, end, matched = hit
            if _fold_yo(matched.lower()) not in maiden_folded:
                married = matched
                givn = " ".join((base[:start] + " " + base[end:]).split())
        else:
            words = base.split()
            if len(words) >= 2:
                last_word = words[-1].strip(",.;")
                if last_word and _fold_yo(last_word.lower()) not in maiden_folded:
                    married = last_word
                    givn = " ".join(words[:-1])
        gedcom = f"{givn} /{maiden}/".strip() if givn else f"/{maiden}/"
        return ParsedName(gedcom=gedcom, givn=givn, surn=maiden, marnm=married)

    # 2. Maiden name explicitly unknown: keep the husband's/family surname in _MARNM, not SURN.
    if _MAIDEN_UNKNOWN_RE.search(clean_name):
        base = " ".join(_EDITORIAL_PAREN_RE.sub("", clean_name).split())
        hit = _find_surname_token(base, candidates)
        if hit:
            start, end, matched = hit
            givn = " ".join((base[:start] + " " + base[end:]).split())
            return ParsedName(gedcom=givn or base, givn=givn, marnm=matched)
        words = base.split()
        if len(words) >= 2:
            return ParsedName(gedcom=" ".join(words[:-1]), givn=" ".join(words[:-1]), marnm=words[-1])
        return ParsedName(gedcom=base, givn=base)

    # 3. Strip editorial qualifiers like "(по рождению)" when matching surname.
    stripped = " ".join(_EDITORIAL_PAREN_RE.sub("", clean_name).split())
    work = stripped or clean_name
    hit = _find_surname_token(work, candidates)
    if hit:
        start, end, matched = hit
        before = work[:start].strip()
        after = work[end:].strip()
        parts = [p for p in (before, f"/{matched}/", after) if p]
        givn = " ".join(p for p in (before, after) if p and not p.startswith("("))
        return ParsedName(gedcom=" ".join(parts), givn=givn, surn=matched)

    if fallback_surn:
        return ParsedName(gedcom=f"{work} /{fallback_surn}/", givn=work, surn=fallback_surn)
    return ParsedName(gedcom=work, givn=work)


def format_gedcom_name(name: str, surname: str | None = None) -> str:
    """Format a personal name as ``Given /Surname/`` for GEDCOM 5.5.1."""
    return parse_gedcom_name(name, surname).gedcom


# Russian date words, in the form that parse_date reads.
_RUSSIAN_DATES = [(re.compile(rf"(?<!\w)(?:{word})(?!\w)\.?", re.I), text) for word, text in (
    (r"около|ок|приблиз\w*|примерно", "ABT"), (r"расч[её]тн\w*", "CAL"), ("до", "BEF"), ("после", "AFT"),
    ("между", "BET"), ("и", "AND"), ("или", "OR"), ("с", "FROM"), ("по", "TO"), (r"г|гг|год\w*|в", ""),
    (r"янв(?:ар[ья])?", "JAN"), (r"фев(?:рал[ья])?", "FEB"), (r"мар(?:та?)?", "MAR"), (r"апр(?:ел[ья])?", "APR"),
    (r"ма[йя]", "MAY"), (r"июн[ья]?", "JUN"), (r"июл[ья]?", "JUL"), (r"авг(?:уста?)?", "AUG"), (r"сент?(?:ябр[ья])?", "SEP"),
    (r"окт(?:ябр[ья])?", "OCT"), (r"ноя(?:бр[ья])?", "NOV"), (r"дек(?:абр[ья])?", "DEC"))]
_NO_DATE_RE = re.compile(r"\W*(?:date |дата )?(?:unknown|not known|unk|n/?a|none|неизвестн\w*)?\W*", re.I)
_GEDCOM_DAY = r"(?:\d{1,2} )?(?:[A-Z]{3} )?\d{3,4}(?:/\d\d)?"
_VALID_GEDCOM_DATE_RE = re.compile(
    rf"(?:(?:ABT|EST|CAL|BEF|AFT|FROM|TO) )?{_GEDCOM_DAY}|BET {_GEDCOM_DAY} AND {_GEDCOM_DAY}|FROM {_GEDCOM_DAY} TO {_GEDCOM_DAY}"
    r"|@#DJULIAN@ (?:(?:\d{1,2} )?[A-Z]{3} )?\d{3,4}(?:/\d\d)?"
    r"|@#DHEBREW@ (?:(?:\d{1,2} )?[A-Z]{3} )?\d{4}|@#DFRENCH R@ (?:(?:\d{1,2} )?[A-Z]{4} )?\d{1,2}")  # parse_date knows the months.
_DISPLAY_WORDS = (("ABOUT ", "ABT "), ("ESTIMATED ", "EST "), ("CALCULATED ", "CAL "), ("BEFORE ", "BEF "), ("AFTER ", "AFT "),
                  ("BETWEEN ", "BET "), ("INTERPRETED AS ", ""))


def _bounds(value: DateValue | None) -> tuple[date | None, date | None]:
    return (value.earliest, value.latest) if value else (None, None)


def _read_date(raw: str) -> DateValue | None:
    """Read a date in Russian, or two dates with "to" between them.

    A date with a remark is not read. "1942 or later" and "1942 (est.)" are not
    1942, and "1970, Robin born 2001" is partly about somebody else.
    """
    text = _MARKDOWN_BOLD_RE.sub(r"\1", _MARKDOWN_CODE_RE.sub(r"\1", raw))
    text = re.sub(r"(\d{3}0)-?(?:е|х|ые|ых)\b", r"\1s", text)
    for pattern, word in _RUSSIAN_DATES:
        text = pattern.sub(word, text)
    text = " ".join(text.split())
    return parse_date(re.sub(r"^(\d.*?) to (?=.*\d)", r"FROM \1 TO ", text, flags=re.I))


def format_gedcom_date(value: DateValue | None) -> str:
    """Write a date in GEDCOM 5.5.1. It says exactly as much as the original, or it is left out."""
    if value and not any(_bounds(value)):
        value = _read_date(value.raw)
    first, last = _bounds(value)
    if not (first or last):
        return ""

    def day(when: date) -> str:
        return f"{when.day} {_GEDCOM_MONTHS[when.month - 1]} {when.year}"

    text = value.display.upper()
    for word, tag in _DISPLAY_WORDS:
        text = text.replace(word, tag)
    choices = [" ".join(value.raw.upper().split()), text]
    parts = re.fullmatch(r"(?:FROM )?(.+?) (?:TO|OR) (.+)", text)
    if parts:
        choices.append(f"BET {parts[1]} AND {parts[2]}")
    if first and last:
        if (first.month, first.day, last.month, last.day) == (1, 1, 12, 31):
            choices.append(f"BET {first.year} AND {last.year}")
        choices.append(f"BET {day(first)} AND {day(last)}")
    elif last:
        choices.append(f"BEF {day(last + timedelta(days=1))}")
    else:
        choices.append(f"AFT {day(first - timedelta(days=1))}")
    return next((text for text in choices if _VALID_GEDCOM_DATE_RE.fullmatch(text) and _bounds(parse_date(text)) == (first, last)), "")


def _link_allowed(link: ParentLink, min_tier: str) -> bool:
    return _TIER_RANK.get(link.tier, len(TIERS) - 1) <= _TIER_RANK[min_tier]


def _normalize_sex(sex: str | None) -> str:
    ch = (sex or "").strip().upper()[:1]
    return ch if ch in ("M", "F") else ""


def _order_people(tree: Tree, people_ids: Iterable[str]) -> list[str]:
    """Return a deterministic ordering with the tree root first when present."""
    unique = set(people_ids)
    ordered = sorted(unique, key=lambda pid: (0 if pid == tree.root else 1, pid))
    return ordered


def _event_dedupe_key(event: Event) -> tuple[str, str, str, str]:
    return (
        event.kind,
        event.date.raw if event.date else "",
        event.place or "",
        event.detail or "",
    )


class GedcomExporter:
    """Convert a ``treekit.model.Tree`` into GEDCOM 5.5.1 UTF-8 text."""

    def __init__(self, tree: Tree, options: GedcomOptions | None = None) -> None:
        self.tree = tree
        self.options = options or GedcomOptions()
        # Everything but a full export keeps living people out of the words about the dead.
        self._private = self.options.living != "include"
        self._details = self.options.include_details or not self._private
        self._sources = self.options.include_sources and self._details
        # Look for their names in Latin letters too.
        self._living = Living(replace(tree, people={
            pid: replace(p, aliases=[*p.aliases, *map(transliterate_cyrillic, (p.name, *p.aliases))]) if p.living else p
            for pid, p in tree.people.items()}))
        self._selected_ids: list[str] = []
        self._selected_set: set[str] = set()
        self._person_xref: dict[str, str] = {}
        self._source_xref: dict[str, str] = {}
        self._families: list[_FamilyBucket] = []
        self._famc_by_child: dict[str, list[tuple[_FamilyBucket, list[ParentLink]]]] = defaultdict(list)
        self._fams_by_partner: dict[str, list[_FamilyBucket]] = defaultdict(list)
        self._placed: set[int] = set()  # Weddings and the like that a family record holds.
        self._links_filtered = 0
        self._people_excluded = 0
        self._living_masked = 0

    def export(self) -> tuple[str, ExportStats]:
        self._select_people()
        self._build_families()

        writer = GedcomWriter()
        self._write_header(writer)
        for pid in self._selected_ids:
            self._write_individual(writer, self.tree.people[pid])
        for family in self._families:
            self._write_family(writer, family)
        self._write_sources(writer)
        writer.line(0, "TRLR")

        stats = ExportStats(
            people_exported=len(self._selected_ids),
            people_excluded=self._people_excluded,
            living_masked=self._living_masked,
            families_exported=len(self._families),
            sources_exported=len(self._source_xref),
            links_filtered=self._links_filtered,
        )
        return writer.render(), stats

    def _select_people(self) -> None:
        kept: list[str] = []
        for pid, person in self.tree.people.items():
            if self.options.living == "exclude" and person.living:
                self._people_excluded += 1
                continue
            kept.append(pid)
            if person.living and self.options.living in ("hide", "names"):
                self._living_masked += 1

        self._selected_ids = _order_people(self.tree, kept)
        self._selected_set = set(self._selected_ids)
        self._person_xref = {pid: f"I{index}" for index, pid in enumerate(self._selected_ids, 1)}

    def _register_source(self, title: str) -> str | None:
        clean = " ".join((title or "").split())
        if not clean:
            return None
        if clean not in self._source_xref:
            self._source_xref[clean] = f"S{len(self._source_xref) + 1}"
        return self._source_xref[clean]

    def _shown_name(self, person: Person, name: str, alias: bool = False) -> str:
        """A name without contact details or remarks about living people, or nothing."""
        if not self._private:
            return name
        check = self._living.other_name if alias else (
            lambda who, text, check_living: self._living.name(replace(who, name=text), check_living=check_living))
        # A shared maiden name can look like a living relative. The name without brackets may still do.
        for text in (name, _BRACKETS_RE.sub(" ", name)):
            hit = _find_surname_token(text, _split_surname_candidates(person.surname))
            who = replace(person, surname=hit[2] if hit else person.surname)
            shown = check(who, text, check_living=self.options.living != "names")
            latin = transliterate_cyrillic(shown)
            who = replace(who, name=transliterate_cyrillic(who.name), surname=transliterate_cyrillic(who.surname or ""))
            if shown and (latin == shown or check(who, latin, check_living=self.options.living != "names") == latin):
                return shown
        return ""

    def _shown_surname(self, person: Person, shown: str) -> str | None:
        candidates = _split_surname_candidates(person.surname)
        # A surname read from the end of the name went away with the remark that held it.
        if not self._private or not person.surname or (
                _find_surname_token(person.name, candidates) and not _find_surname_token(shown, candidates)):
            return None if self._private else person.surname
        return self._living.name(replace(person, name=person.surname), check_living=False)

    def _checked(self, check, text: str) -> str:
        """A text that names nobody living, in its own letters or in Latin ones."""
        shown = check(text)
        latin = transliterate_cyrillic(shown)
        return shown if latin == shown or check(latin) else ""

    def _known_events(self, person: Person) -> list[Event]:
        """The events this file may hold, by the same rule as the family page."""
        if not self._private:
            return person.events
        return [event for event in own_events(self.tree, person) if self._details or event.kind in PLAIN_EVENTS]

    def _is_masked(self, person: Person) -> bool:
        return person.living and self.options.living in ("hide", "names")

    def _assign_partner(self, bucket: _FamilyBucket, pid: str, role: str = "") -> None:
        if pid in bucket.partner_ids:
            if role == "father" and bucket.wife == pid:
                if not bucket.husb:
                    bucket.husb, bucket.wife = pid, None
                elif _normalize_sex(self.tree.people[bucket.husb].sex) != "M":
                    bucket.husb, bucket.wife = bucket.wife, bucket.husb
            elif role == "mother" and bucket.husb == pid:
                if not bucket.wife:
                    bucket.wife, bucket.husb = pid, None
                elif _normalize_sex(self.tree.people[bucket.wife].sex) != "F":
                    bucket.husb, bucket.wife = bucket.wife, bucket.husb
            elif pid in bucket.extra_parents:
                if role == "father" and not bucket.husb:
                    bucket.extra_parents.remove(pid)
                    bucket.husb = pid
                elif role == "mother" and not bucket.wife:
                    bucket.extra_parents.remove(pid)
                    bucket.wife = pid
            return
        person = self.tree.people[pid]
        sex = _normalize_sex(person.sex)
        if role == "father" or (not role and sex == "M"):
            if not bucket.husb:
                bucket.husb = pid
                return
        if role == "mother" or (not role and sex == "F"):
            if not bucket.wife:
                bucket.wife = pid
                return
        if not bucket.husb:
            bucket.husb = pid
        elif not bucket.wife:
            bucket.wife = pid
        else:
            bucket.extra_parents.append(pid)

    def _build_families(self) -> None:
        buckets_by_key: dict[tuple[str, ...], _FamilyBucket] = {}

        def get_bucket(partner_ids: Iterable[str], roles: dict[str, str] | None = None) -> _FamilyBucket:
            key = tuple(sorted(set(partner_ids)))
            if key not in buckets_by_key:
                bucket = _FamilyBucket(id=f"F{len(buckets_by_key) + 1}")
                buckets_by_key[key] = bucket
                role_map = roles or {}
                # Assign explicit father/mother roles first so unknown-sex parents land in the right slot.
                ordered_partners = sorted(key, key=lambda pid: (0 if role_map.get(pid) in ("father", "mother") else 1, pid))
                for pid in ordered_partners:
                    self._assign_partner(bucket, pid, role_map.get(pid, ""))
                    self._fams_by_partner[pid].append(bucket)
            elif roles:
                bucket = buckets_by_key[key]
                for pid, role in roles.items():
                    if pid in bucket.partner_ids:
                        self._assign_partner(bucket, pid, role)
            return buckets_by_key[key]

        # 1. Group children under their qualifying parent links.
        for child_id in self._selected_ids:
            child = self.tree.people[child_id]
            kept_links: list[ParentLink] = []
            for link in child.parents:
                if link.parent not in self._selected_set:
                    continue
                if not _link_allowed(link, self.options.min_tier):
                    self._links_filtered += 1
                    continue
                kept_links.append(link)
            if not kept_links:
                continue

            # Keep birth/unknown parents together; split adoptive/foster/step parents into separate FAM records.
            grouped: dict[str, list[ParentLink]] = defaultdict(list)
            for link in kept_links:
                group_key = "primary" if link.kind in ("birth", "unknown") else link.kind
                grouped[group_key].append(link)

            for links in grouped.values():
                grades = {(link.tier, link.known) for link in links}
                link_groups = [[link] for link in links] if len(grades) > 1 else [links]
                for link_group in link_groups:
                    roles = {link.parent: link.role for link in link_group if link.role in ("father", "mother")}
                    bucket = get_bucket((link.parent for link in link_group), roles=roles)
                    if child_id not in bucket.children:
                        bucket.children.append(child_id)
                    bucket.child_links[child_id] = link_group
                    self._famc_by_child[child_id].append((bucket, link_group))

        # 2. Ensure childless married couples also receive a FAM record.
        for pid in self._selected_ids:
            person = self.tree.people[pid]
            for spouse_id in person.spouses:
                if spouse_id not in self._selected_set or spouse_id == pid:
                    continue
                if pid < spouse_id:
                    get_bucket((pid, spouse_id))

        # 3. Attach shared couple events (e.g., marriage, divorce) once per family.
        for bucket in buckets_by_key.values():
            partners = bucket.partner_ids
            if len(partners) < 2:
                continue
            if self.options.living in ("hide", "names") and any(
                pid in self.tree.people and self._is_masked(self.tree.people[pid])
                for pid in partners
            ):
                continue
            seen_events: set[tuple[str, str, str, str]] = set()
            for pid in partners:
                person = self.tree.people[pid]
                if self._is_masked(person):
                    continue
                for event in self._known_events(person):
                    if event.kind not in COUPLE_EVENTS:
                        continue
                    # An empty place is a partner nobody named, so it is not this couple.
                    # With two spouses and no name beside the wedding, nobody can say whose it was.
                    # The other parents of a child are not part of the couple either.
                    couple = event.people or ([pid, *person.spouses] if len(person.spouses) == 1 else [])
                    if set(couple) != set(partners):
                        continue
                    self._placed.add(id(event))
                    key = _event_dedupe_key(event)
                    if key not in seen_events:
                        seen_events.add(key)
                        bucket.events.append(event)

        self._families = list(buckets_by_key.values())

    def _write_header(self, writer: GedcomWriter) -> None:
        today = date.today()
        ged_date = f"{today.day} {_GEDCOM_MONTHS[today.month - 1]} {today.year}"
        writer.line(0, "HEAD")
        writer.line(1, "SOUR", self.options.source_name)
        writer.line(2, "NAME", self.options.source_name)
        writer.line(1, "DATE", ged_date)
        writer.line(1, "GEDC")
        writer.line(2, "VERS", "5.5.1")
        writer.line(2, "FORM", "LINEAGE-LINKED")
        writer.line(1, "CHAR", "UTF-8")
        writer.line(1, "SUBM", "@SUBM1@")
        writer.line(0, "SUBM", xref="SUBM1")
        writer.line(1, "NAME", self.options.source_name)

    def _write_event(self, writer: GedcomWriter, event: Event, *, level: int = 1, loose: bool = False) -> None:
        tag = "EVEN" if loose else _EVENT_TO_TAG.get(event.kind, "EVEN")
        detail = _clean_place((event.detail or "").strip()) if self._details else ""
        when = format_gedcom_date(event.date)
        if event.date and not when and not self._private and not _NO_DATE_RE.fullmatch(event.date.raw):
            when = " ".join(event.date.raw.split())  # A date in words stands in brackets.
            when = when if re.fullmatch(r"\([^()]*\)", when) else f"({when})"
        place = _clean_place(event.place or "")
        if self._private:
            place = self._checked(self._living.place, place)
            if detail:
                detail = self._checked(self._living.clean, detail)
                if not (detail or when or place):
                    return
        # "1 DEAT" alone says nothing. "1 DEAT Y" says that it happened.
        writer.text(level, tag, detail or ("Y" if tag == "DEAT" and not (when or place) else ""))
        if loose:
            writer.line(level + 1, "TYPE", event.kind)
        elif event.kind == "event" and detail:
            writer.text(level + 1, "TYPE", detail)
        if when:
            writer.text(level + 1, "DATE", when, escape=False)
        if place:
            writer.text(level + 1, "PLAC", place)
        if self._sources:
            seen_src: set[str] = set()
            for src in event.sources:
                if self._private:
                    src = self._checked(self._living.clean, src)
                    if not src:
                        continue
                sx = self._register_source(src)
                if sx and sx not in seen_src:
                    seen_src.add(sx)
                    writer.line(level + 1, "SOUR", f"@{sx}@")
        if self.options.include_notes and event.note:
            note = self._checked(self._living.clean, event.note) if self._private else event.note
            if note:
                writer.text(level + 1, "NOTE", note)

    def _write_individual(self, writer: GedcomWriter, person: Person) -> None:
        writer.line(0, "INDI", xref=self._person_xref[person.id])
        masked = self._is_masked(person)

        if masked and self.options.living == "hide":
            writer.line(1, "NAME", "Living")
        elif masked and self.options.living == "names":
            safe_name = self._shown_name(person, person.name)
            if safe_name and safe_name != "Living":
                writer.text(1, "NAME", format_gedcom_name(safe_name, self._shown_surname(person, safe_name)), escape=False)
            else:
                writer.line(1, "NAME", "Living")
        else:
            shown = self._shown_name(person, person.name)
            surname = self._shown_surname(person, shown)
            parsed = parse_gedcom_name(shown, surname)
            writer.text(1, "NAME", parsed.gedcom, escape=False)
            if parsed.givn:
                writer.text(2, "GIVN", parsed.givn, escape=False)
            if parsed.surn:
                writer.text(2, "SURN", parsed.surn, escape=False)
            if parsed.marnm:
                writer.text(2, "_MARNM", parsed.marnm, escape=False)
            seen_names = {parsed.gedcom.casefold()}

            for alias in person.aliases:
                if alias != person.name and (alias := self._shown_name(person, alias, alias=True)):
                    alias_surname = surname
                    if alias_surname and bool(_CYRILLIC_RE.search(alias)) != bool(_CYRILLIC_RE.search(alias_surname)):
                        alias_surname = None
                    alias_parsed = parse_gedcom_name(alias, alias_surname)
                    # A nickname gets the surname here. Together they can be the name of a living relative.
                    written = " ".join(alias_parsed.gedcom.replace("/", " ").split())
                    if self._shown_name(person, written, alias=True) != written:
                        continue
                    key = alias_parsed.gedcom.casefold()
                    if key in seen_names:
                        continue
                    seen_names.add(key)
                    writer.text(1, "NAME", alias_parsed.gedcom, escape=False)
                    writer.line(2, "TYPE", "aka")
                    if alias_parsed.givn:
                        writer.text(2, "GIVN", alias_parsed.givn, escape=False)
                    if alias_parsed.surn:
                        writer.text(2, "SURN", alias_parsed.surn, escape=False)
                    if alias_parsed.marnm:
                        writer.text(2, "_MARNM", alias_parsed.marnm, escape=False)

            if self.options.transliterate and _CYRILLIC_RE.search(parsed.gedcom):
                lat_gedcom = transliterate_cyrillic(parsed.gedcom)
                if lat_gedcom.casefold() not in seen_names:
                    seen_names.add(lat_gedcom.casefold())
                    writer.text(1, "NAME", lat_gedcom, escape=False)
                    writer.line(2, "TYPE", "aka")
                    if parsed.givn:
                        writer.text(2, "GIVN", transliterate_cyrillic(parsed.givn), escape=False)
                    if parsed.surn:
                        writer.text(2, "SURN", transliterate_cyrillic(parsed.surn), escape=False)
                    if parsed.marnm:
                        writer.text(2, "_MARNM", transliterate_cyrillic(parsed.marnm), escape=False)

        sex = _normalize_sex(person.sex)
        if sex and not (masked and self.options.living == "hide"):
            writer.line(1, "SEX", sex)

        if not masked:
            for event in self._known_events(person):
                loose = event.kind in COUPLE_EVENTS
                if not (loose and id(event) in self._placed):
                    self._write_event(writer, event, level=1, loose=loose)

            if self._sources:
                for src in person.sources:
                    if self._private:
                        src = self._checked(self._living.clean, src)
                        if not src:
                            continue
                    sx = self._register_source(src)
                    if sx:
                        writer.line(1, "SOUR", f"@{sx}@")

            if self.options.include_notes:
                for note in person.notes:
                    if note.strip():
                        text = self._checked(self._living.clean, note.strip()) if self._private else note.strip()
                        if text:
                            writer.text(1, "NOTE", text)

        for bucket in self._fams_by_partner.get(person.id, ()):
            writer.line(1, "FAMS", f"@{bucket.id}@")

        # An adoption or a source belongs to the child and to both parents. The grade may stay.
        shared = self._private and (person.living or any_living(self.tree, (link.parent for link in person.parents)))
        for bucket, links in self._famc_by_child.get(person.id, ()):
            writer.line(1, "FAMC", f"@{bucket.id}@")
            pedi = next((_PEDIGREE_TAGS[link.kind] for link in links if link.kind in _PEDIGREE_TAGS), "")
            if pedi and pedi != "birth" and not shared:
                writer.line(2, "PEDI", pedi)
            # A step that is only taken as known has no proof, so it gets no grade.
            if self.options.mark_unproven and not links[0].known:
                strongest = min(_TIER_RANK.get(link.tier, len(TIERS) - 1) for link in links)
                tier_name = TIERS[strongest]
                if tier_name == "strong_signal":
                    writer.line(2, "STAT", "proven")
                elif tier_name == "speculative":
                    writer.line(2, "STAT", "challenged")
                if tier_name != "strong_signal":
                    label = tier_name.replace("_signal", "").replace("_", " ")
                    writer.text(2, "NOTE", f"Evidence tier: {label}.")
            if self._sources and not shared:
                seen_src: set[str] = set()
                for link in links:
                    for src in link.sources:
                        if self._private:
                            src = self._checked(self._living.clean, src)
                            if not src:
                                continue
                        if src not in seen_src:
                            seen_src.add(src)
                            sx = self._register_source(src)
                            if sx:
                                writer.line(2, "SOUR", f"@{sx}@")

    def _write_family(self, writer: GedcomWriter, bucket: _FamilyBucket) -> None:
        writer.line(0, "FAM", xref=bucket.id)
        if bucket.husb:
            writer.line(1, "HUSB", f"@{self._person_xref[bucket.husb]}@")
        if bucket.wife:
            writer.line(1, "WIFE", f"@{self._person_xref[bucket.wife]}@")
        for pid in bucket.extra_parents:
            sex = _normalize_sex(self.tree.people[pid].sex)
            tag = "WIFE" if sex == "F" else "HUSB"
            writer.line(1, tag, f"@{self._person_xref[pid]}@")
        for cid in bucket.children:
            writer.line(1, "CHIL", f"@{self._person_xref[cid]}@")
        for event in bucket.events:
            self._write_event(writer, event, level=1)

    def _write_sources(self, writer: GedcomWriter) -> None:
        for title, xref in self._source_xref.items():
            writer.line(0, "SOUR", xref=xref)
            writer.text(1, "TITL", title)


def export_gedcom(tree: Tree, options: GedcomOptions | None = None) -> tuple[str, ExportStats]:
    """Export ``tree`` to GEDCOM 5.5.1 UTF-8 and return ``(gedcom_text, stats)``."""
    return GedcomExporter(tree, options).export()


def render(tree: Tree, options: GedcomOptions | None = None) -> str:
    """Export ``tree`` to GEDCOM 5.5.1 UTF-8 text."""
    text, _ = export_gedcom(tree, options)
    return text
