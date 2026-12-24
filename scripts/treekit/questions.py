"""Make a short, printable interview sheet from gaps in a family tree."""

from __future__ import annotations

from collections import Counter, defaultdict, deque

from .check import trace, weak_steps
from .model import Person, Tree, normalize, relationship
from .private import Living

INTRO = [
    "Ask permission before you record.",
    "Write down who said it and when. Family memory gives us clues to check against records.",
    "The words in brackets say who the person is to the start of this tree.",
]
CLOSING = [
    "What family story would you like the next generation to remember?",
    "Which object in the family has a story, and who has it now?",
    "Is there a photograph we could look at together and write the names on?",
]


def _conflict(person: Person, subject):
    # Never quote free text from a date field or note in an interview sheet.
    years = []
    for event in person.events:
        when = event.date
        if event.kind == "birth" and when and when.earliest and when.latest:
            if when.earliest.year == when.latest.year or " or " in when.display:
                for year in (when.earliest.year, when.latest.year):
                    if year not in years:
                        years.append(year)
    if len(years) > 1:
        return f"The file gives {years[0]} and {years[1]} for {subject}’s birth. Do you remember a birthday?"


def _topics(person, tree, weak):
    subject = person.name
    conflict = _conflict(person, subject)
    if conflict:
        yield "birthday", conflict
    if weak:
        word = {"F": "daughter", "M": "son"}.get((person.sex or "").upper()[:1], "child")
        yield "parentage", f"What makes us think {subject} was the {word} of {weak.name}?"
    female = (person.sex or "").upper().startswith("F")
    if female and (not person.surname or any(
            normalize(person.surname) == normalize(tree.people[s].surname or "")
            for s in person.spouses if not tree.people[s].living)):
        yield "maiden", f"What was {subject}’s last name before she married?"
    if not person.parents:
        yield "parents", f"What do you remember hearing about {subject}’s parents?"
    elif len(person.parents) == 1:
        role = {"father": "mother", "mother": "father"}.get(person.parents[0].role, "other parent")
        yield "parents", f"Do you remember the name of {subject}’s {role}?"
    if person.first("emigration") or person.first("immigration"):
        yield "migration", f"What town did {subject} live in before leaving the country?"
    elif not person.birth or not person.birth.place:
        yield "birthplace", f"What town was {subject} born in?"
    if not person.first("occupation"):
        yield "work", f"What did {subject} do for work?"
    if not person.burial or not person.burial.place:
        yield "burial", f"Where is {subject} buried?"
    siblings = {s for link in person.parents for s in tree.people[link.parent].children if s != person.id}
    if not siblings or any(tree.people[s].name == "Name unknown" for s in siblings):
        yield "siblings", f"What were the names of {subject}’s brothers and sisters, if any?"
    yield "papers", f"Who might have {subject}’s letters, family Bible or other papers?"


def _by_line(candidates, spots):
    lines = defaultdict(deque)
    for pid in candidates:
        lines[spots[pid].via[1]].append(pid)
    while lines:
        for side in list(lines):
            yield lines[side].popleft()
            if not lines[side]:
                del lines[side]


def _deceased(person):
    # An undated distant relative may simply have an incomplete entry.
    return not person.living and (person.life_status == "deceased" or any(
        event.kind in ("death", "burial", "cremation")
        or (event.date and (event.date.earliest or event.date.latest))
        for event in person.events))


def questions(tree: Tree, maximum: int = 12) -> list[str]:
    """Include the three closing questions in the limit. Use each topic once per person."""
    spots = trace(tree, max_generation=6)
    living = Living(tree)
    # "Mother of Robin Example" can stand where a name should be.
    eligible = {pid for pid, spot in spots.items()
                if 3 <= spot.generation <= 6 and _deceased(tree.people[pid])
                and not living.named_in(tree.people[pid].name, [pid])}
    evidence = {}
    for step in weak_steps(tree):
        if step.child in eligible and step.parent in eligible:
            evidence.setdefault(step.child, tree.people[step.parent])
    candidates = {}
    for pid in spots:
        if pid in eligible:
            person = tree.people[pid]
            who = ", ".join(filter(None, [relationship(spots[pid].generation, person.sex), person.years]))
            candidates[pid] = {topic: f"{text} ({who})" for topic, text in _topics(person, tree, evidence.get(pid))}

    priorities = ("parentage", "birthday", "maiden", "migration")
    used = Counter()
    chosen = []
    limit = maximum - len(CLOSING)
    while candidates and len(chosen) < limit:
        for generation in range(3, 7):
            group = [pid for pid in candidates if spots[pid].generation == generation]
            # Keep the leading research question and concrete clues ahead of
            # generic gaps, while alternating sides within the generation.
            group.sort(key=lambda pid: next((i for i, topic in enumerate(priorities)
                                             if topic in candidates[pid]), len(priorities)))
            for pid in _by_line(group, spots):
                if len(chosen) >= limit:
                    break
                topics = candidates[pid]
                topic = min(topics, key=lambda t: (t not in priorities, used[t]))
                chosen.append((generation, topics.pop(topic)))
                used[topic] += 1
                if topic == "birthday" and "parentage" in topics and len(chosen) < limit:
                    chosen.append((generation, topics.pop("parentage")))
                    used["parentage"] += 1
                if not topics:
                    del candidates[pid]

    result = [prompt for _, prompt in sorted(chosen, key=lambda row: row[0])]
    return result + CLOSING[:max(0, maximum)]


def render(items: list[str]) -> str:
    return "\n".join(INTRO) + "\n\n" + "".join(f"{i}. {item}\n\n" for i, item in enumerate(items, 1))
