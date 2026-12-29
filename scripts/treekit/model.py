"""Load a GEDCOM export or a folder of Markdown person notes, offline.

A step is strong for FAMC STAT proven. Challenged steps are speculative,
and disproven steps are reported and left out. Otherwise use the best
citation on the child's birth, baptism, FAMC or the family itself. QUAY 3
is strong, 2 or ungraded is moderate, 0 or 1 is speculative. A citation on
the family is moderate at best, because it may be a marriage entry that names
no children. A birth record says nothing about foster or step parents. It counts
for adoptive parents only if the file ties it to that family, and never beside
a birth parent there. An online tree or GEDCOM alone is
speculative at best. No citation means unsourced.
A vault's Parent Links table grades individual steps. Parents missing from
the table use the source on their own row, never a grade for the person.

Family programs leave out the records of living people when they export. A
missing record for the starting person or their parents therefore says
nothing, and the step is taken as known. Everybody else needs a record.

Many programs never rate a source. In a file without any ratings a step
passes when it has a source, and the report says so instead of "proved".
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from heapq import heapify, heappop, heappush
from itertools import takewhile
from pathlib import Path
from urllib.parse import unquote

from .dates import DateValue, parse_date

TIERS = ("strong_signal", "moderate_signal", "speculative", "unsourced")
NO_RECORD = "No record is attached to this step."
ELSEWHERE = "This person has sources, but none is attached to the birth or the family link."
UNRATED = "A source is attached, but nobody has rated it. Check that it names the parent."
UNRATED_ROW = "The parent row cites a record without grading this step."
FAMILY = "A source is attached to the family as a whole. Check that it names this child."


@dataclass
class Event:
    kind: str
    date: DateValue | None = None
    place: str | None = None
    sources: list[str] = field(default_factory=list)
    note: str | None = None
    detail: str | None = None
    people: list[str] = field(default_factory=list)  # Who shares it, if a family record holds it.


@dataclass
class ParentLink:
    child: str
    parent: str
    role: str = "parent"
    kind: str = "unknown"
    tier: str = "unsourced"
    sources: list[str] = field(default_factory=list)
    settle: str | None = None
    reason: str = NO_RECORD
    known: bool = False


@dataclass
class Person:
    id: str
    name: str
    surname: str | None = None
    sex: str | None = None
    events: list[Event] = field(default_factory=list)
    parents: list[ParentLink] = field(default_factory=list)
    spouses: list[str] = field(default_factory=list)
    children: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    living: bool = False
    living_reason: str = ""
    contacts: set[str] = field(default_factory=set)
    life_status: str = "unknown"
    aliases: list[str] = field(default_factory=list)

    def first(self, kind: str) -> Event | None:
        return next((event for event in self.events if event.kind == kind), None)

    @property
    def birth(self):
        return self.first("birth")

    @property
    def death(self):
        return self.first("death")

    @property
    def burial(self):
        return self.first("burial")

    @property
    def marriages(self):
        return [event for event in self.events if event.kind == "marriage"]

    @property
    def years(self) -> str:
        born, died = (e.date.short if e and e.date else "" for e in (self.birth, self.death))
        if born and died:
            return f"{born} to {died}"
        if born:
            return f"born {born}"
        return f"died {died}" if died else ""


@dataclass
class Tree:
    people: dict[str, Person]
    root: str = ""
    root_reason: str = ""
    source_path: str = ""
    warnings: list[str] = field(default_factory=list)
    rejected: list[tuple[str, str]] = field(default_factory=list)
    skipped_lines: int = 0
    rated: bool = True

    @property
    def passing(self) -> int:
        """The weakest tier that still counts as support for a step."""
        return 0 if self.rated else 1


def relationship(generation: int, sex: str | None) -> str:
    """The word a family uses for an ancestor. The start of the tree is generation 1."""
    sex = (sex or "").upper()[:1]
    if generation <= 1:
        return "start of this tree"
    if generation == 2:
        return {"F": "mother", "M": "father"}.get(sex, "parent")
    grand = {"F": "grandmother", "M": "grandfather"}.get(sex, "grandparent")
    greats = generation - 3
    return "great-" * greats + grand if greats <= 2 else f"{greats} times great-{grand}"


def normalize(text: str) -> str:
    """Compare names across case, accents, punctuation and file naming styles."""
    text = unicodedata.normalize("NFKD", text.casefold())
    return " ".join(re.findall(r"[^\W_]+", "".join(c for c in text if not unicodedata.combining(c))))


def _preference(link: ParentLink):
    kinds = ("birth", "unknown")
    return kinds.index(link.kind) if link.kind in kinds else len(kinds), TIERS.index(link.tier)


def _connect(tree: Tree, link: ParentLink):
    child, parent = tree.people[link.child], tree.people[link.parent]
    old = next((old for old in child.parents if old.parent == link.parent), None)
    if old:
        # The same mother can appear in a birth family and again beside a stepfather.
        if _preference(link) < _preference(old):
            child.parents[child.parents.index(old)] = link
    else:
        child.parents.append(link)
        parent.children.append(child.id)
        if not parent.sex:
            parent.sex = {"father": "M", "mother": "F"}.get(link.role)


def _marry(a: Person, b: Person):
    if a.id != b.id and b.id not in a.spouses:
        a.spouses.append(b.id)
        b.spouses.append(a.id)


def _choose_root(tree: Tree, who: str | None):
    if who is not None:
        key = who.strip().strip("@")
        if key in tree.people:
            tree.root = key
        else:
            wanted = normalize(who)
            matches = [p for p in tree.people.values() if wanted and normalize(p.name) == wanted]
            if not matches:
                raise ValueError("I could not find that person. Try --root with their exact name or ID.")
            if len(matches) > 1:
                choices = ", ".join(f"{p.name} ({p.id})" for p in matches)
                raise ValueError(f"More than one person has that name. Use --root with one ID from {choices}.")
            tree.root = matches[0].id
        tree.root_reason = "the person you selected"
    elif not tree.root:
        for person in tree.people.values():
            if person.parents and not person.children:
                tree.root = person.id
                tree.root_reason = "the first person with parents and no children listed"
                break
        else:
            tree.root = next(iter(tree.people))
            tree.root_reason = "the first person in the file"


_YEAR = 365.2425


def _latest_births(tree: Tree) -> tuple[dict[str, float], set[str]]:
    """The last day each person can have been born, and who has a birth date of their own.

    Without a birth date, use the other dates and the family. A parent is at least
    12 years older than a child. A mother is at most 60 and a father at most 80 at
    a birth. A couple is at most 50 years apart. Each limit is generous, so the
    result leans toward calling somebody living.
    """
    latest, own = {}, set()
    for p in tree.people.values():
        births = [e.date.latest for e in p.events if e.kind == "birth" and e.date
                  and (e.date.earliest or e.date.latest or re.search(r"\d", e.date.raw))]
        others = [e.date.latest.toordinal() - (12 * _YEAR if e.kind == "marriage" else 0)
                  for e in p.events if e.kind != "birth" and e.date and e.date.latest]
        if births and all(births):
            latest[p.id] = max(births).toordinal()
            own.add(p.id)
        elif others:
            latest[p.id] = min(others)

    # People in a loop of parents, or below one, tell us nothing about each other.
    waiting = {pid: {link.parent for link in p.parents} for pid, p in tree.people.items()}
    below = defaultdict(list)
    for p in tree.people.values():
        for link in p.parents:
            below[link.parent].append((p.id, link))
    ready = [pid for pid, parents in waiting.items() if not parents]
    sound = set()
    while ready:
        pid = ready.pop()
        sound.add(pid)
        for child, _ in below[pid]:
            waiting[child].discard(pid)
            if not waiting[child] and child not in sound:
                ready.append(child)

    queue = [(day, pid) for pid, day in latest.items()]

    def limit(pid, day):
        day = max(day, 1)
        if pid not in own and day < latest.get(pid, float("inf")):
            latest[pid] = day
            heappush(queue, (day, pid))

    def related(child, link):
        return child in sound and link.parent in sound

    for p in tree.people.values():
        ends = [e.date.latest.toordinal() for e in p.events
                if e.kind in _ENDINGS.values() and e.date and e.date.latest]
        if ends:
            for spouse in p.spouses:
                limit(spouse, min(ends))
            for child, link in below[p.id]:
                if link.kind in ("birth", "unknown"):
                    limit(child, min(ends) + (0 if link.role == "mother" else _YEAR))
    heapify(queue)
    while queue:
        day, pid = heappop(queue)
        if day > latest[pid]:
            continue
        person = tree.people[pid]
        for link in person.parents:
            if link.kind in ("birth", "unknown") and related(pid, link):
                limit(link.parent, day - 12 * _YEAR)
        for child, link in below[pid]:
            if link.kind in ("birth", "unknown") and related(child, link):
                limit(child, day + (60 if link.role == "mother" else 80) * _YEAR)
        for spouse in person.spouses:
            limit(spouse, day + 50 * _YEAR)
    return latest, own


def _living(tree: Tree):
    """Anybody without a recorded death may be living, unless born at least 110 years ago."""
    today = date.today()
    cutoff = today.replace(year=today.year - 110, day=min(today.day, 28)).toordinal()
    lately = cutoff + 80 * _YEAR
    latest, own = _latest_births(tree)
    for p in tree.people.values():
        day = latest.get(p.id)
        later = any(e.kind == "birth" and e.date and e.date.earliest and e.date.earliest.toordinal() > cutoff
                    for e in p.events)
        # Something that happened in the last 30 years outweighs an age taken from relatives.
        active = p.id not in own and any(e.date and e.date.earliest and e.date.earliest.toordinal() > lately
                                         for e in p.events)
        if p.life_status in {"living", "deceased"}:
            p.living = p.life_status == "living"
            p.living_reason = f"The file says {p.life_status}."
        elif any(p.first(kind) for kind in _ENDINGS.values()):
            p.living_reason = "A death, burial or cremation is recorded."
        elif day is not None and day <= cutoff and not later and not active:
            p.living_reason = ("They were born at least 110 years ago." if p.id in own
                               else "Other dates place their birth at least 110 years ago.")
        else:
            p.living = True
            p.living_reason = ("They could be under 110." if day is not None
                               else "Nothing in the file shows when they lived.")


def _known(tree: Tree):
    """Accept the first steps from living people when the file has no proof for them."""
    root = tree.people[tree.root]
    if not root.living:
        return
    for person in [root] + [tree.people[link.parent] for link in root.parents]:
        for link in person.parents:
            if person.living and link.reason in (NO_RECORD, ELSEWHERE, UNRATED, UNRATED_ROW, FAMILY):
                link.known, link.tier = True, TIERS[0]
                link.reason = "Taken as known, because this person may be living. A birth certificate settles it."


# GEDCOM records. Keep nesting explicit so a broken line never changes a
# grandparent's record into part of the previous person's record.
@dataclass
class _Record:
    tag: str
    value: str = ""
    key: str = ""
    items: list[_Record] = field(default_factory=list)

    def all(self, tag):
        return [item for item in self.items if item.tag == tag]

    def get(self, tag):
        return next((item for item in self.items if item.tag == tag), None)

    def text(self, tag):
        item = self.get(tag)
        return item.value.strip() if item else ""


def _decode(data: bytes, tree: Tree) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    if data[:2] in (b"\x30\x00", b"\x00\x30"):
        return data.decode("utf-16-le" if data[0] else "utf-16-be", errors="replace")
    if re.search(rb"(?im)^\s*1\s+CHAR\s+ANSEL\b", data):
        tree.warnings.append("This file uses ANSEL. Some letters may look wrong. Export it as UTF-8 if you can.")
        return data.decode("cp1252", errors="replace")
    if re.search(rb"(?im)^\s*1\s+CHAR\s+(?:ANSI|CP1252|WINDOWS-1252)\b", data):
        return data.decode("cp1252", errors="replace")
    text = data.decode("utf-8-sig", errors="replace")
    # Broken letters in a UTF-8 file must not garble every other name. In another
    # encoding hardly any accented letter happens to be valid UTF-8.
    if "\ufffd" in text and not any("\x7f" < char != "\ufffd" for char in text):
        return data.decode("cp1252", errors="replace")
    return text


_LINE = re.compile(r"(\d{1,2})\s+(?:@([^@\s]+)@\s+)?([A-Za-z0-9_]+)(?:\s(.*))?$")
_POINTER = re.compile(r"@([^@\s]+)@")


def _records(text, tree, references):
    stack, damaged = [], 0
    for line in text.splitlines():
        if not line.strip():
            continue
        m = _LINE.fullmatch(line.lstrip())
        if not m or "\0" in line:
            tree.skipped_lines += 1
            continue
        damaged += "\ufffd" in line
        level, key, tag, value = int(m[1]), m[2] or "", m[3].upper(), (m[4] or "").replace("@@", "@")
        if level > len(stack):
            tree.skipped_lines += 1
            continue
        del stack[level:]
        if not level:
            if tag in ("INDI", "FAM", "SOUR") and not key:
                tree.skipped_lines += 1
                continue
            node = _Record(tag, value, key)
            yield node
        elif tag in ("CONC", "CONT"):
            stack[-1].value += ("\n" if tag == "CONT" else "") + value
            continue
        else:
            node = _Record(tag, value, key)
            stack[-1].items.append(node)
            if tag == "SOUR" and (ref := _POINTER.fullmatch(value.strip())):
                references.add(ref[1])
            elif tag == "QUAY" and value.strip():
                tree.rated = True
        stack.append(node)
    if damaged:
        tree.warnings.append(f"Some letters could not be read on {damaged} {'line' if damaged == 1 else 'lines'}. "
                             "Names there may look wrong.")


def _id(value):
    return value.strip().strip("@")


def _resolve(value, titles):
    ref = _POINTER.fullmatch(value.strip())
    if ref:
        return titles.get(ref[1], "")
    return value.strip()


_EVENT_TAGS = {
    "BIRT": "birth", "DEAT": "death", "BURI": "burial", "CREM": "cremation",
    "BAPM": "baptism", "CHR": "christening", "CHRA": "christening",
    "MARR": "marriage", "DIV": "divorce", "EMIG": "emigration", "IMMI": "immigration",
    "NATU": "naturalization", "OCCU": "occupation", "RESI": "residence", "CENS": "census",
    "EDUC": "education", "RELI": "religion", "WILL": "will", "PROB": "probate",
    "ADOP": "adoption", "EVEN": "event", "GRAD": "graduation", "RETI": "retirement",
    "MILIT": "military", "_MILT": "military", "BARM": "bar mitzvah", "CONF": "confirmation",
    "BASM": "bat mitzvah", "BLES": "blessing", "FCOM": "first communion", "ORDN": "ordination",
    "ENGA": "engagement", "MARB": "marriage banns", "MARC": "marriage contract",
    "MARL": "marriage licence", "MARS": "marriage settlement", "ANUL": "annulment",
    "DIVF": "divorce filing", "PROP": "property record", "FACT": "recorded fact",
}
# These belong to both partners. Anything else a family record holds, such as a census, belongs to the children too.
COUPLE_EVENTS = {
    "marriage", "divorce", "engagement", "marriage banns", "marriage contract",
    "marriage licence", "marriage settlement", "annulment", "divorce filing",
}
_ENDINGS = {tag: _EVENT_TAGS[tag] for tag in ("DEAT", "BURI", "CREM")}
_CONTACT_TAGS = {"ADDR": "address", "ADR1": "address", "ADR2": "address", "ADR3": "address",
                 "PHON": "phone", "PHONE": "phone", "EMAIL": "email", "EMAI": "email"}


def _contacts(record):
    kinds = set()
    pending = [record]
    while pending:
        current = pending.pop()
        tag = current.tag.lstrip("_")
        if tag in _CONTACT_TAGS and (current.value or current.items):
            kinds.add(_CONTACT_TAGS[tag])
        pending.extend(current.items)
    return kinds


def _sources(record, titles):
    return [name for item in record.all("SOUR") if (name := _resolve(item.value, titles))]


_ALIVE = re.compile(r"\b(?:living|alive|still with us)\b", re.I)
# People die in an assisted living center, so a place counts only if it says nothing else.
_ALIVE_PLACE = re.compile(r"\W*(?:(?:is|still|currently|now) )*(?:living|alive)\W*", re.I)
# "Not deceased", "Deceased: No", "no, asked in 2024" and "dead?" are no evidence of a death.
_DOUBT = re.compile(r"\b(?:not|never|no|\w+n['\u2019]t|if|whether|may|might)\s+(?:(?:known to be|yet|been|be|he|she|they|is|are|was|has|"
                    r"have|actually|really|currently)\s+){0,3}(?:dead|deceased|died|death|passed|buried|gone)\b"
                    r"|(?:(?:^|\b(?:dead|deceased|died|death|buried)\b)\W*|[:=?/][^\w:=?/]*)(?:no|n|never|false|not yet)\W*(?:$|[,;.()])"
                    r"|\b(?:dead|deceased|died|death)\W+(?:(?:is|was) )?(?:un|not )(?:confirmed|verified|proven|certain|sure)\b"
                    r"|\b(?:unconfirmed|unverified|rumou?red|alleged) (?:to be |to have |report of )?(?:dead|deceased|died|death)\b"
                    r"|^(?=\D*[^\W\d_])\D*\?[^\w?]*$", re.I)
_DEAD = re.compile(r"\b(?:dead|deceased|died|stillborn|infant|infancy|child|childhood|young|yes|y|true)\b", re.I)
# A text that begins with a date, although no program would write it that way.
_WHEN = re.compile(r"\W*(?:(?:in|on|about|around|approx|approximately|early|mid|late|spring|summer|"
                   r"autumn|fall|winter|before|after|between|circa|ca|c)\W+)*"
                   r"(?:0?[1-9]|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\W+\d)", re.I)
_BLANK = re.compile(r"[\W_0]*|n|n/?a|na|unk|unknown|not known|none|nil|null|private|tbd|todo|present|false"
                    r"|(?:no|not|never)\b.*", re.I)


def _fate(entries: list[str], place: str = "", backed: bool = False) -> str:
    """Read a death, burial or cremation entry. Some files write "Living" there, or nothing at all."""
    if any(_DOUBT.search(entry) for entry in entries):
        return ""
    words = " ".join(entries)
    if _ALIVE.search(words) or _ALIVE_PLACE.fullmatch(place):
        return "" if re.search(r"[1-9]", words) else "living"
    backed = backed or not _BLANK.fullmatch(place) or _DEAD.search(words) or any(map(_WHEN.match, entries))
    return "deceased" if backed or _old_year(words) else ""


def _old_year(words: str) -> bool:
    """A year in other words counts as a death only if it is long ago, because "asked in 2024" is none."""
    found = parse_date(words)
    return bool(found and (found.earliest or found.latest)) or any(
        int(year) < date.today().year - 30 for year in re.findall(r"\b1\d{3}\b|\b20\d\d\b", words))


def _ending(item) -> str:
    value = item.value.strip()
    backed = not _BLANK.fullmatch(value) or re.search(r"[1-9]", item.text("AGE")) or _DEAD.search(item.text("AGE"))
    backed = backed or any(not _BLANK.fullmatch(item.text(tag)) for tag in ("SOUR", "CAUS"))
    return _fate([value, item.text("DATE")], item.text("PLAC"), bool(backed))


def _events(record, titles, notes):
    for item in record.items:
        if item.tag not in _EVENT_TAGS or item.value.upper() == "N":
            continue
        if item.tag in _ENDINGS and _ending(item) != "deceased":
            continue
        detail = "" if item.value.upper() == "Y" else item.value.strip()
        kind, people = _EVENT_TAGS[item.tag], []
        if item.tag in ("EVEN", "FACT"):
            if (called := item.text("TYPE").strip().casefold()) in COUPLE_EVENTS:
                # A wedding outside a family record. It does not say with whom.
                kind, people = called, [record.key, ""]
            else:
                detail = ", ".join(filter(None, [item.text("TYPE"), detail]))
        note = "\n".join(filter(None, (_resolve(n.value, notes) for n in item.all("NOTE"))))
        yield Event(kind, parse_date(item.text("DATE")), item.text("PLAC") or None,
                    _sources(item, titles), note or None, detail or None, people)


_ALSO_CALLED = ("NICK", "_AKA", "_AKAN")
_MARRIED_NAME = ("_MARNM", "_MARNAME", "_MARN")


def _other_name(person: Person, value: str, surname: bool = False):
    """Keep every name somebody goes by, so that a shared page can leave out all of them."""
    value = " ".join(value.replace("/", " ").split())
    if value and surname and " " not in value:
        value = f"{person.name.split()[0]} {value}"
    if value and value not in (person.name, *person.aliases):
        person.aliases.append(value)


def _individual(record, titles, notes):
    name = record.get("NAME") or _Record("NAME")
    parts = name.value.split("/")
    surname = name.text("SURN") or (parts[1].strip() if len(parts) > 1 else "")
    label = " ".join(" ".join(parts).split()) or (name.text("GIVN") + " " + surname).strip()
    if not surname and len(parts) == 1 and len(label.split()) > 1:
        surname = label.split()[-1]
    if surname.casefold() in ("unknown", "unk", "?", "n.n.", "nn"):
        surname = ""
    person = Person(record.key, label or "Name unknown", surname or None, record.text("SEX") or None)
    for item in record.all("NAME"):
        _other_name(person, item.value, item.value.strip().startswith("/"))
    for item in [record, *record.all("NAME")]:
        for tag in _ALSO_CALLED + _MARRIED_NAME:
            for found in item.all(tag):
                _other_name(person, found.value, tag in _MARRIED_NAME)
    person.events = list(_events(record, titles, notes))
    person.notes = [text for n in record.all("NOTE") if (text := _resolve(n.value, notes))]
    person.sources = _sources(record, titles)
    person.contacts = _contacts(record)
    fates = {_ending(item) for item in record.items if item.tag in _ENDINGS}
    # Some programs only replace a living person's first name.
    hidden = parts[0].strip().casefold() in ("living", "private")
    if "living" in fates or (hidden and "deceased" not in fates):
        person.life_status = "living"
    return person


_TREE_SOURCE = re.compile(
    r"\b(?:ancestry(?:\.com)? (?:family |member )?trees?|(?:public|private) member trees?|"
    r"geni(?:\.com)?|myheritage(?:\.com)? (?:family |member )?trees?|wikitree|"
    r"family\s?search (?:family )?trees?|gedcom|oneworldtree|worldconnect|"
    r"ancestral file|pedigree resource file|"
    r"(?:online|family|member|community|user submitted) trees?|trees? on (?:ancestry|myheritage))\b", re.I)
_REASONS = {
    "3": "A source is attached, and this file gives it the top rating (3 of 3).",
    "2": "A source is attached, but this file rates it 2 of 3. Check that it names the parent.",
    "1": "The best source is rated weak in this file (1 of 3).",
    "0": "The best source is rated unreliable in this file (0 of 3).",
    "": UNRATED,
}


def _grade(link: ParentLink, records: list[_Record], family: _Record, status: str, titles: dict[str, str]):
    best = len(TIERS)
    for record in [*records, family]:
        for source in record.all("SOUR"):
            title = _resolve(source.value, titles)
            if not title:
                continue
            if title not in link.sources:
                link.sources.append(title)
            quality = source.text("QUAY")
            if _TREE_SOURCE.search(" ".join(title.split())):
                rank, reason = 2, "The source is another family tree, which may repeat a mistake."
            else:
                rank = {"3": 0, "0": 2, "1": 2}.get(quality, 1)
                reason = _REASONS.get(quality, _REASONS[""])
                if record is family and not rank:
                    rank, reason = 1, FAMILY
            if rank < best:
                best = rank
                link.tier, link.reason = TIERS[rank], reason
    if status == "proven":
        link.tier, link.reason = TIERS[0], "This file marks the link to this family as proven."
    elif status == "challenged":
        link.tier, link.reason = TIERS[2], "Someone marked this link to the family as challenged."


def _kind(value):
    return {"birth": "birth", "biological": "birth", "natural": "birth", "adopted": "adopted", "adoptive": "adopted",
            "foster": "foster", "step": "step", "stepchild": "step"}.get(value.casefold(), "unknown")


def _gedcom(path: Path, tree: Tree):
    tree.rated = False
    references = set()
    records = list(_records(_decode(path.read_bytes(), tree), tree, references))
    titles, notes, individuals, families = {}, {}, {}, {}
    for r in records:
        if r.tag == "SOUR":
            titles[r.key] = r.text("TITL") or r.text("ABBR") or r.value
        elif r.tag == "NOTE":
            notes[r.key] = r.value
        elif r.tag in ("INDI", "FAM"):
            table = individuals if r.tag == "INDI" else families
            if r.key in table:
                tree.skipped_lines += 1
            else:
                table[r.key] = r

    missing_titles = [key for key in references if not titles.get(key)]
    if not any(item.all("SOUR") for r in [*individuals.values(), *families.values()] for item in [r, *r.items]):
        tree.warnings.append("This file has no sources. Many programs leave them out unless you choose them in the export.")
    if missing_titles:
        for key in missing_titles:
            titles[key] = f"Source {key} (title missing)"
        tree.warnings.append("Some citations have no source title. Export the sources too so you can check them.")

    # Some exports supply a relationship at just one end. Index both ends.
    child_refs = defaultdict(dict)
    spouse_refs = defaultdict(dict)
    adoptions = {}
    for key, record in individuals.items():
        tree.people[key] = _individual(record, titles, notes)
        for ref in record.all("FAMC") + record.all("FAMS"):
            fid = _id(ref.value)
            if not fid:
                tree.skipped_lines += 1
            elif ref.tag == "FAMC":
                child_refs[fid][key] = ref
            else:
                spouse_refs[fid][key] = "parent"
        for adoption in record.all("ADOP"):
            ref = adoption.get("FAMC")
            if ref and _id(ref.value):
                fid = _id(ref.value)
                adoptions[fid, key] = ref.text("ADOP").upper() or "BOTH"
                child_refs[fid].setdefault(key, ref)

    missing = 0
    for fid in dict.fromkeys([*families, *child_refs, *spouse_refs]):
        family = families.get(fid, _Record("FAM"))
        parents = spouse_refs[fid]
        children = child_refs[fid]
        listed = {}
        for item in family.items:
            key = _id(item.value)
            if item.tag == "CHIL":
                children.setdefault(key, _Record("FAMC"))
                listed[key] = item
            elif item.tag in ("HUSB", "WIFE"):
                parents[key] = "father" if item.tag == "HUSB" else "mother"
        if fid not in families or not parents:
            missing += 1
        known = [pid for pid in parents if pid in tree.people]
        missing += len(parents) - len(known)
        shared = list(_events(family, titles, notes))
        partners = [*parents, "", ""][:max(2, len(parents))]  # An empty place is a partner nobody named.
        household = [*partners, *(cid for cid, ref in children.items() if ref.text("STAT").casefold() != "disproven")]
        for event in shared:
            event.people = partners if event.kind in COUPLE_EVENTS else household
        contacts = _contacts(family)
        for index, pid in enumerate(known):
            p = tree.people[pid]
            p.events.extend(shared)
            p.contacts.update(contacts)
            for partner in known[:index]:
                _marry(p, tree.people[partner])

        for cid, ref in children.items():
            if cid not in individuals:
                missing += 1
                continue
            status = ref.text("STAT").casefold()
            tree.rated |= status == "proven"
            births, tied = [], []
            for r in individuals[cid].items:
                if r.tag in ("BIRT", "BAPM", "CHR", "CHRA"):
                    if not r.text("FAMC"):
                        births.append(r)
                    elif _id(r.text("FAMC")) == fid:
                        tied.append(r)
            links = []
            for pid in known:
                if status == "disproven":
                    tree.rejected.append((cid, pid))
                    continue
                role, kind = parents[pid], _kind(ref.text("PEDI"))
                # Family Tree Maker and Ancestry describe each parent separately.
                each = {"father": "_FREL", "mother": "_MREL"}.get(role)
                if each and cid in listed and listed[cid].text(each):
                    kind = _kind(listed[cid].text(each))
                adopter = adoptions.get((fid, cid))
                if adopter and (adopter == "BOTH" or (adopter, role) in (("HUSB", "father"), ("WIFE", "mother"))):
                    kind = "adopted"
                # HUSB and WIFE are only places in the record. Two mothers fill both.
                role = {"F": "mother", "M": "father"}.get((tree.people[pid].sex or "").upper()[:1], role)
                links.append(ParentLink(cid, pid, role, kind))
            for link in links:
                evidence = [*tied, *births, ref]
                if link.kind not in ("birth", "unknown"):
                    # A new birth certificate can name two adoptive parents, but not a mother and her new husband.
                    # A christening in that family can name anybody.
                    renewed = link.kind == "adopted" and not any(other.kind == "birth" for other in links)
                    evidence = [*(r for r in tied if renewed or r.tag != "BIRT"), ref]
                _grade(link, evidence, family, status, titles)
                if link.tier == TIERS[3] and tree.people[cid].sources:
                    link.reason = ELSEWHERE
                _connect(tree, link)
    if missing:
        tree.warnings.append(f"{missing} family references were incomplete. Check that all relatives were exported.")


# Only the small frontmatter subset used by the person template is needed.
def _split(text, separator):
    """Split outside quotes, allowing apostrophes in an unquoted surname."""
    parts, quote, start = [], "", 0
    for i, char in enumerate(text):
        if quote:
            if char == quote and (not i or text[i - 1] != "\\"):
                quote = ""
        elif char in "\"'" and (not i or text[i - 1] in " [:,"):
            quote = char
        elif char == separator and (char != "#" or not i or text[i - 1].isspace()):
            parts.append(text[start:i].strip())
            start = i + 1
    return parts + [text[start:].strip()]


def _clean(value):
    value = value.strip()
    if len(value) >= 2 and value[0] in "\"'" and value[0] == value[-1]:
        value = value[1:-1].replace("''", "'").replace('\\"', '"').strip()
    if (re.fullmatch(r"\[(?!\[).*\]", value) or re.search(r"\bYYYY\b", value, re.I)
            or value.casefold() in {"unknown", "none", "null", "n/a", "~", "?", "-", "p-xxxxxx",
                                    "[[father_name]]", "[[mother_name]]", "[[spouse_name]]"}):
        return ""
    return value


def _metadata(lines, tree):
    data, key = {}, ""
    for line in lines:
        part = _split(line, "#")[0]
        if not part:
            continue
        if part.startswith("- ") and key:
            data[key].append(_clean(part[2:]))
            continue
        field_name, sep, value = part.partition(":")
        if not sep or not field_name.strip():
            tree.skipped_lines += 1
            continue
        key, value = field_name.strip().casefold(), value.strip()
        if value.startswith("[") and value.endswith("]") and not value.startswith("[["):
            data[key] = [_clean(item) for item in _split(value[1:-1], ",")]
        else:
            data[key] = [_clean(value)] if value else []
    return {key: list(filter(None, values)) for key, values in data.items()}


def _one(data, key):
    return next(iter(data.get(key, [])), "")


def _tables(body):
    vital, links, section = {}, [], ""
    for line in body:
        line = line.strip()
        if line.startswith("#"):
            section = line.strip("# ").casefold()
        if not line.startswith("|"):
            continue
        # A wikilink can contain its own pipe before the display name.
        line = re.sub(r"\[\[([^\]|]+)\\?\|[^\]]+\]\]", r"[[\1]]", line)
        cells = [_clean(cell) for cell in line.strip("|").split("|")]
        if len(cells) < 2 or not cells[0] or re.fullmatch(r"[: -]+", cells[0]):
            continue
        label = cells[0].casefold()
        if section == "parent links":
            if label != "parent":
                links.append((cells + [""] * 5)[:5])
        elif section in ("vital information", "vitals", "") and cells[1]:
            vital[label] = (cells[1], cells[2] if len(cells) > 2 else "")
    return vital, links


def _vault_person(key, name, data, vital):
    def fact(label):
        return _one(data, label) or vital.get(label, ("", ""))[0]

    surname = _one(data, "surname") or _one(data, "family")
    if not surname and len(name.split()) > 1:
        surname = name.split()[-1]
    person = Person(key, name, surname or None, fact("sex") or _one(data, "gender") or None)
    person.life_status = _one(data, "life_status").casefold() or "unknown"
    person.sources = data.get("sources", [])
    for label, kind, place in (("born", "birth", "birthplace"), ("died", "death", "deathplace"),
                               ("buried", "burial", "burial"), ("married", "marriage", "marriage_place")):
        when, where = parse_date(fact(label)), fact(place)
        if kind in _ENDINGS.values():
            fate = _fate([fact(label)], where)
            if fate == "living" and person.life_status == "unknown":
                person.life_status = fate
            if fate != "deceased":
                continue
        if when or where:
            sources = [vital[f][1] for f in (label, place) if f in vital and vital[f][1]]
            person.events.append(Event(kind, when, where or None, sources))
    if fact("occupation"):
        person.events.append(Event("occupation", detail=fact("occupation")))
    for label in ("aliases", "aka", "also known as", "nickname", "birth name", "maiden name", "married name"):
        for value in [*data.get(label.replace(" ", "_"), []), vital.get(label, ("", ""))[0]]:
            _other_name(person, value, label in ("birth name", "maiden name", "married name"))
    for kind in ("address", "phone", "email"):
        if fact(kind):
            person.contacts.add(kind)
    return person


def _wikilink(found) -> str:
    """[Ora](people/Ora_May_Fen.md) leads to a note. The words of a link to a website are only text."""
    target = re.sub(r'\s+"[^"]*"$', "", found[2].strip()).strip("<>")
    if re.match(r"[a-z][a-z\d+.-]*:", target, re.I):
        return found[1]
    return found[0] if re.search(r"\s", target) and ".md" not in target else f"[[{unquote(target)}]]"


def _readings(ref: str):
    """What a cell can call somebody, starting with all of it.

    A remark in brackets with a link is about somebody else, but "Ira ([[Ira_Yurova]])" names the
    person. Other brackets can belong to the name, as in "P (senior)", so they go only from the two
    ends, and as few as possible. Those inside a name stay: "Ora [May] Fen" may not be Ora Fen.
    """
    ref = re.sub(r"(?<!\[)\[([^\[\]]*)\]\(((?:[^()]|\([^()]*\))*)\)", _wikilink, ref)
    pieces, aside, depth = [], "", 0
    for part in re.findall(r"\[\[[^\[\]]*\]\]|[()\[\]]|[^()\[\]]+", ref):
        depth += part in ("(", "[")
        if not depth:
            pieces.append((part, False))
            continue
        aside += part
        depth -= part in (")", "]")
        if not depth:
            link = aside[1:-1].strip()
            if re.fullmatch(r"\[\[[^\[\]]*\]\]", link):
                pieces.append((link, False))
            elif "[[" not in aside:
                pieces.append((aside, True))
            aside = ""
    pieces = [piece for piece in pieces if normalize(piece[0])]
    before, after = (len(list(takewhile(lambda piece: piece[1], side))) for side in (pieces, pieces[::-1]))
    cuts = [(a, b) for a in range(before + 1) for b in range(after + 1) if a + b < len(pieces)]
    for a, b in sorted(cuts, key=lambda cut: (sum(cut), cut[1])):
        yield " ".join(" ".join(text for text, _ in pieces[a:len(pieces) - b]).split())


def _vault(path, tree):
    tree.rated = False
    notes = {}
    aliases = defaultdict(set)
    missing = 0
    for filename in sorted(path.rglob("*.md")):
        parts = filename.relative_to(path).parts
        if any(p.startswith(".") or p.casefold() in {"template", "templates"} for p in parts):
            continue
        if filename.is_symlink() or not filename.is_file():
            continue
        lines = filename.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        if not lines or lines[0].strip() != "---":
            continue
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        if end is None:
            tree.skipped_lines += 1
            continue
        data = _metadata(lines[1:end], tree)
        if _one(data, "type").casefold() != "person":
            continue
        vital, links = _tables(lines[end + 1:])
        name = _one(data, "name") or vital.get("full name", ("", ""))[0]
        if not name or name.casefold() == "full name":
            continue
        key = _one(data, "id") or filename.stem
        if key in tree.people:
            tree.warnings.append("Two notes use the same ID. Give each person a unique ID and try again.")
            continue
        person = tree.people[key] = _vault_person(key, name, data, vital)
        # Other notes cite this one by its file name, which may hold another name.
        if " " in normalize(filename.stem) and normalize(filename.stem).replace(" ", "").isalpha():
            _other_name(person, filename.stem.replace("_", " "))
        notes[key] = (data, vital, links)
        for alias in (key, filename.stem, name):
            aliases[normalize(alias)].add(key)
        if _one(data, "root").casefold() == "true" and not tree.root:
            tree.root, tree.root_reason = key, "the person marked as root in the vault"

    if not tree.people and (path / "Family_Tree.md").is_file():
        raise ValueError("I found Family_Tree.md but no person notes. See prompts/04-gedcom-completeness.md "
                         "to prepare a GEDCOM, or add individual person notes.")

    def resolve(ref):
        nonlocal missing
        # Avoid relatives mentioned only in a remark, such as "Ира (daughter of [[Pyotr_Yurov]])".
        # A note can also be called "P (senior)", so brackets are tried as part of the name first.
        value = ""
        for text in _readings(ref):
            m = re.search(r"\[\[([^\]|#]+)", text)
            value = (m[1] if m else text).split("/")[-1].removesuffix(".md")
            if value in tree.people:
                return value
            matches = aliases.get(normalize(value), set())
            if len(matches) == 1:
                return next(iter(matches))
        if ref.strip():
            missing += 1
        return None

    for key, (data, vital, links) in notes.items():
        person = tree.people[key]
        partners = {resolve(ref) for ref in data.get("spouse", []) + [vital.get("spouse", ("", ""))[0]] if ref}
        for spouse in sorted(filter(None, partners)):
            _marry(person, tree.people[spouse])
        if len(partners) == 1 or None in partners:
            # The wedding is with the partner in this note, also if that partner has no note.
            # With several, and one of them without a note, nobody can say whose it was.
            for event in person.marriages:
                event.people = [key, partners.copy().pop() or "" if len(partners) == 1 else ""]
        if links:
            tree.rated = True
            for ref, role, grade, source, settle in links:
                pid = resolve(ref)
                if not pid:
                    continue
                role = role.casefold()
                kind = next((_kind(s) for s in role.split() if _kind(s) != "unknown"), "unknown")
                role = next((part for part in role.split() if part in ("father", "mother")), "parent")
                tier = grade.casefold().replace(" ", "_")
                if tier not in TIERS:
                    tier = "unsourced"
                    tree.warnings.append("A Parent Links row has no recognized tier. Check the grade for that step.")
                reason = f"The Parent Links table grades this step as {tier.replace('_signal', '').replace('_', ' ')}."
                _connect(tree, ParentLink(key, pid, role, kind, tier, [source] if source else [],
                                          settle or None, reason))
        # A new table may name only the parent somebody has worked on so far.
        graded = {link.parent for link in person.parents}
        roles = {link.role for link in person.parents}
        for role in ("father", "mother"):
            ref, source = vital.get(role, ("", ""))
            pid = resolve(ref)
            if pid and pid not in graded and role not in roles:
                link = ParentLink(key, pid, role)
                if source:
                    link.sources = [source]
                    link.tier = TIERS[1]
                    link.reason = UNRATED_ROW
                _connect(tree, link)
        for ref in data.get("parents", []):
            pid = resolve(ref)
            if pid and not any(link.parent == pid for link in person.parents) and not (graded and len(person.parents) > 1):
                _connect(tree, ParentLink(key, pid))
    if missing:
        tree.warnings.append(f"{missing} links could not be matched to one person. Check the note names or IDs.")


def load(path, root=None) -> Tree:
    """Read a new tree. The starting person controls the walk and privacy checks."""
    path = Path(path)
    tree = Tree({}, source_path=str(path))
    if path.is_dir():
        _vault(path, tree)
    elif path.is_file():
        _gedcom(path, tree)
    else:
        raise ValueError("I could not find that tree. Check the path to your GEDCOM file or vault folder.")
    if not tree.people:
        raise ValueError("I found no people. Choose a GEDCOM with individual records or a folder of person notes.")
    if tree.skipped_lines:
        count = tree.skipped_lines
        noun = "line" if count == 1 else "lines"
        tree.warnings.append(f"Skipped {count} unreadable {noun}. Check the original file for missing details.")
    _choose_root(tree, root)
    _living(tree)
    _known(tree)
    return tree
