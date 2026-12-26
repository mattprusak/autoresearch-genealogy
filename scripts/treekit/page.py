"""Turn a family tree into one web page that works without the internet.

The page draws every step from a child to a parent as a line. A solid line means
a record supports the step. A dashed line means it is likely. A dotted line means
it is a guess or has no source. A thin line is a step close to living people that
the family knows but the file has no record for. You can see where the proof stops.

Living people are taken out here, before anything is written. With
``living="hide"`` they appear as "Living" with no name. With ``living="names"``
only the name is kept. Their dates, places, notes and sources never reach the
page. The same goes for everything they share with somebody who has died: a
marriage, a home, an adoption, the reason for a step to a parent.

About people who have died the page shows names, dates, places and grades. Free
text can tell things about the living that no program recognizes. So notes, jobs
and the titles of sources stay off, unless ``details=True``. Ids are replaced,
because in a vault the id can be the name of the file.
"""

from __future__ import annotations

import html
import json
from datetime import date
from hashlib import sha256
from pathlib import Path

from . import check, i18n, model, questions
from .private import Living

TEMPLATE = Path(__file__).with_name("page_template.html")
SEAL = "<!-- autoresearch-genealogy page "
HIDDEN_NAME = "Living"
HIDDEN_SOURCE = "A source that may name a living relative"
QUESTIONS = 9

EVENT_WORDS = {
    "birth": "Born",
    "baptism": "Baptized",
    "christening": "Baptized",
    "death": "Died",
    "burial": "Buried",
    "cremation": "Cremated",
    "marriage": "Married",
    "immigration": "Arrived",
    "emigration": "Left home",
    "naturalization": "Became a citizen",
    "occupation": "Worked as",
    "residence": "Lived",
    "census": "Counted in the census",
    "military": "Military service",
    "education": "School",
    "religion": "Religion",
    "will": "Will",
    "probate": "Probate",
}
# A date and a place say enough about these. The others need words from the file.
PLAIN_EVENTS = {
    "birth", "baptism", "christening", "death", "burial", "cremation", "marriage",
    "immigration", "emigration", "naturalization", "census", "military",
}


def _in_order(event: model.Event):
    """Birth first, burial last, and everything between by date. Undated facts follow."""
    ends = {"birth": 0, "baptism": 1, "christening": 1, "death": 3, "burial": 4, "cremation": 4}
    when = (event.date.earliest or event.date.latest) if event.date else None
    return ends.get(event.kind, 2), when is None, when or date.min


def _any_living(tree: model.Tree, people) -> bool:
    return any(tree.people[pid].living for pid in people if pid in tree.people)


def _own_events(tree: model.Tree, person: model.Person) -> list[model.Event]:
    """Leave out what this person shares with somebody who may be living."""
    parent = _any_living(tree, (link.parent for link in person.parents))
    today = date.today()
    long_ago = today.replace(year=today.year - 110, day=min(today.day, 28))

    def shared(event):
        if event.kind == "adoption" and not event.people:
            return parent
        couple = event.kind in model.COUPLE_EVENTS
        people = event.people or ([person.id, *person.spouses] if couple else [person.id])
        # Some exports leave out the living. Then nobody can say whether the missing partner has died.
        missing = couple and len(people) < 2 or any(pid not in tree.people for pid in people)
        recent = not (event.date and event.date.latest and event.date.latest <= long_ago)
        return _any_living(tree, people) or (missing and recent)

    return [event for event in person.events if not shared(event)]


def _events(tree: model.Tree, person: model.Person, private: Living, details: bool, lang: str = "en") -> list[dict]:
    rows = []
    for event in sorted(_own_events(tree, person), key=_in_order):
        if not (details or event.kind in PLAIN_EVENTS):
            continue
        # Words that are not a date can say anything.
        dated = event.date and (event.date.earliest or event.date.latest)
        row = {
            "what": i18n.event_word(event.kind, lang),
            "when": event.date.display if dated else "",
            "where": private.place(event.place),
            "detail": private.clean(event.detail) if details else "",
            "note": private.clean(event.note) if details else "",
        }
        if any(row[part] for part in ("when", "where", "detail", "note")):
            rows.append(row)
    return rows


def _cited(tree: model.Tree, person: model.Person) -> list[str]:
    """The titles of all sources on this person's own card, each one once."""
    events = [source for event in _own_events(tree, person) for source in event.sources]
    return list(dict.fromkeys([*person.sources, *events]))


def details_left_out(tree: model.Tree) -> int:
    """How many people on the page have words in the file that only ``details=True`` shows."""
    return sum(1 for pid in check.trace(tree) if not (person := tree.people[pid]).living
               and (person.notes or person.sources
                    or any(event.note or event.detail or event.sources for event in _own_events(tree, person))))


def page_data(tree: model.Tree, title: str | None = None, living: str = "hide", details: bool = False,
              lang: str = "en") -> dict:
    """Everything the page shows, with living people already removed."""
    i18n.check_lang(lang)
    if living not in ("hide", "names"):
        raise ValueError("living must be 'hide' or 'names'")
    strings = i18n.ui(lang)
    private = Living(tree)
    if living == "hide" and private.named_in(title):
        raise ValueError("The title names somebody who may be living. Choose another title, "
                         "or use --living names to show the names of living people.")

    traces = check.trace(tree)
    alias = {pid: f"p{number}" for number, pid in enumerate(traces)}

    def shown_name(pid: str) -> str:
        person = tree.people.get(pid)
        if person is None:
            return strings["unknown_name"]
        if person.living:
            return strings["hidden_name"] if living == "hide" else private.name(person) or strings["unknown_name"]
        return private.name(person) or strings["unknown_name"]

    def titles(sources) -> list[str]:
        return list(dict.fromkeys(private.clean(source, strings["hidden_source"]) for source in sources))

    people = {}
    for pid, spot in traces.items():
        person = tree.people[pid]
        # An adoption, a reason or a source belongs to the child and to both parents.
        shared = person.living or _any_living(tree, (link.parent for link in person.parents))
        card = {
            "name": shown_name(pid),
            "living": bool(person.living),
            "generation": spot.generation,
            "relationship": i18n.relationship(spot.generation, person.sex, lang),
            "strength": spot.strength,
            "supported": spot.supported,
            "appearances": spot.appearances,
            "parents": [],
        }
        for link in person.parents:
            if link.parent not in traces:
                continue
            step = {"id": alias[link.parent], "role": link.role, "kind": "unknown",
                    "tier": "known" if link.known else link.tier}
            if not shared:
                step.update(kind=link.kind, reason=i18n.translate_reason(link.reason, lang), cited=len(link.sources))
                if details:
                    step.update(sources=titles(link.sources), settle=private.clean(link.settle))
            card["parents"].append(step)
        if not person.living:
            cited = _cited(tree, person)
            card.update(
                years=i18n.format_years(person, lang),
                events=_events(tree, person, private, details, lang),
                notes=[text for note in person.notes if (text := private.clean(note))] if details else [],
                cited=len(cited),
                sources=titles(cited) if details else [],
                spouses=[shown_name(s) for s in person.spouses if s in tree.people],
                children=[shown_name(c) for c in person.children if c in tree.people],
            )
        people[alias[pid]] = card

    steps = []
    for weak in check.weak_steps(tree):
        child = tree.people[weak.child]
        hidden = child.living or _any_living(tree, (link.parent for link in child.parents))
        steps.append(
            {
                "child": alias[weak.child],
                "parent": alias[weak.parent],
                "tier": weak.tier,
                "behind": len(weak.behind),
                "reason": "" if hidden else i18n.translate_reason(weak.reason, lang),
                "settle": "" if hidden or not details else private.clean(weak.settle),
            }
        )

    ancestors = [pid for pid in traces if pid != tree.root]
    supported = [pid for pid in ancestors if traces[pid].supported]
    proved = [pid for pid in supported if traces[pid].documented]
    return {
        "title": title or strings["default_title"],
        "lang": lang,
        "ui": strings,
        "rated": tree.rated,
        "root": alias[tree.root],
        "people": people,
        "steps": steps,
        "questions": questions.questions(tree, QUESTIONS, lang=lang) if ancestors else [],
        "counts": {
            "ancestors": len(ancestors),
            "proved": len(proved),
            "known": len(supported) - len(proved),
            "taken": any(link.known for pid in traces for link in tree.people[pid].parents),
            "generations": max((t.generation for t in traces.values()), default=1),
        },
    }


def render(tree: model.Tree, title: str | None = None, living: str = "hide", details: bool = False,
           lang: str = "en") -> str:
    data = page_data(tree, title=title, living=living, details=details, lang=lang)
    # "</script>" or "<!--" inside a note must not end the data block early.
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    blob = blob.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    blob = blob.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    page = TEMPLATE.read_text(encoding="utf-8")
    page = page.replace("{{LANG}}", lang)
    page = page.replace("{{TITLE}}", html.escape(data["title"]))
    page = page.replace("{{DATA}}", blob)
    return f"{page}{SEAL}{_seal(page)} -->\n"


def _seal(page: str) -> str:
    return sha256(page.encode("utf-8")).hexdigest()[:16]


def untouched(text: str) -> bool:
    """Whether a file is a family page as it was made, with nothing typed into it."""
    page, seal, rest = text.rpartition(SEAL)
    return bool(seal) and rest == f"{_seal(page)} -->\n"
