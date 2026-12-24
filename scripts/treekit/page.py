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

Text about other people is left out where it names somebody living. Notes are
left out altogether, unless ``notes=True``, because they can tell things that no
program recognizes. Ids are replaced, because in a vault the id can be the name
of the file.
"""

from __future__ import annotations

import html
import json
from datetime import date
from hashlib import sha256
from pathlib import Path

from . import check, model, questions
from .private import Living

TEMPLATE = Path(__file__).with_name("page_template.html")
SEAL = "<!-- autoresearch-genealogy page "
HIDDEN_NAME = "Living"
HIDDEN_SOURCE = "A source that names a living relative"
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
# These belong to both partners, so they stay off the page while one may be living.
SHARED_EVENTS = {
    "marriage", "divorce", "engagement", "marriage banns", "marriage contract",
    "marriage licence", "marriage settlement", "annulment", "divorce filing",
}


def _in_order(event: model.Event):
    """Birth first, burial last, and everything between by date. Undated facts follow."""
    ends = {"birth": 0, "baptism": 1, "christening": 1, "death": 3, "burial": 4, "cremation": 4}
    when = (event.date.earliest or event.date.latest) if event.date else None
    return ends.get(event.kind, 2), when is None, when or date.min


def _events(person: model.Person, clean, partner_living: bool, notes: bool) -> list[dict]:
    rows = []
    for event in sorted(person.events, key=_in_order):
        if partner_living and (event.shared or event.kind in SHARED_EVENTS):
            continue
        row = {
            "what": EVENT_WORDS.get(event.kind, event.kind.replace("_", " ").capitalize()),
            "when": clean(event.date.display) if event.date else "",
            "where": clean(event.place),
            "detail": clean(event.detail),
            "note": clean(event.note) if notes else "",
        }
        if any(row[part] for part in ("when", "where", "detail", "note")):
            row["sources"] = [clean(source, HIDDEN_SOURCE) for source in event.sources]
            rows.append(row)
    return rows


def _family(tree: model.Tree, pid: str) -> list[str]:
    """This person with parents, spouses and children, as far as they have died."""
    person = tree.people[pid]
    near = [pid, *person.spouses, *person.children, *(link.parent for link in person.parents)]
    return [p for p in near if p in tree.people and not tree.people[p].living]


def notes_left_out(tree: model.Tree) -> int:
    """How many people on the page have notes that only ``notes=True`` shows."""
    return sum(1 for pid in check.trace(tree) if not tree.people[pid].living
               and (tree.people[pid].notes or any(event.note for event in tree.people[pid].events)))


def page_data(tree: model.Tree, title: str | None = None, living: str = "hide", notes: bool = False) -> dict:
    """Everything the page shows, with living people already removed."""
    if living not in ("hide", "names"):
        raise ValueError("living must be 'hide' or 'names'")
    private = Living(tree)
    if living == "hide" and private.named_in(title):
        raise ValueError("The title names somebody who may be living. Choose another title, "
                         "or use --living names to show the names of living people.")

    traces = check.trace(tree)
    alias = {pid: f"p{number}" for number, pid in enumerate(traces)}

    def shown_name(pid: str) -> str:
        person = tree.people.get(pid)
        if person is None:
            return "Unknown"
        if person.living:
            return HIDDEN_NAME if living == "hide" else person.name or "Name unknown"
        # "Mother of Robin Example" can stand where a name should be.
        return private.clean(person.name, [pid]) or "Name unknown"

    people = {}
    for pid, spot in traces.items():
        person = tree.people[pid]
        family = _family(tree, pid)

        def clean(text, instead="", family=family):
            return private.clean(text, family, instead)

        card = {
            "name": shown_name(pid),
            "living": bool(person.living),
            "generation": spot.generation,
            "relationship": model.relationship(spot.generation, person.sex).capitalize(),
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
            # An adoption, a reason or a source belongs to both people.
            if not person.living and not tree.people[link.parent].living:
                step.update(
                    kind=link.kind,
                    reason=link.reason,
                    sources=[clean(source, HIDDEN_SOURCE) for source in link.sources],
                    settle=clean(link.settle),
                )
            card["parents"].append(step)
        if not person.living:
            partner_living = any(tree.people[s].living for s in person.spouses if s in tree.people)
            card.update(
                years=person.years,
                events=_events(person, clean, partner_living, notes),
                notes=[text for note in person.notes if (text := clean(note))] if notes else [],
                sources=[clean(source, HIDDEN_SOURCE) for source in person.sources],
                spouses=[shown_name(s) for s in person.spouses if s in tree.people],
                children=[shown_name(c) for c in person.children if c in tree.people],
            )
        people[alias[pid]] = card

    steps = []
    for weak in check.weak_steps(tree):
        hidden = tree.people[weak.child].living or tree.people[weak.parent].living
        near = _family(tree, weak.child)
        steps.append(
            {
                "child": alias[weak.child],
                "parent": alias[weak.parent],
                "tier": weak.tier,
                "behind": len(weak.behind),
                "reason": "" if hidden else weak.reason,
                "settle": "" if hidden else private.clean(weak.settle, near),
            }
        )

    ancestors = [pid for pid in traces if pid != tree.root]
    supported = [pid for pid in ancestors if traces[pid].supported]
    proved = [pid for pid in supported if traces[pid].documented]
    return {
        "title": title or "Our family tree",
        "rated": tree.rated,
        "root": alias[tree.root],
        "people": people,
        "steps": steps,
        "questions": questions.questions(tree, QUESTIONS) if ancestors else [],
        "counts": {
            "ancestors": len(ancestors),
            "proved": len(proved),
            "known": len(supported) - len(proved),
            "taken": any(link.known for pid in traces for link in tree.people[pid].parents),
            "generations": max((t.generation for t in traces.values()), default=1),
        },
    }


def render(tree: model.Tree, title: str | None = None, living: str = "hide", notes: bool = False) -> str:
    data = page_data(tree, title=title, living=living, notes=notes)
    # "</script>" or "<!--" inside a note must not end the data block early.
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    blob = blob.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    blob = blob.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    page = TEMPLATE.read_text(encoding="utf-8")
    page = page.replace("{{TITLE}}", html.escape(data["title"]))
    page = page.replace("{{DATA}}", blob)
    return f"{page}{SEAL}{_seal(page)} -->\n"


def _seal(page: str) -> str:
    return sha256(page.encode("utf-8")).hexdigest()[:16]


def untouched(text: str) -> bool:
    """Whether a file is a family page as it was made, with nothing typed into it."""
    page, seal, rest = text.rpartition(SEAL)
    return bool(seal) and rest == f"{_seal(page)} -->\n"
