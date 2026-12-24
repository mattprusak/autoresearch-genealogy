"""Find living people in free text, so that a shared page can leave the text out.

A note, a source title or a place can name somebody who is alive. Taking out
the name alone is not enough, because the date or the address beside it stays.
So a text that names a living person is left out as a whole.

A first name alone is not recognized. Notes therefore stay off a shared page
unless somebody has read them and asks for them.
"""

from __future__ import annotations

import re
from collections import defaultdict

from .model import Person, Tree, normalize

CONTACT = re.compile(
    r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"
    r"|\+\d[\d ().-]{6,}\d"
    r"|\(\d{3,5}\) ?\d{3,4}[-. ]?\d{3,4}(?!\w)"
    r"|(?<!\w)\d{3}[-. ]\d{3}[-. ]\d{4}(?!\w)"
    r"|(?<!\w)0\d{2,4} \d{3,4} \d{3,4}(?!\w)")
_TITLES = {"mr", "mrs", "ms", "miss", "dr", "rev", "sir", "living", "private"}
# Nicknames that are also ordinary words in the title of a record.
_ORDINARY = {"will", "bill", "may", "june", "april", "august", "art", "grant"}


def _pairs(tree: Tree, person: Person):
    """Every first name and surname that belong together, and nicknames of one word."""
    pairs, single = set(), set()
    surnames = {normalize(person.surname or "")}
    given = []
    for name in [person.name, *person.aliases]:
        words = normalize(name).split()
        if len(words) == 1 and name != person.name:
            single.add(words[0])
        elif words[1:2] == ["of"]:
            continue  # "Mother of Robin Example" is not her name.
        elif len(words) > 1:
            surnames.add(words[-1])
            given.extend(words[:-1])
    surnames.update(normalize(tree.people[s].surname or "") for s in person.spouses if s in tree.people)
    last = {name.split()[-1] for name in surnames if name}
    given = {word for word in given if len(word) > 1 and word not in _TITLES}
    pairs.update((first, surname) for first in given | single for surname in last if first != surname)
    return pairs, {word for word in single if len(word) > 2 and word not in _ORDINARY and word not in last}


class Living:
    """Knows the names of the living people in one tree."""

    def __init__(self, tree: Tree):
        self._names = {pid: _pairs(tree, person) for pid, person in tree.people.items()}
        self._surnames = defaultdict(set)
        self._single = set()
        for pid, person in tree.people.items():
            if person.living:
                pairs, single = self._names[pid]
                self._single |= single
                for first, surname in pairs:
                    self._surnames[first].add(surname)

    def named_in(self, text: str, about=()) -> bool:
        """Whether a text names a living person. ``about`` lists dead people it may name.

        A father and a son often share a name. On the father's own card that
        name belongs to the father.
        """
        words = normalize(text or "").split()
        allowed = set().union(*(self._names[pid][0] for pid in about if pid in self._names))
        for i, word in enumerate(words):
            if word in self._single:
                return True
            for surname in self._surnames.get(word, ()):
                # "Robin Lee Example", and "Example, Robin" as an index writes it.
                if (word, surname) not in allowed and (
                        surname in words[i + 1:i + 4] or (i and words[i - 1] == surname)):
                    return True
        return False

    def clean(self, text: str | None, about=(), instead: str = "") -> str:
        """Leave out each paragraph that names a living person, and any contact details."""
        kept = []
        for part in (text or "").split("\n"):
            part = instead if self.named_in(part, about) else CONTACT.sub("(contact left out)", part).strip()
            if part and (part != instead or part not in kept):
                kept.append(part)
        return "\n".join(kept)
