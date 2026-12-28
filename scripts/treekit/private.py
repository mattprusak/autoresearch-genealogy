"""Decide which words from a family file may stand on a page that people share.

A program cannot find every living person in free text. "Letter from my son"
names nobody in the tree, and the date or the address beside a name tells as
much as the name. A shared page therefore starts with names, dates and places,
and each of them is checked here. Everything else, such as notes, jobs and the
titles of sources, stays off until somebody has read it and asks for it.

``clean`` is the second net for those who ask. It leaves out a text as a whole
when it seems to name somebody living. It drops too much rather than too little.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date

from .model import COUPLE_EVENTS, Person, Tree, normalize

CONTACT = re.compile(
    r"(?<![\w.+-])[\w.+-]{1,64}@{1,2}[\w-]{1,64}(?:\.[\w-]{1,64})+"
    r"|\+\d[\d ().-]{6,20}\d"
    r"|\(\d{3,5}\) ?\d{3,4}[-. ]?\d{3,4}(?!\w)"
    r"|(?<!\w)\d{3}[-. ]\d{3}[-. ]\d{4}(?!\w)"
    r"|(?<!\w)0\d{2,4} \d{3,4} \d{3,4}(?!\w)"
    r"|(?<!\w)\d{10,11}(?!\w)")
_ALIVE = re.compile(r"\b(?:living|alive)\b", re.I)
_KIN = (r"(?:great[- ]?)*(?:grand|step|god)?(?:son|daughter|child|children|mother|father|parent)|niece|nephew|cousin|"
        r"wife|husband|widow|widower|brother|sister|aunt|uncle|mom|mum|dad|grandma|grandpa")
_HOME = r"(?:home|house|place|flat|apartment|room|residence|address)"
# Words in brackets behind a name that are not a second surname.
_ASIDE = re.compile(r"\([^()]*\)?|\[[^\[\]]*\]?")
_REMARK = re.compile(rf"\b(?:living|alive|cell|phone|call|email|informant|by|{_KIN})s?\b", re.I)
# "Kay Example, grandmother of Robin" keeps the name and loses the remark. Mi-son is a name.
_TAIL = re.compile(
    rf"(?<=\w)\W+(?:the )?(?:{_KIN})s? (?:of|to)\b.*"
    rf"|(?<=\w)(?:['\u2019-]?\s|[^\w\s'\u2019\u2010\u2011-])\W*(?:(?-i:{_KIN})\b|(?:and|with|c/o)\s).*|(?<=\w)\s*[&+;].*", re.I)
# "(née Example)" is part of a name. "(see Robin Example)" is a remark about somebody else.
_MAIDEN = re.compile(r"\W*(?:née|nee|born|maiden name|урожд\w*|рожд\w*)\W+[\w'\u2019-]+\W*", re.I)
# A place that talks about somebody. Capital letters matter: "Sons of Jacob Cemetery" and "Our Lady" are places.
_VISIT = re.compile(
    rf"(?<!assisted )(?<!senior )(?<!independent )\bliving\b(?! cent| facil| springs| water)|\balive\b|\binformant\b|\bc/o\b"
    rf"|\b(?:paid|bought|purchased|given|owned) (?:for )?by\b|\bcare of\b"
    rf"|(?:(?-i:\b{_HOME})|(?:^|,|\b(?:at|in|the)\b)\W*{_HOME}) of "
    r"(?!peace|the |refuge|correction|mercy|good|god|detention)"
    rf"|['\u2019]s? (?:[\w.]+ )?{_HOME}\b|\b(?:my|his|her|their) {_HOME}\b"
    rf"|(?-i:\b(?:my|our|his|her|their|cell|phone|call|email|(?:{_KIN})s?)\b)"
    rf"|^(?:son|daughter|niece|nephew|cousin|wife|husband|widow|aunt|uncle)\b", re.I)
_SAINT = re.compile(r"\b(?:st|ste|saint)\b\.? [\w-]+", re.I)
# St. Joseph's Nursing Home and the Children's Home are not somebody's home.
_INSTITUTION = re.compile(
    r"\b(?:(?:st|ste|saint)\b\.? (?:[\w-]+ )?[\w-]+['\u2019]s?(?: [\w-]+)?"
    r"|(?-i:Children|Girls?|Boys?|Wom[ae]n|M[ae]n|Ladies|Orphans?|Soldiers?|Sailors?|Seam[ae]n|Veterans?|Masons?)['\u2019]s?(?: [\w-]+)?"
    r"|(?P<owner>[\w-]+)['\u2019]s? (?:nursing|care|rest|retirement|convalescent|funeral|memorial|boarding|meeting))"
    r" (?:home|house|residence)\b(?: of\b)?", re.I)
_TITLES = {"mr", "mrs", "ms", "miss", "dr", "rev", "sir", "living", "private"}
# Nicknames that are also ordinary words in the title of a record.
_ORDINARY = {"will", "bill", "may", "june", "april", "august", "art", "grant"}
_SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "esq", "md"}


def _pairs(tree: Tree, person: Person):
    """Every first name and surname that belong together, and names of one word."""
    single = set()
    surnames = {normalize(person.surname or "")}
    given = set()
    for name in [person.name, *person.aliases]:
        words = normalize(name).split()
        if len(words) == 1:
            single.add(words[0])
        elif words[1:2] == ["of"]:
            continue  # "Mother of Robin Example" is not her name.
        elif words:
            surnames.add(words[-1])
            given.update(word for word in words[1:-1] if len(word) > 1)
            given.add(words[0])  # Even "T. Example" says who it is.
    surnames.update(normalize(tree.people[s].surname or "") for s in person.spouses if s in tree.people)
    last = {name.split()[-1] for name in surnames if name}
    pairs = {(first, surname) for first in (given | single) - _TITLES for surname in last
             if first != surname or first in given}
    return pairs, {word for word in single - _TITLES - _ORDINARY if len(word) > 2 and word != "unknown"}


class Living:
    """Knows the names of the living people in one tree."""

    def __init__(self, tree: Tree):
        self._surnames = defaultdict(set)
        self._single = set()
        self._first = set()
        for person in tree.people.values():
            if person.living:
                pairs, single = _pairs(tree, person)
                self._single |= single
                self._first.update(normalize(name).split()[0] for name in [person.name, *person.aliases] if normalize(name))
                for first, surname in pairs:
                    self._surnames[first].add(surname)

    def own_events(self, tree: Tree, person: Person) -> list:
        """Leave out events that belong to a living person or somebody they share with."""
        parent = any(tree.people[link.parent].living for link in person.parents
                     if link.parent in tree.people)
        today = date.today()
        long_ago = today.replace(year=today.year - 110, day=min(today.day, 28))

        def shared(event):
            if event.kind == "adoption" and not event.people:
                return parent
            couple = event.kind in COUPLE_EVENTS
            people = event.people or ([person.id, *person.spouses] if couple else [person.id])
            missing = couple and len(people) < 2 or any(pid not in tree.people for pid in people)
            recent = not (event.date and event.date.latest and event.date.latest <= long_ago)
            return any(tree.people[pid].living for pid in people if pid in tree.people) or (missing and recent)

        return [event for event in person.events if not shared(event)]

    def named_in(self, text: str | None, allowed=(), names_only: bool = False) -> bool:
        """Whether a text names a living person.

        ``allowed`` holds pairs of names that may stand here. ``names_only`` skips
        names of one word, because Rose can also be a hill.
        """
        words = normalize(text or "").split()
        for i, word in enumerate(words):
            if word in self._single and not names_only:
                return True
            for surname in self._surnames.get(word, ()):
                # "Robin Lee Example", and "Example, Robin" as an index writes it.
                if (word, surname) not in allowed and (
                        surname in words[i + 1:i + 4] or (i and words[i - 1] == surname)):
                    return True
        return False

    def name(self, person: Person, *, check_living: bool = True) -> str:
        """The name to show, or nothing. Some files keep a phone number or a remark in it."""
        def aside(found):
            remark = _REMARK.search(found[0]) or re.search(r"[\d@]", found[0]) or (
                self.named_in(found[0]) and (check_living or not _MAIDEN.fullmatch(found[0]))
            )
            return " " if remark else found[0]

        words = _ASIDE.sub(aside, person.name).split()
        text = _TAIL.sub("", " ".join(word for word in words if not re.search(r"[\d@]", word))).strip(" ,;:-")
        words = normalize(text).split()
        # "Mother of Robin" is a remark, so it is checked even when living names are shown.
        if not check_living and words[1:2] != ["of"]:
            return text
        # A father and a son often share a name. The father keeps his.
        last = [word for word in normalize(person.surname or "").split() + words if word not in _SUFFIXES]
        surname = normalize(person.surname or "").split()[-1:] or last[-1:]
        if surname and surname[0] in _SUFFIXES:
            surname = last[-1:]
        # "Mother of Robin" can stand where a name should be. That is not her own name.
        remark = words[1:2] == ["of"]
        own = {(word, surname[0]) for word in words} if surname and not remark else ()
        return "" if self.named_in(text, own, names_only=not remark) else text

    def place(self, text: str | None) -> str:
        """A place without house numbers, or nothing if it reads like a remark."""
        text = " ".join((text or "").split())
        parts = [part.strip() for part in text.split(",")]
        others = _SAINT.sub("", text)
        owners = {normalize(word) for word in re.findall(r"(\w+)['\u2019]s\b", others)}
        # "Nursing Home of Robin". The first name is enough beside a home, but Martin's Ferry is a town.
        guest = any(len(word) > 1 and (word in self._surnames or word in self._first) for part in others.split(",")
                    if re.search(rf"\b{_HOME}\b", part, re.I) for word in normalize(part).split())

        def institution(found):
            return found[0] if re.fullmatch(rf"(?:{_KIN})s?", found["owner"] or "", re.I) else " "

        # Each part alone, because St. Mary's in King County is not Mary King.
        if (len(text) > 150 or guest or _VISIT.search(_INSTITUTION.sub(institution, text)) or owners & self._single
                or any(self.named_in(part, names_only=True) for part in parts)):
            return ""
        return ", ".join(part for part in parts if part and not re.search(r"[\d@]", part))

    def clean(self, text: str | None, instead: str = "") -> str:
        """Leave out a text that seems to name a living person, and any contact details."""
        text = (text or "").strip()
        if _ALIVE.search(text) or self.named_in(text):
            return instead
        return CONTACT.sub("(contact left out)", text)
