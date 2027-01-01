"""Check family relationships and rank the steps that need evidence."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from heapq import heappop, heappush
from itertools import count

from .dates import DateValue
from .model import TIERS, ParentLink, Person, Tree, is_tree_source, normalize


@dataclass
class Trace:
    person: str
    generation: int
    strength: str
    via: list[str]
    appearances: int
    supported: bool = True
    documented: bool = True


@dataclass
class WeakStep:
    child: str
    parent: str
    tier: str
    reason: str
    settle: str | None
    behind: list[str] = field(default_factory=list)
    role: str = "parent"
    kind: str = "unknown"


@dataclass
class Problem:
    level: str
    code: str
    people: list[str]
    message: str
    fix: str


@dataclass
class Report:
    root: str
    root_name: str
    root_reason: str
    ancestors: int
    proved: int
    known: int
    known_steps: int
    rated: bool
    weak_steps: list[WeakStep]
    other_weak_steps: list[WeakStep]
    problems: list[Problem]
    mixups: list[tuple[str, str]]
    repeated: list[Trace]
    privacy: dict[str, int]
    warnings: list[str]
    family_links: list[dict[str, str]]


def _order(tree, starts):
    """Iterative DFS. Cut only back edges, remembering each cycle for review."""
    done, active, order, loops = set(), {}, [], {}
    for start in starts:
        if start in done:
            continue
        stack = [(start, iter(tree.people[start].parents))]
        active[start] = 0
        while stack:
            pid, links = stack[-1]
            link = next(links, None)
            if link is None:
                order.append(pid)
                done.add(pid)
                del active[pid]
                stack.pop()
            elif link.parent in active:
                loops[pid, link.parent] = [key for key, _ in stack[active[link.parent]:]]
            elif link.parent not in done and link.parent in tree.people:
                active[link.parent] = len(stack)
                stack.append((link.parent, iter(tree.people[link.parent].parents)))
    return reversed(order), loops


def _appearances(tree):
    order, loops = _order(tree, [tree.root])
    counts = defaultdict(int, {tree.root: 1})
    for pid in order:
        for link in tree.people[pid].parents:
            if (pid, link.parent) not in loops:
                counts[link.parent] += counts[pid]
    return counts


@dataclass
class _Route:
    person: str
    generation: int
    strength: str
    previous: _Route | None
    first_weak: ParentLink | None
    documented: bool = False

    def path(self):
        route, ids = self, []
        while route:
            ids.append(route.person)
            route = route.previous
        return ids[::-1]


def _routes(tree):
    """Visit stronger routes first. Ties among available routes use fewer
    steps, then file order. A person with a strong route never passes a
    redundant weak step on to their own parents.

    A route stores its predecessor instead of copying the whole line at each
    step. Expand a person only once, even with cousin marriage or a cycle.
    """
    best = {}
    serial = count()
    start = _Route(tree.root, 1, TIERS[0], None, None)
    pending = [(0, 1, next(serial), start)]
    while pending:
        rank, generation, _, route = heappop(pending)
        if route.person in best:
            continue
        best[route.person] = route
        for link in tree.people[route.person].parents:
            if link.parent in best or link.parent not in tree.people:
                continue
            tier = TIERS.index(link.tier)
            strength = max(rank, tier)
            weak = route.first_weak or (link if tier > tree.passing else None)
            following = _Route(link.parent, generation + 1, TIERS[strength], route, weak)
            heappush(pending, (strength, generation + 1, next(serial), following))
    # A record on any good line counts, whichever family comes first in the file.
    for route in best.values():
        if route.first_weak is None:
            for link in tree.people[route.person].parents:
                if link.parent in best and not link.known and TIERS.index(link.tier) <= tree.passing:
                    best[link.parent].documented = True
    return best


def _spot(pid, route, appearances):
    return Trace(pid, route.generation, route.strength, route.path(), appearances,
                 route.first_weak is None, route.documented)


def trace(tree: Tree, *, max_generation: int | None = None) -> dict[str, Trace]:
    """Return each best line, optionally skipping long paths an interview won't use."""
    counts = _appearances(tree)
    return {pid: _spot(pid, r, counts[pid]) for pid, r in _routes(tree).items()
            if max_generation is None or r.generation <= max_generation}


def _weak(link: ParentLink) -> WeakStep:
    return WeakStep(link.child, link.parent, link.tier, link.reason, link.settle, role=link.role, kind=link.kind)


def _steps(routes):
    groups = {}
    for pid, route in routes.items():
        link = route.first_weak
        if link:
            key = (link.child, link.parent)
            if key not in groups:
                groups[key] = _weak(link)
            groups[key].behind.append(pid)
    return sorted(groups.values(), key=lambda step: -len(step.behind))


def weak_steps(tree: Tree) -> list[WeakStep]:
    return _steps(_routes(tree))


def _span(person: Person, kind: str) -> DateValue | None:
    """Keep all possible readings when two records disagree about a date."""
    dates = [e.date for e in person.events if e.kind == kind and e.date]
    if len(dates) <= 1:
        return dates[0] if dates else None
    lo = min(d.earliest for d in dates) if all(d.earliest for d in dates) else None
    hi = max(d.latest for d in dates) if all(d.latest for d in dates) else None
    return DateValue("", lo, hi, False, "")


def _age(born: date, when: date) -> int:
    birthday_ahead = (when.month, when.day) < (born.month, born.day)
    return when.year - born.year - birthday_ahead


_TREE_FILLER = re.compile(r"^(?:and|or|also|plus|copied from|taken from|from|see)\s+", re.I)
_CITE_QUALIFIER = re.compile(
    r"(?:\d{4}"
    r"|p(?:p)?\.?\s*\d+[a-z]?(?:\s*[-\u2013]\s*\d+[a-z]?)?"
    r"|vol\.?\s*(?:\d+|[ivxlcdm]+)"
    r"|entry\s*\d+[a-z]?"
    r"|no\.?\s*\d+[a-z]?"
    r"|fol(?:io)?\.?\s*\d+[rv]?(?:\s*[-\u2013]\s*\d+[rv]?)?)",
    re.I,
)


def _is_tree_only_citation(part: str) -> bool:
    """Match a citation conservatively only when the whole item names an online tree."""
    cleaned = re.sub(r"\[\[([^\]]+)\]\]", r"\1", part)
    return is_tree_source(cleaned.replace("_", " "), whole=True)


def _all_tree_sources(sources: list[str]) -> bool:
    """Return True only when every cited item is clearly an online family tree."""
    if not sources:
        return False
    has_tree = False
    for source in sources:
        parts = re.split(r"\s*;\s*|\s*<br\s*/?>\s*|\s*,\s*|\s+(?:and|&)\s+", source, flags=re.I)
        parts = [p for p in (_TREE_FILLER.sub("", part.strip()).strip() for part in parts) if p]
        if not parts:
            return False
        for part in parts:
            if _is_tree_only_citation(part):
                has_tree = True
            elif not _CITE_QUALIFIER.fullmatch(part):
                return False
    return has_tree


def _before(a, b):
    return bool(a and b and a.latest and b.earliest and a.latest < b.earliest)


def _young(birth, event, age):
    return (birth and birth.earliest and event and event.latest
            and _age(birth.earliest, event.latest) < age)


def _old(birth, event, age):
    return (birth and birth.latest and event and event.earliest
            and _age(birth.latest, event.earliest) > age)


def problems(tree: Tree) -> list[Problem]:
    found = []
    births = {pid: _span(p, "birth") for pid, p in tree.people.items()}
    deaths = {pid: _span(p, "death") for pid, p in tree.people.items()}
    by_mother = defaultdict(list)

    def add(level, code, people, message, fix):
        found.append(Problem(level, code, people, message, fix))

    _, cycles = _order(tree, tree.people)
    for cycle in cycles.values():
        add("error", "cycle", cycle, "This line makes someone their own ancestor.",
            "Follow the parent links in order and correct the one that leads back.")
    for child, parent in tree.rejected:
        add("note", "disproven", [child, parent], "The file marks this parent link as disproven.",
            "It is left out of the ancestor count. Check the research notes before restoring it.")

    for pid, person in tree.people.items():
        birth, death = births[pid], deaths[pid]
        if _before(death, birth):
            add("error", "death_before_birth", [pid], "Death comes before birth.",
                "Check both years and whether the records belong to the same person.")
        if _old(birth, death, 105):
            add("warning", "long_life", [pid], "This person appears to have lived past 105.",
                "Compare the birth and death records for people with the same name.")
        for event in person.events:
            if not event.date or event.kind in ("birth", "death"):
                continue
            if _before(event.date, birth):
                add("error", "event_before_birth", [pid],
                    f"The {event.kind} date comes before birth.", "Check the event date and the person's identity.")
            if event.kind == "burial" and _before(event.date, death):
                add("error", "burial_before_death", [pid], "Burial comes before death.",
                    "Check the dates in the burial register and death record.")
            if event.kind == "marriage" and not _before(event.date, birth) and _young(birth, event.date, 14):
                add("warning", "early_marriage", [pid], "This person appears to have married before age 14.",
                    "Check the marriage entry for the couple's names and ages.")

        for link in person.parents:
            if link.parent not in tree.people:
                continue
            pair = [pid, link.parent]
            if not link.known and not person.living:
                if link.tier == "strong_signal" and not link.sources:
                    if link.from_table:
                        add("warning", "strong_without_source", pair,
                            "This parent link is marked strong, but no record is attached.",
                            "Attach the record that names this parent, or lower the tier until one is found.")
                elif link.tier in ("strong_signal", "moderate_signal") and _all_tree_sources(link.sources):
                    label = link.tier.replace("_signal", "")
                    add("warning", "tree_only_evidence", pair,
                        f"This parent link is marked {label}, but cites only online family trees.",
                        "Multiple online trees can repeat one mistake. Check an original record or mark it speculative.")

        for link in person.parents:
            if link.kind not in ("birth", "unknown") or link.parent not in tree.people or not birth:
                continue
            parent = tree.people[link.parent]
            role = link.role
            if role == "parent":
                role = {"F": "mother", "M": "father"}.get((parent.sex or "").upper()[:1], "parent")
            pb, pd = births[parent.id], deaths[parent.id]
            pair = [pid, parent.id]
            if role == "mother":
                if _before(pd, birth):
                    add("error", "mother_died", pair, "The child was born after the mother's death.",
                        "Check the birth entry and whether a second marriage is missing.")
                if birth.earliest and birth.latest:
                    by_mother[parent.id].append((birth.earliest, birth.latest, pid))
            elif role == "father" and pd and pd.latest and birth.earliest and (birth.earliest - pd.latest).days > 300:
                add("error", "father_died", pair, "The child was born more than 300 days after the father's death.",
                    "Compare the birth record with the death entry and check the father's identity.")
            if _young(pb, birth, 12):
                add("error", "parent_under_12", pair, "The parent would have been under 12 at the birth.",
                    "Check both birth records and whether this was an adoption or a stepfamily.")
            elif _young(pb, birth, 16):
                add("warning", "parent_under_16", pair, "The parent appears to have been under 16 at the birth.",
                    "Check the ages and names in the birth record.")
            limit = {"mother": 50, "father": 75}.get(role)
            if limit and _old(pb, birth, limit):
                add("warning", "older_parent", pair, f"The {role} appears to have been over {limit} at the birth.",
                    "Check for another parent with a similar name.")

    for mother, siblings in by_mother.items():
        siblings.sort()
        for i, (first, last, pid) in enumerate(siblings):
            for j in range(i + 1, len(siblings)):
                other_first, other_last, other = siblings[j]
                if (other_first - first).days >= 240:
                    break
                if (other_first - last).days > 1 and (other_last - first).days < 240:
                    add("warning", "close_births", [pid, other, mother],
                        "These children of the same mother were born less than 240 days apart.",
                        "Look for a baptism date entered as a birth date or a duplicate child.")
    return sorted(found, key=lambda item: ("error", "warning", "note").index(item.level))


def _name_keys(name):
    """Block on the rest of the full name. Only one long word may differ."""
    words = normalize(name).split()
    if len(words) < 2 or any(not word.isalpha() or word == "unknown" for word in words):
        return
    aliases = {"katherine": "catherine", "kathryn": "catherine", "catharine": "catherine",
               "elisabeth": "elizabeth", "stephen": "steven", "john": "jon", "anne": "ann",
               "sara": "sarah", "claire": "clare", "reid": "reed"}
    words[0] = aliases.get(words[0], words[0])
    if words[-1] == "reid":
        words[-1] = "reed"
    yield " ".join(words)
    for i in (0, len(words) - 1):
        word = words[i]
        if 5 <= len(word) <= 32:
            for j in range(1, len(word)):
                yield " ".join(words[:i] + [word[:j] + word[j + 1:]] + words[i + 1:])


def mixups(tree: Tree) -> list[tuple[str, str]]:
    """Suggest candidates, never merge them or assume that either is wrong."""
    groups = defaultdict(list)
    pairs = []
    for pid, p in tree.people.items():
        birth, death = _span(p, "birth"), _span(p, "death")
        lo, hi = birth and birth.earliest, death and death.latest
        if not (lo or hi):
            continue
        start = lo.year if lo else hi.year - 110
        end = hi.year if hi else lo.year + 110
        seen = set()
        for key in dict.fromkeys(_name_keys(p.name)):
            for other, a, b in groups[key]:
                if other not in seen and start <= b and a <= end:
                    pairs.append((other, pid))
                    seen.add(other)
            groups[key].append((pid, start, end))
    return pairs


def _privacy(tree):
    counts = dict(living=0, exact_birth_dates=0, addresses=0, phones=0, emails=0, with_details=0)
    for p in tree.people.values():
        if p.living:
            counts["living"] += 1
            exact = any(e.kind == "birth" and e.date and e.date.exact_day for e in p.events)
            counts["exact_birth_dates"] += int(exact)
            counts["addresses"] += int("address" in p.contacts)
            counts["phones"] += int("phone" in p.contacts)
            counts["emails"] += int("email" in p.contacts)
            counts["with_details"] += int(exact or bool(p.contacts))
    return counts


def analyze(tree: Tree) -> Report:
    routes = _routes(tree)
    counts = _appearances(tree)
    repeated = [_spot(pid, r, counts[pid]) for pid, r in routes.items() if counts[pid] > 1]
    supported = [r for pid, r in routes.items() if r.first_weak is None and pid != tree.root]
    proved = sum(r.documented for r in supported)
    steps = _steps(routes)
    # A weak step can sit behind another one, or beside a stronger line to the same person.
    listed = {(step.child, step.parent) for step in steps}
    others = [_weak(link) for pid in routes for link in tree.people[pid].parents
              if link.parent in routes and TIERS.index(link.tier) > tree.passing
              and (pid, link.parent) not in listed]
    for step in steps + others:
        if tree.people[step.child].living or tree.people[step.parent].living:
            step.settle = None  # Free text can contain a living person's dates or address.
    family_links = [dict(child=pid, parent=link.parent, kind=link.kind)
                    for pid in routes for link in tree.people[pid].parents
                    if link.kind in ("adopted", "foster", "step") and link.parent in routes]
    known_steps = sum(link.known for pid in routes for link in tree.people[pid].parents)
    return Report(tree.root, tree.people[tree.root].name, tree.root_reason, len(routes) - 1,
                  proved, len(supported) - proved, known_steps, tree.rated, steps, others, problems(tree),
                  mixups(tree), repeated, _privacy(tree), tree.warnings, family_links)


def render(tree: Tree, report: Report, max_pairs: int = 10) -> str:
    """Print names and IDs. Do not interpolate dates, notes or source text."""
    def name(pid):
        return f"{tree.people[pid].name} ({pid})"

    def step_line(step):
        grade = step.tier.replace("_signal", "")
        kind = {"adopted": "adoptive ", "step": "step", "foster": "foster "}.get(step.kind, "")
        return f"{name(step.child)} to {kind}{step.role} {name(step.parent)} ({grade})"

    n, m, taken = report.ancestors, report.proved, report.known_steps
    left = n - m - report.known
    quality = "are all proved" if report.rated else "all have a source"
    lines = ["How much of this tree is proved" if report.rated else "How much of this tree has sources",
             f"You have {n} {'ancestor' if n == 1 else 'ancestors'} in this file.",
             f"{m} of them {'connects' if m == 1 else 'connect'} to you through steps that {quality}"
             + (", counting from the steps your family knows." if taken else ".")]
    if report.known:
        lines.append(f"{report.known} more {'is' if report.known == 1 else 'are'} known to your family, "
                     "but this file has no proof for them.")
    if taken:
        lines.append(f"{taken} {'step' if taken == 1 else 'steps'} from you or your parents "
                     f"{'is' if taken == 1 else 'are'} taken as known. A birth certificate settles each one.")
    if left:
        lines.append(f"The other {left} {'stands' if left == 1 else 'stand'} behind at least one "
                     + ("weaker step." if report.rated else "step without a good source."))
    if not report.rated:
        if any(link.sources for person in tree.people.values() for link in person.parents):
            lines.append("Nobody has rated the sources in this file, so this cannot say what is proved. "
                         "Open each source and check that it names both the child and the parent.")
    lines.extend(["", "Where the proof stops" if report.rated else "Where the sources stop"])
    if report.weak_steps:
        lines.append("Fix this one first")
        for i, step in enumerate(report.weak_steps, 1):
            size = len(step.behind)
            lines.append(f"{i}. {step_line(step)}")
            lines.append(f"   {size} {'ancestor depends' if size == 1 else 'ancestors depend'} on this step. {step.reason}")
            if i == 1:
                lines.append("   Look for a record that names the child and this parent together.")
    elif not n:
        lines.append("No parents are linked to this person.")
    elif report.other_weak_steps:
        lines.append("Every ancestor has at least one line without a weak step.")
    else:
        done = "No recorded step is weak." if report.rated else "Every recorded step has a source."
        lines.append(f"{done[:-1]}, apart from the ones taken as known." if taken else done)
    others = report.other_weak_steps
    if others:
        one = len(others) == 1
        lines.append(f"{len(others)} more weak {'step sits' if one else 'steps sit'} behind these or beside a better line."
                     if report.weak_steps else f"{len(others)} weak {'step runs' if one else 'steps run'} beside a better line.")
        lines.extend(f"  {step_line(step)}" for step in others[:max_pairs])
        if len(others) > max_pairs:
            lines.append(f"  {len(others) - max_pairs} more are left out here. Use --json to see them all.")
    if report.family_links:
        lines.append("These family links count too. Biological age checks do not apply to them.")
        for link in report.family_links:
            lines.append(f"  {name(link['child'])} to {name(link['parent'])} ({link['kind']})")

    lines.extend(["", "Problems"])
    for problem in report.problems:
        lines.append(f"{problem.level.capitalize()} for {', '.join(map(name, problem.people))}")
        lines.append(f"  {problem.message} {problem.fix}")
    if not report.problems:
        lines.append("No date or relationship problems found.")

    lines.extend(["", "Possible mix-ups"])
    if report.mixups:
        lines.append("These may be duplicate entries or different people whose records got mixed. Compare their records.")
        for a, b in report.mixups[:max_pairs]:
            lines.append(f"  {name(a)} and {name(b)}")
        if len(report.mixups) > max_pairs:
            left = len(report.mixups) - max_pairs
            lines.append(f"{left} more {'pair' if left == 1 else 'pairs'} omitted. Use --json to see them all.")
    else:
        lines.append("No likely matches found.")

    lines.extend(["", "People who appear on more than one line"])
    if report.repeated:
        lines.append("This is normal when relatives share ancestors. Each person counts only once above.")
        for item in report.repeated:
            lines.append(f"  {name(item.person)} appears on {item.appearances} lines.")
    else:
        lines.append("No repeated ancestors found.")

    counts = report.privacy
    living, details = counts["living"], counts["with_details"]
    lines.extend(["", "Before you share this file",
                  f"{living} {'person' if living == 1 else 'people'} may be living. "
                  f"{details} {'has' if details == 1 else 'have'} a full birth date or contact details on file.",
                  f"Exact birth dates ({counts['exact_birth_dates']}), addresses ({counts['addresses']}), "
                  f"phone numbers ({counts['phones']}), email addresses ({counts['emails']}).",
                  "Hide living people and check notes and attachments before sharing."])
    return "\n".join(lines)
