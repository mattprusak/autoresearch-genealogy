"""Turn a family tree into one web page that works without the internet.

The page draws every step from a child to a parent as a line. A solid line means
a record supports the step. A dashed line means it is likely. A dotted line means
it is a guess or has no source. A thin line is a step close to living people that
the family knows but the file has no record for. You can see where the proof stops.

Living people are taken out here, before anything is written. With
``living="hide"`` they appear as "Living" with no name. With ``living="names"``
only the name is kept. Their dates, places, notes and sources never reach the
page, and neither does any note that belongs to them. A living person's full
name is also taken out of the notes of other people, and ids are replaced,
because in a vault the id can be the name of the file.
"""

from __future__ import annotations

import html
import json
import re
from datetime import date
from pathlib import Path

from . import check, model, questions

TEMPLATE = Path(__file__).with_name("page_template.html")
HIDDEN_NAME = "Living"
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


def _scrubber(tree: model.Tree, living: str):
    """Return a function that takes the full names of living people out of a text."""
    names = {p.name.strip() for p in tree.people.values() if p.living and len(p.name.split()) > 1}
    if living == "names" or not names:
        return lambda text: text or ""
    longest_first = sorted(names, key=len, reverse=True)
    words = (r"[\s_]+".join(re.escape(w) for w in re.split(r"[\s_]+", name)) for name in longest_first)
    pattern = re.compile(r"(?<!\w)(?:" + "|".join(words) + r")(?!\w)", re.IGNORECASE)
    return lambda text: pattern.sub("a living relative", text or "")


def _in_order(event: model.Event):
    """Birth first, burial last, and everything between by date. Undated facts follow."""
    ends = {"birth": 0, "baptism": 1, "christening": 1, "death": 3, "burial": 4, "cremation": 4}
    when = (event.date.earliest or event.date.latest) if event.date else None
    return ends.get(event.kind, 2), when is None, when or date.min


def _events(person: model.Person, clean, partner_living: bool) -> list[dict]:
    rows = []
    for event in sorted(person.events, key=_in_order):
        if partner_living and event.kind in SHARED_EVENTS:
            continue
        when = event.date.display if event.date else ""
        if not (when or event.place or event.note):
            continue
        rows.append(
            {
                "what": EVENT_WORDS.get(event.kind, event.kind.replace("_", " ").capitalize()),
                "when": when,
                "where": clean(event.place),
                "note": clean(event.note),
                "sources": [clean(source) for source in event.sources],
            }
        )
    return rows


def page_data(tree: model.Tree, title: str | None = None, living: str = "hide") -> dict:
    """Everything the page shows, with living people already removed."""
    if living not in ("hide", "names"):
        raise ValueError("living must be 'hide' or 'names'")

    traces = check.trace(tree)
    clean = _scrubber(tree, living)
    alias = {pid: f"p{number}" for number, pid in enumerate(traces)}

    def shown_name(pid: str) -> str:
        person = tree.people.get(pid)
        if person is None:
            return "Unknown"
        if person.living and living == "hide":
            return HIDDEN_NAME
        return person.name or "Name unknown"

    people = {}
    for pid, spot in traces.items():
        person = tree.people[pid]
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
            step = {"id": alias[link.parent], "role": link.role, "kind": link.kind,
                    "tier": "known" if link.known else link.tier}
            # The reasons and sources of a living person's own birth stay private.
            if not person.living:
                step.update(
                    reason=clean(link.reason),
                    sources=[clean(source) for source in link.sources],
                    settle=clean(link.settle),
                )
            card["parents"].append(step)
        if not person.living:
            partner_living = any(tree.people[s].living for s in person.spouses if s in tree.people)
            card.update(
                years=person.years,
                events=_events(person, clean, partner_living),
                notes=[clean(note) for note in person.notes],
                sources=[clean(source) for source in person.sources],
                spouses=[shown_name(s) for s in person.spouses if s in tree.people],
                children=[shown_name(c) for c in person.children if c in tree.people],
            )
        people[alias[pid]] = card

    steps = []
    for weak in check.weak_steps(tree):
        child = tree.people[weak.child]
        steps.append(
            {
                "child": alias[weak.child],
                "parent": alias[weak.parent],
                "tier": weak.tier,
                "behind": len(weak.behind),
                "reason": "" if child.living else clean(weak.reason),
                "settle": "" if child.living else clean(weak.settle),
            }
        )

    ancestors = [pid for pid in traces if pid != tree.root]
    proved = [pid for pid in ancestors if traces[pid].supported]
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
            "generations": max((t.generation for t in traces.values()), default=1),
        },
    }


def render(tree: model.Tree, title: str | None = None, living: str = "hide") -> str:
    data = page_data(tree, title=title, living=living)
    # "</script>" or "<!--" inside a note must not end the data block early.
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    blob = blob.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    blob = blob.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    page = TEMPLATE.read_text(encoding="utf-8")
    page = page.replace("{{TITLE}}", html.escape(data["title"]))
    return page.replace("{{DATA}}", blob)
