"""Draw a reproducible random sample of strong_signal parent links for Blind Record Check.

This module prepares the draw and separates the organizer key from the blind
reader packet. It does not inspect, locate or verify document images on disk:
a citation string in ``link.sources`` does not prove that a scan exists or is
readable. Without ``available_pairs``, the draw is a preliminary sample of
cited links, not a final unbiased Blind Record Check sample. Pass
``available_pairs`` after confirming which candidate links have accessible
document images. Drawing a sample prepares a check; it is not an audit itself.

Living and possibly living people (both child and parent, using ``person.living``
from ``treekit.model``) and steps marked ``known`` are always excluded.
"""

from __future__ import annotations

import json
import random
import re
import secrets
from dataclasses import dataclass
from pathlib import Path

from .model import TIERS, Tree

DEFAULT_SAMPLE_SIZE = 20
_PRELIMINARY_POOL_RULE = (
    "non-living strong_signal parent links with at least one non-placeholder citation "
    "(preliminary sample; image availability not verified)"
)
_CONFIRMED_POOL_RULE = (
    "non-living strong_signal parent links with at least one non-placeholder citation "
    "that are also listed in the organizer-confirmed available list"
)
_ORGANIZER_WARNING = (
    "Organizer key only: contains expected names, years, relationships and citations. "
    "Do not share this output with the blind reader."
)
_PRELIMINARY_IMAGE_NOTE = (
    "Preliminary sample only: a citation does not prove that a document image exists or is readable. "
    "Image availability was not verified. Do not drop missing images after drawing; confirm image "
    "availability first and re-draw with --available."
)
_CONFIRMED_IMAGE_NOTE = (
    "Image availability was supplied by the organizer via --available; this tool did not inspect "
    "image files on disk."
)
_INDEPENDENCE_NOTE = (
    "The sampling unit is a parent link. Two links may share the same document, so treat shared "
    "records as non-independent when interpreting results."
)
_NOT_AUDIT_NOTE = (
    "Drawing a sample prepares a Blind Record Check; it is not an audit or proof of accuracy."
)
_BLIND_NOTICE = (
    "This packet intentionally omits expected names, dates, relationships and source titles. "
    "Replace each image placeholder with a neutrally named copy before sharing."
)
_BLIND_INSTRUCTIONS = (
    "Read the specified entry from the attached image. "
    "Write exact words first and meaning second. "
    "Mark every word you are not sure of. "
    "The organizer may add a record-specific neutral question manually if needed."
)
_QUESTION_TEMPLATE = (
    "Transcribe the specified entry. Identify the people, dates, places and relationships "
    "explicitly stated in the record. Mark uncertain readings."
)
_PLACEHOLDER_CITATIONS = frozenset({
    "tbd",
    "todo",
    "unknown",
    "unk",
    "none",
    "nil",
    "null",
    "n/a",
    "na",
    "source",
    "citation",
    "pending",
    "placeholder",
    "missing",
    "unverified",
})
_BRACKET_PLACEHOLDER = re.compile(r"\[(?!\[)[^\]]*\]")
_PUNCTUATION_ONLY = re.compile(r"[\W_]+")


@dataclass(frozen=True)
class CandidateItem:
    child_id: str
    child_name: str
    child_years: str
    parent_id: str
    parent_name: str
    parent_years: str
    role: str
    kind: str
    tier: str
    sources: list[str]
    citation_status: str
    image_status: str


@dataclass(frozen=True)
class SampleItem:
    test_id: str
    child_id: str
    child_name: str
    child_years: str
    parent_id: str
    parent_name: str
    parent_years: str
    role: str
    kind: str
    tier: str
    sources: list[str]
    citation_status: str
    image_status: str


@dataclass(frozen=True)
class SampleReport:
    seed: str
    requested_size: int
    source_path: str
    pool_mode: str
    pool_rule: str
    strong_total: int
    excluded_living: int
    excluded_known: int
    without_citations: int
    excluded_unavailable: int
    with_citations: int
    candidate_pool: int
    shortfall: int
    image_verification: str
    notes: list[str]
    candidates: list[CandidateItem]
    sample: list[SampleItem]


def _is_placeholder_source(value: str) -> bool:
    """Return True for unambiguous placeholder strings without changing model grading."""
    text = value.strip()
    if not text:
        return True
    if _BRACKET_PLACEHOLDER.fullmatch(text) or _PUNCTUATION_ONLY.fullmatch(text):
        return True
    normalized = text.rstrip(".").strip().casefold()
    return normalized in _PLACEHOLDER_CITATIONS


def _clean_sources(sources: list[str]) -> list[str]:
    """Return sorted, deduplicated citation strings excluding unambiguous placeholders."""
    cleaned = {
        text.strip()
        for text in sources
        if text and not _is_placeholder_source(text)
    }
    return sorted(cleaned)


def _candidate_key(item: CandidateItem) -> tuple[str, str, str, str, tuple[str, ...]]:
    return (item.child_id, item.parent_id, item.role, item.kind, tuple(item.sources))


def load_available_pairs(path: Path) -> set[tuple[str, str]]:
    """Load organizer-confirmed (child_id, parent_id) pairs from a JSON file.

    Accepts either an organizer report object containing a ``candidates`` list
    or a JSON list of ``{"child_id": ..., "parent_id": ...}`` objects.
    """
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Could not read JSON from {path.name}: {exc.msg}.") from exc

    if isinstance(raw, dict) and isinstance(raw.get("candidates"), list):
        entries = raw["candidates"]
    elif isinstance(raw, list):
        entries = raw
    else:
        raise ValueError(
            f"{path.name} must contain a JSON list of child_id/parent_id objects "
            "or an organizer JSON object with a candidates list."
        )

    pairs: set[tuple[str, str]] = set()
    for index, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            raise ValueError(f"Entry {index} in {path.name} must be a JSON object.")
        child_id = entry.get("child_id")
        parent_id = entry.get("parent_id")
        if not isinstance(child_id, str) or not child_id.strip() or not isinstance(parent_id, str) or not parent_id.strip():
            raise ValueError(f"Entry {index} in {path.name} must include non-empty child_id and parent_id strings.")
        pairs.add((child_id.strip(), parent_id.strip()))
    return pairs


def draw_sample(
    tree: Tree,
    *,
    size: int = DEFAULT_SAMPLE_SIZE,
    seed: str | int | None = None,
    available_pairs: set[tuple[str, str]] | None = None,
) -> SampleReport:
    """Build the eligible strong_signal pool and draw a reproducible sample without mutating ``tree``."""
    if size < 1:
        raise ValueError("Choose at least one step with --size.")

    confirmed_mode = available_pairs is not None
    pool_mode = "confirmed_available" if confirmed_mode else "preliminary_cited"
    pool_rule = _CONFIRMED_POOL_RULE if confirmed_mode else _PRELIMINARY_POOL_RULE
    image_verification = "organizer_confirmed" if confirmed_mode else "not_performed"
    image_status = "organizer_confirmed" if confirmed_mode else "unverified"

    effective_seed = str(secrets.randbits(32)) if seed is None else str(seed)
    strong_total = 0
    excluded_living = 0
    excluded_known = 0
    without_citations = 0
    excluded_unavailable = 0
    matched_available: set[tuple[str, str]] = set()
    candidates: list[CandidateItem] = []

    for person in tree.people.values():
        for link in person.parents:
            if link.tier != TIERS[0]:
                continue
            parent = tree.people.get(link.parent)
            if parent is None:
                continue
            strong_total += 1
            if person.living or parent.living:
                excluded_living += 1
                continue
            if link.known:
                excluded_known += 1
                continue
            sources = _clean_sources(link.sources)
            if not sources:
                without_citations += 1
                continue
            pair = (person.id, parent.id)
            if available_pairs is not None:
                if pair not in available_pairs:
                    excluded_unavailable += 1
                    continue
                matched_available.add(pair)
            candidates.append(CandidateItem(
                child_id=person.id,
                child_name=person.name,
                child_years=person.years,
                parent_id=parent.id,
                parent_name=parent.name,
                parent_years=parent.years,
                role=link.role,
                kind=link.kind,
                tier=link.tier,
                sources=sources,
                citation_status="cited",
                image_status=image_status,
            ))

    # Canonical sort guarantees identical pools and draws regardless of input record order.
    candidates.sort(key=_candidate_key)
    pool_size = len(candidates)
    draw_count = min(size, pool_size)
    rng = random.Random(effective_seed)
    chosen = rng.sample(candidates, draw_count) if draw_count else []
    width = max(2, len(str(draw_count)))

    items = [
        SampleItem(
            test_id=f"test-{index:0{width}d}",
            child_id=candidate.child_id,
            child_name=candidate.child_name,
            child_years=candidate.child_years,
            parent_id=candidate.parent_id,
            parent_name=candidate.parent_name,
            parent_years=candidate.parent_years,
            role=candidate.role,
            kind=candidate.kind,
            tier=candidate.tier,
            sources=list(candidate.sources),
            citation_status=candidate.citation_status,
            image_status=candidate.image_status,
        )
        for index, candidate in enumerate(chosen, 1)
    ]

    shortfall = max(0, size - pool_size)
    notes = [
        _ORGANIZER_WARNING,
        _CONFIRMED_IMAGE_NOTE if confirmed_mode else _PRELIMINARY_IMAGE_NOTE,
        _INDEPENDENCE_NOTE,
        _NOT_AUDIT_NOTE,
    ]
    if without_citations:
        noun = "step" if without_citations == 1 else "steps"
        verb = "was" if without_citations == 1 else "were"
        notes.append(
            f"{without_citations} non-living strong_signal {noun} had no non-placeholder citation "
            f"attached and {verb} excluded from the pool."
        )
    if available_pairs is not None:
        unmatched = len(available_pairs - matched_available)
        if unmatched:
            noun = "entry" if unmatched == 1 else "entries"
            notes.append(
                f"{unmatched} {noun} in --available did not match any eligible non-living cited "
                "strong_signal step and were ignored."
            )
    if shortfall:
        if pool_size == 0:
            notes.append("No eligible strong_signal steps were available in the pool.")
        else:
            noun = "step" if pool_size == 1 else "steps"
            notes.append(
                f"Only {pool_size} eligible strong_signal {noun} were available for requested size {size}."
            )

    return SampleReport(
        seed=effective_seed,
        requested_size=size,
        source_path=tree.source_path,
        pool_mode=pool_mode,
        pool_rule=pool_rule,
        strong_total=strong_total,
        excluded_living=excluded_living,
        excluded_known=excluded_known,
        without_citations=without_citations,
        excluded_unavailable=excluded_unavailable,
        with_citations=pool_size + excluded_unavailable,
        candidate_pool=pool_size,
        shortfall=shortfall,
        image_verification=image_verification,
        notes=notes,
        candidates=candidates,
        sample=items,
    )


def blind_packet(report: SampleReport) -> dict[str, object]:
    """Build a neutral reader packet with no expected names, dates, relationships or citations."""
    return {
        "purpose": "Blind Record Check reader packet",
        "notice": _BLIND_NOTICE,
        "instructions": _BLIND_INSTRUCTIONS,
        "question_template": _QUESTION_TEMPLATE,
        "items": [
            {
                "test_id": item.test_id,
                "image_file": f"{item.test_id}.<ext>",
                "entry_location": "",
                "question": "",
                "exact_transcription": "",
                "uncertain_words": "",
                "reading": "",
            }
            for item in report.sample
        ],
    }


def _person_label(name: str, pid: str, years: str) -> str:
    return f"{name} ({pid}, {years})" if years else f"{name} ({pid})"


def render_organizer(report: SampleReport) -> str:
    """Render the organizer key with parameters, full candidate pool and sampled steps."""
    lines = [
        "Blind Record Check Sample (Organizer Key)",
        "",
        *report.notes,
        "",
        "Parameters and pool",
        f"  Seed: {report.seed}",
        f"  Pool mode: {report.pool_mode}",
        f"  Requested size: {report.requested_size}",
        f"  Sampled: {len(report.sample)}",
        f"  Shortfall: {report.shortfall}",
        f"  Strong signal links in tree: {report.strong_total}",
        f"  Excluded (living or possibly living): {report.excluded_living}",
        f"  Excluded (taken as known): {report.excluded_known}",
        f"  Excluded (no non-placeholder citation): {report.without_citations}",
    ]
    if report.pool_mode == "confirmed_available":
        lines.append(f"  Excluded (not in --available): {report.excluded_unavailable}")
    lines.extend([
        f"  Eligible pool: {report.candidate_pool}",
        f"  Image verification: {report.image_verification}",
        "",
        f"Candidate pool ({len(report.candidates)})",
    ])
    if not report.candidates:
        lines.append("  No eligible candidates were found.")
    else:
        for candidate in report.candidates:
            kind = "" if candidate.kind in ("birth", "unknown") else f"{candidate.kind} "
            child = _person_label(candidate.child_name, candidate.child_id, candidate.child_years)
            parent = _person_label(candidate.parent_name, candidate.parent_id, candidate.parent_years)
            lines.append(f"  - {child} to {kind}{candidate.role} {parent} [{candidate.image_status}]")

    lines.extend(["", "Selected steps"])
    if not report.sample:
        lines.append("  No eligible steps were drawn.")
        return "\n".join(lines)

    for item in report.sample:
        kind = "" if item.kind in ("birth", "unknown") else f"{item.kind} "
        child = _person_label(item.child_name, item.child_id, item.child_years)
        parent = _person_label(item.parent_name, item.parent_id, item.parent_years)
        lines.append(f"  {item.test_id}: {child} to {kind}{item.role} {parent} [{item.tier}]")
        lines.append(f"    Citations: {'; '.join(item.sources)}")
        lines.append(f"    Image status: {item.image_status}")
    return "\n".join(lines)


def render_blind(report: SampleReport) -> str:
    """Render the neutral Markdown packet for the blind reader."""
    packet = blind_packet(report)
    lines = [
        "# Blind Record Check Reader Packet",
        "",
        str(packet["notice"]),
        "",
        "## Instructions",
        "",
        str(packet["instructions"]),
        "",
        f"Question template: {packet['question_template']}",
        "",
    ]
    if not report.sample:
        lines.append("No test items were included in this packet.")
        return "\n".join(lines)

    for item in report.sample:
        lines.extend([
            f"## {item.test_id}",
            "",
            f"- Image file: `{item.test_id}.<ext>`",
            "- Entry location: ",
            "- Question: ",
            "- Exact transcription: ",
            "- Uncertain words: ",
            "- Reading (people, dates, places, relationships): ",
            "",
        ])
    return "\n".join(lines).rstrip()
