from __future__ import annotations

import random
import sys
import tempfile
import time
import unittest
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from treekit import check, model
from treekit.dates import parse_date
from treekit.model import TIERS, Event, ParentLink, Person, Tree, load


def graph(ids, root="A"):
    return Tree({pid: Person(pid, f"Person {pid}") for pid in ids}, root)


def connect(tree, child, parent, rank=0, role="parent", kind="birth"):
    tree.people[child].parents.append(ParentLink(child, parent, role, kind, TIERS[rank]))
    tree.people[parent].children.append(child)


def event(tree, pid, kind, raw):
    tree.people[pid].events.append(Event(kind, parse_date(raw)))


def brute_force(tree):
    """List all paths in a small DAG, including paths that rejoin."""
    paths = defaultdict(list)

    def visit(pid, rank, first):
        paths[pid].append((rank, first))
        for link in tree.people[pid].parents:
            edge = TIERS.index(link.tier)
            first_weak = first or ((pid, link.parent) if edge else None)
            visit(link.parent, max(rank, edge), first_weak)

    visit(tree.root, 0, None)
    return paths


class WalkTests(unittest.TestCase):
    def test_widest_route_and_no_weak_shortcut(self):
        tree = graph("ABCDEF")
        connect(tree, "A", "B", 2)
        connect(tree, "A", "C")
        connect(tree, "C", "D")
        connect(tree, "D", "B")
        connect(tree, "B", "E", 3)
        connect(tree, "E", "F")
        spots = check.trace(tree)
        self.assertEqual(spots["A"].generation, 1)
        self.assertEqual(spots["B"].strength, TIERS[0])
        self.assertEqual(spots["B"].via, list("ACDB"))
        self.assertEqual(spots["F"].appearances, 2)
        self.assertEqual(spots["F"].strength, TIERS[3])
        self.assertEqual(check.analyze(tree).proved, 3)
        steps = check.weak_steps(tree)
        self.assertEqual([(s.child, s.parent, s.behind) for s in steps], [("B", "E", ["E", "F"])])

    def test_a_weak_step_beside_a_strong_line_is_still_named(self):
        tree = graph("ABCD")
        connect(tree, "A", "B")
        connect(tree, "A", "C")
        connect(tree, "B", "D")
        connect(tree, "C", "D", 2)
        report = check.analyze(tree)
        self.assertEqual((report.proved, report.weak_steps), (3, []))
        self.assertEqual([(s.child, s.parent, s.tier) for s in report.other_weak_steps], [("C", "D", TIERS[2])])
        text = check.render(tree, report)
        self.assertIn("Person C (C) to parent Person D (D) (speculative)", text)
        self.assertNotIn("No recorded step is weak", text)

    def test_random_dags_against_every_path(self):
        generator = random.Random(314159)
        for trial in range(300):
            ids = list("ABCDEFGHIJKL")[:generator.randint(3, 12)]
            tree = graph(ids)
            for index, pid in enumerate(ids[:-1]):
                possible = ids[index + 1:]
                for parent in generator.sample(possible, min(len(possible), generator.randint(1, 3))):
                    connect(tree, pid, parent, generator.randrange(4))
            expected = brute_force(tree)
            spots = check.trace(tree)
            self.assertEqual(set(spots), set(expected), trial)
            weak = set()
            for pid, paths in expected.items():
                best = min(rank for rank, _ in paths)
                self.assertEqual(spots[pid].strength, TIERS[best], trial)
                self.assertEqual(spots[pid].appearances, len(paths), trial)
                if best:
                    weak.add(pid)
            counted = []
            steps = check.weak_steps(tree)
            sizes = [len(step.behind) for step in steps]
            self.assertEqual(sizes, sorted(sizes, reverse=True))
            for step in steps:
                self.assertIn(step.parent, step.behind)
                for pid in step.behind:
                    best = min(rank for rank, _ in expected[pid])
                    self.assertIn((best, (step.child, step.parent)), expected[pid], trial)
                    counted.append(pid)
            self.assertCountEqual(counted, weak, trial)
            self.assertEqual(len(weak), len(spots) - 1 - check.analyze(tree).proved)

    def test_cycles_inside_and_outside_the_walk(self):
        tree = graph("ABCDE")
        connect(tree, "A", "B")
        connect(tree, "B", "C", 1)
        connect(tree, "C", "A")
        connect(tree, "D", "E")
        connect(tree, "E", "D")
        report = check.analyze(tree)
        self.assertEqual(report.ancestors, 2)
        self.assertEqual([p.code for p in report.problems], ["cycle", "cycle"])
        self.assertEqual(set(check.trace(tree)), set("ABC"))
        self.assertEqual(report.weak_steps[0].behind, ["C"])

    def test_deep_line_uses_no_recursive_walk(self):
        ids = [str(i) for i in range(3000)]
        tree = graph(ids, ids[0])
        for child, parent in zip(ids, ids[1:]):
            connect(tree, child, parent)
        self.assertEqual(check.analyze(tree).proved, 2999)
        self.assertEqual(list(check.trace(tree, max_generation=6)), ids[:6])


class ProblemTests(unittest.TestCase):
    def pair(self, role="mother", kind="birth", birth="1900", parent_birth="1870", parent_death="1950"):
        tree = graph("AB")
        connect(tree, "A", "B", role=role, kind=kind)
        event(tree, "A", "birth", birth)
        event(tree, "B", "birth", parent_birth)
        event(tree, "B", "death", parent_death)
        return tree

    def codes(self, tree, level):
        return {p.code for p in check.problems(tree) if p.level == level}

    def test_impossible_only_when_every_reading_is_impossible(self):
        tree = self.pair(birth="1900", parent_death="1900")
        event(tree, "A", "death", "BET 1899 AND 1901")
        event(tree, "A", "baptism", "1904")
        event(tree, "A", "burial", "1900")
        self.assertFalse(self.codes(tree, "error"))
        self.assertFalse(self.codes(self.pair(parent_death="AFT 1899"), "error"))
        self.assertFalse(self.codes(self.pair(parent_birth="1888"), "error"))
        self.assertFalse(self.codes(self.pair(parent_birth="BEF 1900"), "error"))
        self.assertFalse(self.codes(self.pair(parent_birth="ABT 1890"), "error"))
        tree = self.pair(parent_birth="1890")
        event(tree, "B", "birth", "1870")
        self.assertFalse(self.codes(tree, "error"))
        tree = self.pair(parent_death="1899")
        self.assertEqual(self.codes(tree, "error"), {"mother_died"})
        tree = self.pair(parent_birth="1890")
        self.assertEqual(self.codes(tree, "error"), {"parent_under_12"})
        self.assertEqual(self.codes(self.pair("father", birth="28 OCT 1901", parent_death="1 JAN 1901"), "error"), set())
        self.assertEqual(self.codes(self.pair("father", birth="29 OCT 1901", parent_death="1 JAN 1901"), "error"),
                         {"father_died"})

    def test_non_biological_steps_are_still_family(self):
        for kind in ("adopted", "foster", "step"):
            tree = self.pair(kind=kind, parent_birth="1894", parent_death="1899")
            self.assertFalse(check.problems(tree))
            self.assertEqual(check.trace(tree)["B"].generation, 2)

    def test_events_birth_death_and_burial(self):
        tree = graph("AB")
        event(tree, "A", "birth", "1900")
        event(tree, "A", "death", "1899")
        event(tree, "A", "occupation", "1897")
        event(tree, "B", "death", "1935")
        event(tree, "B", "burial", "1934")
        self.assertEqual(self.codes(tree, "error"), {"death_before_birth", "event_before_birth", "burial_before_death"})

    def test_warnings(self):
        tree = self.pair(parent_birth="1886")
        event(tree, "A", "death", "2010")
        event(tree, "A", "marriage", "1910")
        self.assertEqual(self.codes(tree, "warning"), {"parent_under_16", "long_life", "early_marriage"})
        self.assertIn("older_parent", self.codes(self.pair(parent_birth="1848"), "warning"))
        self.assertIn("older_parent", self.codes(self.pair("father", parent_birth="1820"), "warning"))
        self.assertNotIn("older_parent", self.codes(self.pair("father", parent_birth="1848"), "warning"))

    def test_twins_neighbouring_days_and_siblings(self):
        for second, flag in (("1 JAN 1901", False), ("2 JAN 1901", False), ("4 JUN 1901", True),
                             ("29 AUG 1901", False), ("1901", False), ("ABT 1901", False)):
            tree = graph("ABC")
            connect(tree, "A", "C", role="mother")
            connect(tree, "B", "C", role="mother")
            event(tree, "A", "birth", "1 JAN 1901")
            event(tree, "B", "birth", second)
            self.assertEqual("close_births" in self.codes(tree, "warning"), flag, second)

    def test_name_matching_requires_plausible_overlap_and_limits_printing(self):
        tree = graph("ABCDE")
        for pid, name, year in [("A", "Élisabeth Reed", 1900), ("B", "Elizabeth REED", 1902),
                                ("C", "Elisabeth Reed", 1710), ("D", "John Marker", 1902),
                                ("E", "John Markes", 1902)]:
            tree.people[pid].name = name
            event(tree, pid, "birth", str(year))
            event(tree, pid, "death", str(year + 72))
        report = check.analyze(tree)
        self.assertEqual(report.mixups, [("A", "B"), ("D", "E")])
        self.assertIn("1 more", check.render(tree, report, max_pairs=1))
        self.assertNotIn("John Markes", check.render(tree, report, max_pairs=1))


class SpeedTest(unittest.TestCase):
    def test_check_twenty_thousand_people_in_under_ten_seconds(self):
        lines = ["0 HEAD", "1 CHAR UTF-8"]
        for i in range(1, 20001):
            name = "".join(chr(97 + (i // 26 ** power) % 26) for power in range(4))
            lines.extend((f"0 @I{i}@ INDI", f"1 NAME {name} /Example/", "1 BIRT",
                          f"2 DATE {2020 - 28 * (i.bit_length() - 1)}"))
        for i in range(1, 10001):
            lines.extend((f"0 @F{i}@ FAM", f"1 CHIL @I{i}@", f"1 HUSB @I{2 * i}@"))
            if 2 * i + 1 <= 20000:
                lines.append(f"1 WIFE @I{2 * i + 1}@")
        lines.append("0 TRLR")
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "generated.ged"
            source.write_text("\n".join(lines), encoding="utf-8")
            start = time.perf_counter()
            report = check.analyze(load(source))
            duration = time.perf_counter() - start
        self.assertEqual(report.ancestors, 19999)
        self.assertEqual(sum(len(step.behind) for step in report.weak_steps) + report.known + report.proved, 19999)
        self.assertLess(duration, 10)


class KnownStepTests(unittest.TestCase):
    """An export removes the records of living people. That is no gap in the research."""

    def tree(self, first="", second=""):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "tree.ged"
        path.write_text(
            f"0 @A@ INDI\n1 NAME Living\n{first}1 FAMC @F@\n0 @B@ INDI\n1 NAME Living\n{second}1 FAMC @G@\n"
            "0 @C@ INDI\n1 NAME Ada /Example/\n1 BIRT\n2 DATE 1901\n1 DEAT\n2 DATE 1980\n1 FAMC @H@\n"
            "0 @D@ INDI\n1 NAME Bea /Example/\n1 DEAT\n2 DATE 1930\n"
            "0 @F@ FAM\n1 WIFE @B@\n0 @G@ FAM\n1 WIFE @C@\n0 @H@ FAM\n1 WIFE @D@\n", encoding="utf-8")
        return model.load(path)

    def test_missing_records_of_living_people_are_not_weak(self):
        tree = self.tree()
        report = check.analyze(tree)
        self.assertEqual((report.ancestors, report.proved, report.known, report.known_steps), (3, 0, 2, 2))
        self.assertEqual([(step.child, step.parent) for step in report.weak_steps], [("C", "D")])
        self.assertIn("2 more are known to your family", check.render(tree, report))
        self.assertTrue(any("no sources" in warning for warning in report.warnings))

    def test_a_known_step_after_a_proved_one_is_still_only_known(self):
        report = check.analyze(self.tree(first="1 BIRT\n2 SOUR Birth certificate\n3 QUAY 3\n"))
        self.assertEqual((report.proved, report.known, report.known_steps), (1, 1, 1))

    def test_the_order_of_families_does_not_change_the_count(self):
        people = ("0 @K@ INDI\n1 NAME Nira /Pearl/\n1 BIRT\n2 DATE 2000\n1 FAMC @F@\n2 STAT proven\n1 FAMC @A@\n"
                  "2 PEDI adopted\n2 STAT proven\n0 @M@ INDI\n1 NAME Elle /Pearl/\n1 BIRT\n2 DATE 1973\n"
                  "0 @T@ INDI\n1 NAME Jo /Pearl/\n1 BIRT\n2 DATE 1975\n2 SOUR Birth register\n3 QUAY 3\n"
                  "0 @G@ INDI\n1 NAME Mabel /Pearl/\n1 DEAT Y\n")
        families = ["0 @F@ FAM\n1 WIFE @M@\n1 CHIL @K@\n", "0 @A@ FAM\n1 WIFE @T@\n1 CHIL @K@\n"]
        for order in (families, families[::-1]):
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "tree.ged"
                path.write_text(people + "".join(order) + "0 @S@ FAM\n1 WIFE @G@\n1 CHIL @M@\n1 CHIL @T@\n", encoding="utf-8")
                report = check.analyze(model.load(path))
            # The grandmother has a proved line through one of the two mothers.
            self.assertEqual((report.proved, report.known), (3, 0))

    def test_a_parent_who_died_still_needs_a_record(self):
        report = check.analyze(self.tree(second="1 DEAT\n2 DATE 2001\n"))
        self.assertEqual((report.known_steps, report.weak_steps[0].child, len(report.weak_steps[0].behind)),
                         (1, "B", 2))

    def test_nothing_is_known_when_the_start_has_died(self):
        report = check.analyze(self.tree(first="1 DEAT\n2 DATE 2001\n"))
        self.assertEqual((report.known, report.known_steps, report.proved), (0, 0, 0))

    def test_your_own_unrated_birth_record_is_not_the_first_thing_to_fix(self):
        report = check.analyze(self.tree(first="1 BIRT\n2 SOUR Birth index\n"))
        self.assertEqual((report.known_steps, report.weak_steps[0].child), (2, "C"))

    def test_a_grade_in_the_file_wins(self):
        report = check.analyze(self.tree(first="1 BIRT\n2 SOUR Family tree of a cousin on Geni\n"))
        self.assertEqual((report.known_steps, report.weak_steps[0].tier), (1, "speculative"))


class ParentLinkEvidenceTests(unittest.TestCase):
    """Evidence integrity checks warn without altering relationships or tiers."""

    def load_vault(self, tier, record, *, child_status="deceased"):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        (root / "Child.md").write_text(
            f"---\ntype: person\nname: Avery Example\nid: C\nroot: true\nlife_status: {child_status}\n---\n"
            "## Parent Links\n| Parent | Role | Tier | Record | Settle |\n|---|---|---|---|---|\n"
            f"| [[Parent]] | father | {tier} | {record} | |\n",
            encoding="utf-8",
        )
        (root / "Parent.md").write_text(
            "---\ntype: person\nname: Ellis Example\nid: P\nlife_status: deceased\n---\n",
            encoding="utf-8",
        )
        return model.load(root)

    def load_gedcom(self, body):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "tree.ged"
        path.write_text(body, encoding="utf-8")
        return model.load(path)

    def by_code(self, tree):
        return {p.code: p.level for p in check.problems(tree)}

    def test_strong_vault_link_without_record_warns_only_when_deceased(self):
        tree = self.load_vault("strong_signal", "")
        link = tree.people["C"].parents[0]
        self.assertEqual(link.tier, "strong_signal")
        self.assertTrue(link.from_table)
        self.assertEqual(self.by_code(tree), {"strong_without_source": "warning"})
        # Changing the human-readable reason must not disable the structured check.
        link.reason = "Custom explanation text."
        self.assertEqual(self.by_code(tree), {"strong_without_source": "warning"})
        living = self.load_vault("strong_signal", "", child_status="living")
        self.assertEqual(self.by_code(living), {})

    def test_online_tree_only_links_warn_without_changing_tier(self):
        cases = (
            ("strong_signal", "Ancestry Family Trees"),
            ("strong_signal", "[[Ancestry_Family_Tree]]; Geni.com"),
            ("strong_signal", "Ancestry Family Trees, copied from Geni.com"),
            ("strong_signal", "Ancestry Family Trees, 2024"),
            ("strong_signal", "Ancestry Family Trees, pp. 12-13"),
            ("strong_signal", "Ancestry Family Trees, p. 5a"),
            ("strong_signal", "Ancestry Family Trees, vol. II"),
            ("strong_signal", "Ancestry Family Trees, no. 12"),
            ("strong_signal", "Ancestry Family Trees, folio 3v"),
            ("moderate_signal", "WikiTree<br>MyHeritage Family Tree"),
        )
        for tier, record in cases:
            with self.subTest(tier=tier, record=record):
                tree = self.load_vault(tier, record)
                self.assertEqual(tree.people["C"].parents[0].tier, tier)
                self.assertEqual(self.by_code(tree), {"tree_only_evidence": "warning"})
        honest = self.load_vault("speculative", "Ancestry Family Trees; Geni.com")
        self.assertEqual(self.by_code(honest), {})

    def test_tree_only_warning_skips_living_and_known_links(self):
        living = self.load_vault("strong_signal", "Ancestry Family Trees", child_status="living")
        self.assertEqual(self.by_code(living), {})
        known = self.load_vault("strong_signal", "Ancestry Family Trees", child_status="deceased")
        known.people["C"].parents[0].known = True
        self.assertEqual(self.by_code(known), {})

    def test_ambiguous_or_mixed_citations_do_not_warn(self):
        for record in (
            "[[Birth_Register]]",
            "[[Birth_Register]]; Ancestry Family Trees",
            "[[Birth_Register]], Ancestry Family Trees",
            "Birth certificate via Geni.com",
            "Birth certificate, 1890, via Geni.com",
            "Parish register found on Ancestry Family Trees",
            "Family confirmation",
        ):
            with self.subTest(record=record):
                tree = self.load_vault("strong_signal", record)
                self.assertEqual(self.by_code(tree), {})

    def test_vault_citations_preserve_original_text_and_archive_codes(self):
        record = "Book 12/3; Book 12-3"
        tree = self.load_vault("strong_signal", record)
        self.assertEqual(tree.people["C"].parents[0].sources, [record])
        self.assertEqual(self.by_code(tree), {})

    def test_gedcom_grades_and_multi_page_citations_are_unchanged(self):
        base = (
            "0 @C@ INDI\n1 NAME Avery /Example/\n1 DEAT Y\n1 FAMC @F@\n{famc}"
            "0 @P@ INDI\n1 NAME Ellis /Example/\n1 DEAT Y\n"
            "0 @F@ FAM\n1 HUSB @P@\n1 CHIL @C@\n{sour}"
        )
        # Underscored source title with QUAY 3 keeps its original GEDCOM strong_signal grade.
        underscored = self.load_gedcom(base.format(
            famc="1 BIRT\n2 SOUR @S1@\n3 QUAY 3\n",
            sour="0 @S1@ SOUR\n1 TITL Ancestry_Family_Trees\n",
        ))
        self.assertEqual(underscored.people["C"].parents[0].tier, "strong_signal")
        self.assertEqual(self.by_code(underscored), {"tree_only_evidence": "warning"})
        # STAT proven without any SOUR stays warning-free for legacy GEDCOM exports.
        no_source = self.load_gedcom(base.format(famc="2 STAT proven\n", sour=""))
        self.assertEqual(self.by_code(no_source), {})
        # STAT proven backed only by an online tree warns without lowering the tier.
        tree_only = self.load_gedcom(base.format(
            famc="2 STAT proven\n2 SOUR @S1@\n",
            sour="0 @S1@ SOUR\n1 TITL Ancestry Family Trees\n",
        ))
        self.assertEqual(tree_only.people["C"].parents[0].tier, "strong_signal")
        self.assertEqual(self.by_code(tree_only), {"tree_only_evidence": "warning"})
        # Two pages of the same register are distinct citations, not warnings.
        pages = self.load_gedcom(base.format(
            famc="1 BIRT\n2 SOUR @S1@\n3 PAGE 15\n3 QUAY 3\n2 SOUR @S1@\n3 PAGE 87\n3 QUAY 3\n",
            sour="0 @S1@ SOUR\n1 TITL Parish register\n",
        ))
        self.assertEqual(self.by_code(pages), {})
        # Two distinct SOUR records with the same title are not assumed to be duplicates.
        same_title = self.load_gedcom(base.format(
            famc="1 BIRT\n2 SOUR @S1@\n3 QUAY 3\n2 SOUR @S2@\n3 QUAY 3\n",
            sour="0 @S1@ SOUR\n1 TITL Birth register\n0 @S2@ SOUR\n1 TITL birth  register\n",
        ))
        self.assertEqual(self.by_code(same_title), {})

    def test_rendered_report_does_not_leak_source_titles(self):
        tree = self.load_vault("strong_signal", "Ancestry Family Trees; Geni.com")
        text = check.render(tree, check.analyze(tree))
        self.assertIn("online family trees", text)
        self.assertNotIn("Ancestry", text)
        self.assertNotIn("Geni", text)


if __name__ == "__main__":
    unittest.main()
