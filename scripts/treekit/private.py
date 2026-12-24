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

from .model import Person, Tree, normalize

CONTACT = re.compile(
    r"(?<![\w.+-])[\w.+-]{1,64}@{1,2}[\w-]{1,64}(?:\.[\w-]{1,64})+"
    r"|\+\d[\d ().-]{6,20}\d"
    r"|\(\d{3,5}\) ?\d{3,4}[-. ]?\d{3,4}(?!\w)"
    r"|(?<!\w)\d{3}[-. ]\d{3}[-. ]\d{4}(?!\w)"
    r"|(?<!\w)0\d{2,4} \d{3,4} \d{3,4}(?!\w)"
    r"|(?<!\w)\d{10,11}(?!\w)")
_ALIVE = re.compile(r"\b(?:living|alive)\b", re.I)
# Words that turn a place or a name into a remark about somebody.
_REMARK = re.compile(
    r"\b(?:living|alive|(?:grand|step)?(?:son|daughter|child|children|mother|father|parent)|niece|nephew|cousin|"
    r"wife|husband|widow|widower|brother|sister|aunt|uncle|mom|mum|dad|grandma|grandpa|cell|phone|call|email|"
    r"informant|(?:paid|bought|purchased|given|told|owned) (?:for )?by|(?:home|house|flat|apartment|care) of|c/o)s?\b", re.I)
_ASIDE = re.compile(r"\([^()]*\)?|\[[^\[\]]*\]?")
_TITLES = {"mr", "mrs", "ms", "miss", "dr", "rev", "sir", "living", "private"}
# Nicknames that are also ordinary words in the title of a record.
_ORDINARY = {"will", "bill", "may", "june", "april", "august", "art", "grant"}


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
        self._names = {}
        self._surnames = defaultdict(set)
        self._single = set()
        for pid, person in tree.people.items():
            self._names[pid], single = _pairs(tree, person)
            if person.living:
                self._single |= single
                for first, surname in self._names[pid]:
                    self._surnames[first].add(surname)

    def named_in(self, text: str | None, about: str = "", names_only: bool = False) -> bool:
        """Whether a text names a living person.

        A father and a son often share a name. ``about`` is the person whose own
        name this is, so that the father keeps his. ``names_only`` skips names of
        one word, because Rose can also be a hill.
        """
        words = normalize(text or "").split()
        allowed = self._names.get(about, ())
        for i, word in enumerate(words):
            if word in self._single and not names_only:
                return True
            for surname in self._surnames.get(word, ()):
                # "Robin Lee Example", and "Example, Robin" as an index writes it.
                if (word, surname) not in allowed and (
                        surname in words[i + 1:i + 4] or (i and words[i - 1] == surname)):
                    return True
        return False

    def name(self, person: Person) -> str:
        """The name to show, or nothing. Some files keep a phone number or a remark in it."""
        def aside(found):
            remark = _REMARK.search(found[0]) or re.search(r"[\d@]", found[0]) or self.named_in(found[0])
            return " " if remark else found[0]

        words = _ASIDE.sub(aside, person.name).split()
        text = " ".join(word for word in words if not re.search(r"[\d@]", word))
        # "Mother of Robin" can stand where a name should be.
        remark = normalize(text).split()[1:2] == ["of"]
        return "" if self.named_in(text, person.id, names_only=not remark) else text.strip(" ,;:-")

    def place(self, text: str | None) -> str:
        """A place without house numbers, or nothing if it reads like a remark."""
        text = " ".join((text or "").split())
        if len(text) > 150 or _REMARK.search(text) or self.named_in(text, names_only=True):
            return ""
        return ", ".join(part for part in map(str.strip, text.split(",")) if part and not re.search(r"[\d@]", part))

    def clean(self, text: str | None, instead: str = "") -> str:
        """Leave out a text that seems to name a living person, and any contact details."""
        text = (text or "").strip()
        if _ALIVE.search(text) or self.named_in(text):
            return instead
        return CONTACT.sub("(contact left out)", text)
