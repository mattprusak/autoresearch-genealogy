"""Make a short, printable interview sheet from gaps in a family tree."""

from __future__ import annotations

from collections import Counter, defaultdict, deque

from . import i18n
from .check import trace, weak_steps
from .model import Person, Tree, normalize
from .private import Living

INTRO = i18n.QUESTION_INTRO["en"]
CLOSING = i18n.QUESTION_CLOSING["en"]


def _conflict(person: Person, subject, tmpl):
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
        return tmpl["birthday_conflict"].format(y1=years[0], y2=years[1], subject=subject)


def _topics(person, tree, subject, weak, tmpl):
    conflict = _conflict(person, subject, tmpl)
    if conflict:
        yield "birthday", conflict
    if weak:
        word = {"F": tmpl["child_f"], "M": tmpl["child_m"]}.get((person.sex or "").upper()[:1], tmpl["child_u"])
        yield "parentage", tmpl["parentage"].format(subject=subject, child_word=word, parent=weak)
    female = (person.sex or "").upper().startswith("F")
    if female and (not person.surname or any(
            normalize(person.surname) == normalize(tree.people[s].surname or "")
            for s in person.spouses if not tree.people[s].living)):
        yield "maiden", tmpl["maiden"].format(subject=subject)
    if not person.parents:
        yield "parents", tmpl["parents_none"].format(subject=subject)
    elif len(person.parents) == 1:
        role = {"father": tmpl["other_mother"], "mother": tmpl["other_father"]}.get(
            person.parents[0].role, tmpl["other_parent"])
        yield "parents", tmpl["parents_one"].format(subject=subject, other_parent=role)
    if person.first("emigration") or person.first("immigration"):
        yield "migration", tmpl["migration"].format(subject=subject)
    elif not person.birth or not person.birth.place:
        yield "birthplace", tmpl["birthplace"].format(subject=subject)
    if not person.first("occupation"):
        yield "work", tmpl["work"].format(subject=subject)
    if not person.burial or not person.burial.place:
        yield "burial", tmpl["burial"].format(subject=subject)
    siblings = {s for link in person.parents for s in tree.people[link.parent].children if s != person.id}
    if not siblings or any(tree.people[s].name == "Name unknown" for s in siblings):
        yield "siblings", tmpl["siblings"].format(subject=subject)
    yield "papers", tmpl["papers"].format(subject=subject)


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


def questions(tree: Tree, maximum: int = 12, lang: str = "en") -> list[str]:
    """Include the three closing questions in the limit. Use each topic once per person."""
    i18n.check_lang(lang)
    tmpl = i18n.QUESTION_TEMPLATES[lang]
    closing = i18n.QUESTION_CLOSING[lang]
    spots = trace(tree, max_generation=6)
    living = Living(tree)
    eligible = {pid: name for pid, spot in spots.items()
                if 3 <= spot.generation <= 6 and _deceased(tree.people[pid])
                and (name := living.name(tree.people[pid]))}
    evidence = {}
    for step in weak_steps(tree):
        if step.child in eligible and step.parent in eligible:
            evidence.setdefault(step.child, eligible[step.parent])
    candidates = {}
    for pid in spots:
        if pid in eligible:
            person = tree.people[pid]
            rel = i18n.relationship(spots[pid].generation, person.sex, lang)
            if lang == "en":
                rel = rel.lower()
            who = ", ".join(filter(None, [rel, i18n.format_years(person, lang)]))
            topics = _topics(person, tree, eligible[pid], evidence.get(pid), tmpl)
            candidates[pid] = {topic: f"{text} ({who})" for topic, text in topics}

    priorities = ("parentage", "birthday", "maiden", "migration")
    used = Counter()
    chosen = []
    limit = maximum - len(closing)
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
    return result + closing[:max(0, maximum)]


def render(items: list[str], lang: str = "en") -> str:
    intro = i18n.QUESTION_INTRO[i18n.check_lang(lang)]
    return "\n".join(intro) + "\n\n" + "".join(f"{i}. {item}\n\n" for i, item in enumerate(items, 1))
