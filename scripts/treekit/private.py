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
from dataclasses import replace
from datetime import date

from .model import COUPLE_EVENTS, Event, Person, Tree, normalize

# A date and a place say enough about these. The others need words from the file.
PLAIN_EVENTS = {
    "birth", "baptism", "christening", "death", "burial", "cremation", "marriage",
    "immigration", "emigration", "naturalization", "census", "military",
}

CONTACT = re.compile(
    r"(?<![\w.+-])[\w.+-]{1,64}@{1,2}[\w-]{1,64}(?:\.[\w-]{1,64})+"
    r"|\+\d[\d ().-]{6,20}\d"
    r"|\(\d{3,5}\) ?\d{3,4}[-. ]?\d{3,4}(?!\w)"
    r"|(?<!\w)\d{3}[-. ]\d{3}[-. ]\d{4}(?!\w)"
    r"|(?<!\w)0\d{2,4} \d{3,4} \d{3,4}(?!\w)"
    r"|(?<!\w)\d{10,11}(?!\w)")
_ALIVE = re.compile(r"\b(?:living|alive)\b", re.I)
_KIN = (r"(?:great[- ]?)*(?:grand|step|god)?(?:son|daughter|child|children|mother|father|parent)|niece|nephew|cousin|"
        r"wife|husband|widow|widower|brother|sister|aunt|uncle|mom|mum|dad|grandma|grandpa|granny|"
        r"мать|отец|мама|папа|сын|дочь|муж|жена|вдова|вдовец|брат|сестра|бабушка|дедушка|дед|прабабушка|прадед|"
        r"т[её]тя|дядя|внук|внучка|правнук|правнучка|племянник|племянница")
_HOME = r"(?:home|house|place|flat|apartment|room|residence|address)"
# Words in brackets behind a name that are not a second surname.
_ASIDE = re.compile(r"\([^()]*\)?|\[[^\[\]]*\]?")
_REMARK = re.compile(rf"\b(?:living|alive|cell|phone|call|email|informant|by|{_KIN})s?\b", re.I)
# "Kay Example, grandmother of Robin" keeps the name and loses the remark. Mi-son is a name.
_TAIL = re.compile(
    rf"(?<=\w)\W+(?:the )?(?:{_KIN})s? (?:of|to)\b.*"
    rf"|(?<=\w)(?:['\u2019-]?\s|[^\w\s'\u2019\u2010\u2011-])\W*(?:(?-i:{_KIN})\b|(?:and|with|c/o)\s).*|(?<=\w)\s*[&+;].*", re.I)
# "(née Example)" is part of a name. "(see Robin Example)" is a remark about somebody else.
_BORN = r"(?:née|nee|born|maiden name|урожд\w*|рожд\w*|urozhd\w*)"
_MAIDEN = re.compile(rf"\W*{_BORN}\W+[\w'\u2019-]+\W*", re.I)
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
# First names that also follow the name of a town.
_REGIONS = {"alberta", "arizona", "carolina", "chad", "cuba", "dakota", "florida", "georgia", "india", "indiana", "ireland",
            "israel", "jordan", "kenya", "malta", "montana", "nevada", "victoria", "virginia"}
_SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "esq", "md"}
# East Slavic patronymics after ``normalize``, which turns ё, й, ї and ў into е, и, і and у.
# Russian -ович/-евич/-овна/-евна/-ична and the short Ильич, Лукич, Кузьмич, Фомич, Никитич, Саввич.
# Ukrainian -івна/-ївна and -ович/-йович. Belarusian -авіч/-евіч/-аўна/-еўна.
_PATRONYMIC = re.compile(r"[а-яєіґ]+(?:ович|евич|овна|евна|ична|івна|авіч|евіч|ауна|еуна)|(?:иль|лук|кузьм|фом|никит|савв)ич")


def _surname_variants(surname: str) -> set[str]:
    """A normalized surname and its Russian gendered form, as ``gedcom._surname_variants`` after ``normalize``."""
    variants = {surname}
    if surname.endswith(("ов", "ев", "ин", "ын")):
        variants.add(surname + "а")
    elif surname.endswith(("ова", "ева", "ина", "ына")):
        variants.add(surname[:-1])
    elif surname.endswith(("скии", "цкии")):
        variants.add(surname[:-2] + "ая")
    elif surname.endswith(("ская", "цкая")):
        variants.add(surname[:-2] + "ии")
    elif surname.endswith(("ои", "ыи", "ии")) and len(surname) > 3:
        variants.add(surname[:-2] + "ая")
    return variants


def _pairs(tree: Tree, person: Person):
    """Every first name and surname that belong together, and names of one word."""
    single = set()
    surnames = {normalize(name) for name in (person.surname or "").split("/")}
    given = set()
    # "Kay Example (née Reed)" is known as Kay Example and as Kay Reed. "née" is not a name.
    for name in [person.name, _ASIDE.sub(" ", person.name), *person.aliases]:
        words = [word for word in normalize(name).split() if not re.fullmatch(_BORN, word)]
        if len(words) == 1:
            single.add(words[0])
        elif words[1:2] == ["of"]:
            continue  # "Mother of Robin Example" is not her name.
        elif words:
            surnames.add(words[-1])
            given.update(word for word in words[1:-1] if len(word) > 1 and not _PATRONYMIC.fullmatch(word))
            given.add(words[0])  # Even "T. Example" says who it is.
    surnames.update(normalize(tree.people[s].surname or "") for s in person.spouses if s in tree.people)
    last = {name.split()[-1] for name in surnames if name}
    pairs = {(first, surname) for first in (given | single) - _TITLES for surname in last
             if first != surname or first in given}
    return pairs, {word for word in single - _TITLES - _ORDINARY if len(word) > 2 and word != "unknown"}


def any_living(tree: Tree, people) -> bool:
    return any(tree.people[pid].living for pid in people if pid in tree.people)


def own_events(tree: Tree, person: Person) -> list[Event]:
    """Leave out what this person shares with somebody who may be living."""
    parent = any_living(tree, (link.parent for link in person.parents))
    today = date.today()
    long_ago = today.replace(year=today.year - 110, day=min(today.day, 28))

    def shared(event):
        if event.kind == "adoption" and not event.people:
            return parent
        couple = event.kind in COUPLE_EVENTS
        people = event.people or ([person.id, *person.spouses] if couple else [person.id])
        # Some exports leave out the living. Then nobody can say whether the missing partner has died.
        missing = couple and len(people) < 2 or any(pid not in tree.people for pid in people)
        recent = not (event.date and event.date.latest and event.date.latest <= long_ago)
        return any_living(tree, people) or (missing and recent)

    return [event for event in person.events if not shared(event)]


class Living:
    """Knows the names of the living people in one tree."""

    def __init__(self, tree: Tree):
        self._surnames = defaultdict(set)
        self._single = set()
        self._first = set()
        self._initials = defaultdict(set)
        for person in tree.people.values():
            if person.living:
                pairs, single = _pairs(tree, person)
                self._single |= single
                self._first.update(normalize(name).split()[0] for name in [person.name, *person.aliases] if normalize(name))
                for first, surname in pairs:
                    self._surnames[first].add(surname)
                    self._initials[surname].update(word[0] for name in [person.name, *person.aliases] for word in normalize(name).split())

    def named_in(self, text: str | None, allowed=(), names_only: bool = False, apart: bool = False) -> bool:
        """Whether a text names a living person.

        ``allowed`` holds pairs of names that may stand here. ``names_only`` skips
        names of one word, because Rose can also be a hill. With ``apart`` the first
        name and the surname may stand anywhere in the text.
        """
        words = normalize(text or "").split()
        for i, word in enumerate(words):
            if word in self._single and not names_only:
                return True
            # "Robin Lee Example", and "Example, Robin" as an index writes it.
            near = words[:i] + words[i + 1:] if apart else words[max(i - 1, 0):i] + words[i + 1:i + 4]
            if any((word, surname) not in allowed and surname in near for surname in self._surnames.get(word, ())):
                return True
        return False

    def name(self, person: Person, *, check_living: bool = True, first: list[str] | None = None) -> str:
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
        maiden = [normalize(found[0]).split()[-1] for found in _ASIDE.finditer(text) if _MAIDEN.fullmatch(found[0])]
        # "Дарья Петровна Орлова" of the family Орлов, or a married name beside "(урожд. Белова)", is her own.
        # Ann Smith of the family Jones is not, because a living Ann Smith may be meant.
        head = [word for word in normalize(_ASIDE.sub(" ", text.split(",")[0])).split() if word not in _SUFFIXES]
        family = {variant for part in (person.surname or "").split("/")
                  for word in normalize(part).split()[-1:] for variant in _surname_variants(word)}
        if len(head) > 1 and head[-1] not in surname and (head[-1] in family or maiden):
            surname.append(head[-1])
        # "Mother of Robin" can stand where a name should be. That is not her own name.
        remark = words[1:2] == ["of"]
        # Sisters share a maiden name, and the one who died keeps hers.
        surname += maiden
        own = {(word, mine) for word in first or words for mine in surname} if not remark else ()
        # "Robin (as a girl) Example" is still Robin Example, so in another name every word counts.
        return "" if self.named_in(text, own, names_only=not remark, apart=first is not None) else text

    def other_name(self, person: Person, name: str, *, check_living: bool = True) -> str:
        """Another name somebody went by, or nothing if it says who they were to somebody."""
        if re.search(r"[\d@]", name) or _REMARK.search(name) or normalize(name).split()[1:2] == ["of"]:
            return ""
        # A living relative can share the surname, so only the first names of the main name count as their own.
        return self.name(replace(person, name=name), check_living=check_living, first=normalize(person.name).split())

    def place(self, text: str | None) -> str:
        """A place without house numbers, or nothing if it reads like a remark."""
        text = " ".join((text or "").split())
        parts = [part.strip() for part in text.split(",") if normalize(part)]
        kept = [part for part in parts if not re.search(r"[\d@]", part)]
        others = _SAINT.sub("", text)
        owners = {normalize(word) for word in re.findall(r"(\w+)['\u2019]s\b", others)}
        # "Nursing Home of Robin". The first name is enough beside a home, but Martin's Ferry is a town.
        guest = any(len(word) > 1 and (word in self._surnames or word in self._first) for part in others.split(",")
                    if re.search(rf"\b{_HOME}\b", part, re.I) for word in normalize(part).split())

        def institution(found):
            return found[0] if re.fullmatch(rf"(?:{_KIN})s?", found["owner"] or "", re.I) else " "

        # Each part alone, because St. Mary's in King County is not Mary King.
        if (len(text) > 150 or guest or _VISIT.search(_INSTITUTION.sub(institution, text)) or owners & self._single
                or any(self.named_in(part, names_only=True) for part in parts)
                or self._indexed(parts) or self._indexed(kept)):
            return ""
        return ", ".join(kept)

    def _indexed(self, parts: list[str]) -> bool:
        """Whether two parts read "Example, Robin Lee", as an index writes a name, or "Robin Lee, Example".

        Macon, Georgia is a town, and St. Mary's, King County is not Mary King.
        """
        def fits(first, surnames):
            found = [(sum(surname in self._surnames.get(word, ()) for word in set(first)), surname) for surname in surnames]
            # "Robin L., Example" counts like "Robin Lee, Example".
            return max(count + (count == 1 and any(len(w) == 1 and w in self._initials[surname] for w in first)) for count, surname in found)

        words = [normalize(re.sub(r"['\u2019]s\b", "", part)).split() or [""] for part in parts]
        return any((len(b) > 1 or b[0] not in _REGIONS) and fits(b, a[-1:]) or max(fits(a, b), fits(b, a)) > 1
                   for a, b in zip(words, words[1:]))

    def clean(self, text: str | None, instead: str = "") -> str:
        """Leave out a text that seems to name a living person, and any contact details."""
        text = (text or "").strip()
        if _ALIVE.search(text) or self.named_in(text):
            return instead
        return CONTACT.sub("(contact left out)", text)
