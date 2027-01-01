#!/usr/bin/env python3
"""Check local family records, plan an interview or make an offline page."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

# Run directly from a read-only download without creating cache files.
sys.dont_write_bytecode = True

from treekit import check, i18n, model, questions


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, f"{message}. Use --help to see an example.\n")


def _arguments(argv):
    parser = Parser(description=__doc__, epilog="Try family_tree.py check fixtures/example-family.ged")
    commands = parser.add_subparsers(dest="command", required=True)
    for command, help_text in (("check", "Find weak steps and possible mistakes."),
                               ("questions", "Prepare questions to ask relatives."),
                               ("page", "Make an offline family page."),
                               ("gedcom", "Export the tree as a GEDCOM 5.5.1 (UTF-8) file."),
                               ("sample", "Draw a reproducible random sample for Blind Record Check.")):
        sub = commands.add_parser(command, help=help_text, description=help_text)
        sub.add_argument("tree", metavar="TREE", type=Path, help="Your GEDCOM file or vault folder.")
        if command != "sample":
            sub.add_argument("--root", metavar="WHO", help="Start with this person's name or ID.")
        sub.add_argument("--out", metavar="FILE", type=Path, help="Save the result in this file.")
        if command not in ("page", "gedcom"):
            sub.add_argument("--json", action="store_true", help="Give the result as JSON.")
        if command == "check":
            sub.add_argument("--strict", action="store_true", help="Return exit code 1 for errors in the tree.")
        elif command == "questions":
            sub.add_argument("--max", type=int, default=12, metavar="N", help="Number of questions, including the last three.")
            sub.add_argument("--lang", choices=i18n.LANGS, default="en",
                             help="Language for the interview questions.")
        elif command == "sample":
            sub.add_argument("--seed", metavar="SEED",
                             help="Seed for reproducible sampling. Generated and recorded if omitted.")
            sub.add_argument("--size", type=int, default=20, metavar="N",
                             help="Maximum number of strong_signal steps to draw across the whole tree (default: 20).")
            sub.add_argument("--available", metavar="FILE", type=Path,
                             help="JSON file of organizer-confirmed child_id/parent_id pairs with accessible images.")
            sub.add_argument("--blind-out", metavar="FILE", type=Path,
                             help="Save a neutral reader packet without expected names, dates, relationships or citations.")
        elif command == "gedcom":
            sub.add_argument("--living", choices=("hide", "names", "exclude", "include"), default="hide",
                             help="How to handle living people (default: hide).")
            sub.add_argument("--min-tier", choices=model.TIERS, default="unsourced",
                             help="Leave out parent links weaker than this tier.")
            sub.add_argument("--notes", action="store_true",
                             help="Include free-text notes. Read them first, because they can mention living people.")
            sub.add_argument("--details", action="store_true",
                             help="Include jobs and sources when living people are left out. "
                                  "Read them first, because they can tell about living people.")
            sub.add_argument("--no-sources", action="store_true",
                             help="Omit source records and citations.")
            sub.add_argument("--no-status-notes", action="store_true",
                             help="Do not add evidence tier status/notes on parent links.")
            sub.add_argument("--transliterate", action="store_true",
                             help="Add a Latin alternate NAME (TYPE aka) for Cyrillic names to improve matching.")
        else:
            sub.add_argument("--title", help="Title for the family page.")
            sub.add_argument("--lang", choices=i18n.LANGS, default="en",
                             help="Language for the family page interface.")
            sub.add_argument("--living", choices=("hide", "names"), default="hide",
                             help="Hide living people or show only their names.")
            sub.add_argument("--details", action="store_true",
                             help="Show notes, jobs and sources too. Read them first, because they can tell about living people.")
    args = parser.parse_args(argv)
    if args.command == "questions" and args.max < 1:
        parser.error("Choose at least one question with --max")
    if args.command == "sample" and args.size < 1:
        parser.error("Choose at least one step with --size")
    return args


def _check_save_target(path, source, replaceable=lambda text: False):
    if path.exists():
        target = path.resolve()
        is_input = path.samefile(source)
        if source.is_dir():
            is_input |= target.suffix.casefold() == ".md" and target.is_relative_to(source.resolve())
            if target.is_file() and target.stat().st_nlink > 1:
                is_input |= any(note.is_file() and target.samefile(note) for note in source.rglob("*.md"))
        if is_input:
            raise ValueError("That would overwrite your tree. Choose a different file with --out.")
        if not path.is_file() or not replaceable(path.read_text(encoding="utf-8", errors="replace")):
            raise ValueError(f"{path.name} already exists and may hold your notes. "
                             "Choose a new name with --out, or move the old file first.")


def main(argv=None):
    args = _arguments(argv)
    try:
        tree = model.load(args.tree, getattr(args, "root", None))
        status, replaceable, gedcom_stats = 0, {}, None
        blind_out, blind_text = None, None
        sample_report = None
        if args.command == "page":
            from treekit.page import details_left_out, render, untouched

            # A family page that nobody edited holds no notes, so a new one may take its place.
            replaceable["replaceable"] = untouched

            text = render(tree, title=args.title, living=args.living, details=args.details, lang=args.lang)
            args.out = args.out or Path("family-page.html")
        elif args.command == "gedcom":
            from treekit.gedcom import GedcomOptions, export_gedcom

            options = GedcomOptions(
                living=args.living,
                include_sources=not args.no_sources,
                include_notes=args.notes,
                include_details=args.details,
                min_tier=args.min_tier,
                mark_unproven=not args.no_status_notes,
                transliterate=args.transliterate,
            )
            text, gedcom_stats = export_gedcom(tree, options)
        elif args.command == "sample":
            from treekit import sample

            if args.out and args.blind_out and args.out.resolve() == args.blind_out.resolve():
                raise ValueError("Choose different files for --out and --blind-out.")
            available_pairs = sample.load_available_pairs(args.available) if args.available else None
            sample_report = sample.draw_sample(
                tree,
                size=args.size,
                seed=args.seed,
                available_pairs=available_pairs,
            )
            if args.json:
                text = json.dumps(asdict(sample_report), ensure_ascii=False, indent=2)
            else:
                text = sample.render_organizer(sample_report)
            if args.blind_out:
                blind_out = args.blind_out
                if args.json:
                    blind_text = json.dumps(sample.blind_packet(sample_report), ensure_ascii=False, indent=2)
                else:
                    blind_text = sample.render_blind(sample_report)
        elif args.command == "check":
            report = check.analyze(tree)
            if args.strict and any(p.level == "error" for p in report.problems):
                status = 1
            if args.json:
                data = asdict(report)
                if not report.rated:
                    data["with_sources"] = data.pop("proved")  # Nothing is proved in a file without ratings.
                text = json.dumps(data, ensure_ascii=False, indent=2)
            else:
                text = check.render(tree, report)
        else:
            items = questions.questions(tree, args.max, lang=args.lang)
            if args.json:
                text = json.dumps({"instructions": i18n.QUESTION_INTRO[args.lang], "questions": items}, ensure_ascii=False, indent=2)
            else:
                text = questions.render(items, lang=args.lang)

        if not text.endswith("\n"):
            text += "\n"
        if blind_text is not None and not blind_text.endswith("\n"):
            blind_text += "\n"
        if args.out:
            _check_save_target(args.out, args.tree, **replaceable)
        if blind_out is not None:
            _check_save_target(blind_out, args.tree)
        if args.out:
            args.out.write_text(text, encoding="utf-8")
        if blind_out is not None:
            blind_out.write_text(blind_text, encoding="utf-8")
        root = tree.people[tree.root]
        if args.command != "sample":
            print(f"Starting with {root.name} ({root.id}), {tree.root_reason}. "
                  "Use --root with another name or ID to change it.", file=sys.stderr)
        for warning in tree.warnings:
            print(warning, file=sys.stderr)
        if args.out:
            print(f"Saved {args.out}.", file=sys.stderr)
            if args.command == "page":
                print("Open it and read it yourself before you send it to anybody.", file=sys.stderr)
                left_out = 0 if args.details else details_left_out(tree)
                if left_out:
                    print(f"Notes, jobs or sources of {left_out} {'person' if left_out == 1 else 'people'} are not on "
                          "the page. Read them first, then add --details to show them.", file=sys.stderr)
        else:
            sys.stdout.write(text)
        if blind_out is not None:
            print(f"Saved blind reader packet {blind_out}.", file=sys.stderr)
            print("Give only the blind reader packet and neutrally named images to the reader.", file=sys.stderr)
        if sample_report is not None:
            unavailable_note = (
                f", unavailable: {sample_report.excluded_unavailable}"
                if sample_report.pool_mode == "confirmed_available"
                else ""
            )
            print(f"Sampled {len(sample_report.sample)} of {sample_report.candidate_pool} eligible "
                  f"strong_signal steps (mode: {sample_report.pool_mode}, seed: {sample_report.seed}, "
                  f"without citations: {sample_report.without_citations}, "
                  f"excluded living: {sample_report.excluded_living}{unavailable_note}).", file=sys.stderr)
        if gedcom_stats is not None:
            print(f"Exported {gedcom_stats.people_exported} people, {gedcom_stats.families_exported} families, "
                  f"{gedcom_stats.sources_exported} sources "
                  f"(masked: {gedcom_stats.living_masked}, excluded: {gedcom_stats.people_excluded}, "
                  f"links filtered: {gedcom_stats.links_filtered}).", file=sys.stderr)
            if args.living != "include":
                print("Read it yourself before you send it to anybody.", file=sys.stderr)
                if not args.details:
                    print("Jobs and sources are not in it, because they can tell about living people. "
                          "Read them first, then add --details.", file=sys.stderr)
        return status
    except OverflowError:
        print("A date is outside the supported calendar. Check the earliest and latest years.", file=sys.stderr)
        return 2
    except (ValueError, OSError) as exc:
        if isinstance(exc, OSError):
            detail = f"{exc.strerror or 'File unavailable'}. Check the file name, folder and permissions."
        else:
            detail = str(exc)
        print(" ".join(detail.splitlines()), file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
