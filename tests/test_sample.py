"""Tests for reproducible Blind Record Check sampling."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "family_tree.py"
GED = ROOT / "fixtures" / "example-family.ged"
VAULT = ROOT / "fixtures" / "example-vault"
sys.path.insert(0, str(ROOT / "scripts"))

from treekit import model, sample
from treekit.dates import parse_date
from treekit.model import Event, ParentLink, Person, Tree


def _person(pid: str, name: str, *, living: bool = False, born: str = "1880", died: str = "1950",
            sources: list[str] | None = None) -> Person:
    events = []
    if born:
        events.append(Event("birth", parse_date(born)))
    if died:
        events.append(Event("death", parse_date(died)))
    return Person(
        id=pid,
        name=name,
        events=events,
        sources=list(sources or []),
        living=living,
        life_status="living" if living else "deceased",
    )


def _link(tree: Tree, child: str, parent: str, *, tier: str = "strong_signal",
          sources: list[str] | None = None, role: str = "father", kind: str = "birth",
          known: bool = False) -> None:
    link = ParentLink(child, parent, role=role, kind=kind, tier=tier,
                      sources=list(sources or []), known=known)
    tree.people[child].parents.append(link)
    tree.people[parent].children.append(child)


class SampleUnitTests(unittest.TestCase):
    def test_same_seed_gives_identical_sample(self):
        tree = model.load(GED)
        first = sample.draw_sample(tree, size=10, seed="2027")
        second = sample.draw_sample(tree, size=10, seed="2027")
        numeric = sample.draw_sample(tree, size=10, seed=2027)
        self.assertEqual(first, second)
        self.assertEqual(first, numeric)
        self.assertEqual(len(first.sample), 10)
        self.assertEqual([item.test_id for item in first.sample], [f"test-{i:02d}" for i in range(1, 11)])
        other = sample.draw_sample(tree, size=10, seed="different-seed")
        self.assertNotEqual(
            [(i.child_id, i.parent_id) for i in first.sample],
            [(i.child_id, i.parent_id) for i in other.sample],
        )

    def test_full_candidate_pool_is_saved_and_independent_of_seed_and_size(self):
        tree = model.load(GED)
        small = sample.draw_sample(tree, size=2, seed="seed-a")
        larger = sample.draw_sample(tree, size=10, seed="seed-b")
        self.assertEqual(len(small.candidates), small.candidate_pool)
        self.assertEqual(small.candidate_pool, 34)
        self.assertEqual(small.candidates, larger.candidates)
        pairs = [(c.child_id, c.parent_id) for c in small.candidates]
        self.assertEqual(pairs, sorted(pairs))
        rendered = sample.render_organizer(small)
        self.assertIn("Candidate pool (34)", rendered)

    def test_input_order_does_not_affect_sample_or_candidates(self):
        def make_tree(person_order, link_order, source_order):
            people = {
                "C1": _person("C1", "Avery Example", born="1890", died="1960"),
                "C2": _person("C2", "Robin Example", born="1892", died="1965"),
                "P1": _person("P1", "Ellis Example", born="1860", died="1930"),
                "P2": _person("P2", "Maren Example", born="1862", died="1935"),
                "P3": _person("P3", "Tobin Example", born="1864", died="1940"),
            }
            ordered = {pid: people[pid] for pid in person_order}
            tree = Tree(ordered, root="C1", source_path="synthetic.ged")
            edges = [
                ("C1", "P1", "father", source_order(["Birth register 1890", "Parish copy 1890", "Birth register 1890"])),
                ("C1", "P2", "mother", source_order(["Baptism entry 1890"])),
                ("C2", "P3", "father", source_order(["Birth register 1892"])),
            ]
            for idx in link_order:
                child, parent, role, srcs = edges[idx]
                _link(tree, child, parent, role=role, sources=srcs)
            return tree

        base = make_tree(["C1", "C2", "P1", "P2", "P3"], [0, 1, 2], list)
        shuffled = make_tree(["P3", "C2", "P1", "C1", "P2"], [2, 0, 1], lambda xs: list(reversed(xs)))
        self.assertEqual(
            sample.draw_sample(base, size=3, seed="order-test"),
            sample.draw_sample(shuffled, size=3, seed="order-test"),
        )

    def test_gedcom_order_does_not_affect_sample(self):
        individuals = [
            "0 @I1@ INDI\n1 NAME Avery /Example/\n1 BIRT\n2 DATE 1890\n2 SOUR @S1@\n3 QUAY 3\n1 DEAT\n2 DATE 1960\n",
            "0 @I2@ INDI\n1 NAME Ellis /Example/\n1 BIRT\n2 DATE 1860\n1 DEAT\n2 DATE 1930\n",
            "0 @I3@ INDI\n1 NAME Robin /Example/\n1 BIRT\n2 DATE 1895\n2 SOUR @S2@\n3 QUAY 3\n1 DEAT\n2 DATE 1965\n",
            "0 @I4@ INDI\n1 NAME Maren /Example/\n1 BIRT\n2 DATE 1865\n1 DEAT\n2 DATE 1935\n",
        ]
        families = [
            "0 @F1@ FAM\n1 HUSB @I2@\n1 CHIL @I1@\n",
            "0 @F2@ FAM\n1 WIFE @I4@\n1 CHIL @I3@\n",
        ]
        sources = [
            "0 @S1@ SOUR\n1 TITL Parish register A\n",
            "0 @S2@ SOUR\n1 TITL Parish register B\n",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "a.ged"
            b = Path(tmp) / "b.ged"
            a.write_text("0 HEAD\n1 CHAR UTF-8\n" + "".join(individuals + families + sources) + "0 TRLR\n", encoding="utf-8")
            b.write_text("0 HEAD\n1 CHAR UTF-8\n" + "".join(individuals[::-1] + families[::-1] + sources[::-1]) + "0 TRLR\n", encoding="utf-8")
            ra = sample.draw_sample(model.load(a), size=2, seed="ged-order")
            rb = sample.draw_sample(model.load(b), size=2, seed="ged-order")
        self.assertEqual(ra.candidates, rb.candidates)
        self.assertEqual(ra.sample, rb.sample)

    def test_placeholder_citations_are_excluded_locally(self):
        placeholders = (
            "",
            "   ",
            "TBD",
            "tbd.",
            "TODO",
            "unknown",
            "UNK",
            "none",
            "nil",
            "null",
            "N/A",
            "na",
            "source",
            "citation",
            "pending",
            "placeholder",
            "missing",
            "unverified",
            "~",
            "?",
            "???",
            "-",
            "--",
            "...",
            "[source]",
            "[TBD]",
            "[]",
        )
        for placeholder in placeholders:
            with self.subTest(placeholder=placeholder):
                tree = model.load(VAULT)
                for person in tree.people.values():
                    for link in person.parents:
                        if link.tier == "strong_signal" and not person.living and not tree.people[link.parent].living:
                            link.sources = [placeholder]
                report = sample.draw_sample(tree, size=5, seed="placeholder")
                self.assertEqual(report.without_citations, 2)
                self.assertEqual(report.candidate_pool, 0)
                self.assertEqual(report.sample, [])

    def test_real_citations_and_mixed_lists_are_kept(self):
        real_citations = (
            "[[Parish_Register_1890]]",
            "Parish register, folio unknown",
            "Death index, page missing",
            "Household register (TBD page)",
        )
        for citation in real_citations:
            with self.subTest(citation=citation):
                tree = Tree({"C": _person("C", "Avery Example"), "P": _person("P", "Ellis Example")}, root="C")
                _link(tree, "C", "P", sources=["TBD", citation, "[source]"])
                report = sample.draw_sample(tree, size=5, seed="real")
                self.assertEqual(report.candidate_pool, 1)
                self.assertEqual(report.sample[0].sources, [citation])

    def test_excludes_living_possibly_living_and_known_steps(self):
        year = date.today().year
        ged = (
            "0 HEAD\n1 CHAR UTF-8\n"
            "0 @A@ INDI\n1 NAME Living /Child/\n1 FAMC @F1@\n"
            "0 @B@ INDI\n1 NAME Dead /Parent/\n1 BIRT\n2 DATE 1880\n1 DEAT\n2 DATE 1950\n"
            "0 @C@ INDI\n1 NAME Dead /Child/\n1 BIRT\n2 DATE 1900\n2 SOUR @S1@\n3 QUAY 3\n1 DEAT\n2 DATE 1970\n1 FAMC @F2@\n"
            f"0 @D@ INDI\n1 NAME Possibly /Living/\n1 BIRT\n2 DATE {year - 95}\n"
            "0 @E@ INDI\n1 NAME Undated /Person/\n"
            f"0 @F@ INDI\n1 NAME Dead /Grandchild/\n1 BIRT\n2 DATE {year - 80}\n2 SOUR @S1@\n3 QUAY 3\n1 DEAT\n2 DATE {year - 20}\n1 FAMC @F3@\n"
            "0 @G@ INDI\n1 NAME Eligible /Child/\n1 BIRT\n2 DATE 1885\n2 SOUR @S2@\n3 QUAY 3\n1 DEAT\n2 DATE 1955\n1 FAMC @F4@\n"
            "0 @H@ INDI\n1 NAME Eligible /Parent/\n1 BIRT\n2 DATE 1855\n1 DEAT\n2 DATE 1925\n"
            "0 @F1@ FAM\n1 HUSB @B@\n1 CHIL @A@\n"
            "0 @F2@ FAM\n1 HUSB @D@\n1 CHIL @C@\n"
            "0 @F3@ FAM\n1 HUSB @E@\n1 CHIL @F@\n"
            "0 @F4@ FAM\n1 HUSB @H@\n1 CHIL @G@\n"
            "0 @S1@ SOUR\n1 TITL Private record\n"
            "0 @S2@ SOUR\n1 TITL Public parish register\n"
            "0 TRLR\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "privacy.ged"
            path.write_text(ged, encoding="utf-8")
            tree = model.load(path)
        report = sample.draw_sample(tree, size=10, seed="priv")
        self.assertEqual(report.strong_total, 4)
        self.assertEqual(report.excluded_living, 3)
        self.assertEqual(report.excluded_known, 0)
        self.assertEqual(report.candidate_pool, 1)
        self.assertEqual([(i.child_id, i.parent_id) for i in report.sample], [("G", "H")])
        rendered = sample.render_organizer(report)
        for hidden in ("Living Child", "Possibly Living", "Undated Person", "Private record"):
            self.assertNotIn(hidden, rendered)

        synthetic = Tree({"X": _person("X", "X Example"), "Y": _person("Y", "Y Example")}, root="X")
        _link(synthetic, "X", "Y", sources=["Birth certificate"], known=True)
        known_report = sample.draw_sample(synthetic, size=5, seed="k")
        self.assertEqual((known_report.excluded_known, known_report.candidate_pool, known_report.sample), (1, 0, []))

    def test_insufficient_candidates_reports_shortfall(self):
        tree = model.load(VAULT)
        report = sample.draw_sample(tree, size=20, seed="short")
        self.assertEqual(report.candidate_pool, 2)
        self.assertEqual(len(report.sample), 2)
        self.assertEqual(report.shortfall, 18)
        self.assertTrue(any("Only 2 eligible" in note for note in report.notes))

    def test_missing_sources_excluded_and_counted(self):
        tree = Tree({
            "C1": _person("C1", "One Example", sources=["Person-level note only"]),
            "P1": _person("P1", "Two Example"),
            "C2": _person("C2", "Three Example"),
            "P2": _person("P2", "Four Example"),
        }, root="C1")
        _link(tree, "C1", "P1", tier="strong_signal", sources=[])
        _link(tree, "C2", "P2", tier="strong_signal", sources=["   "])
        _link(tree, "C1", "P2", tier="moderate_signal", sources=["Some source"])
        report = sample.draw_sample(tree, size=5, seed="nosrc")
        self.assertEqual(report.strong_total, 2)
        self.assertEqual(report.without_citations, 2)
        self.assertEqual(report.with_citations, 0)
        self.assertEqual(report.candidate_pool, 0)
        self.assertEqual(report.shortfall, 5)
        self.assertEqual(report.sample, [])
        self.assertEqual(report.image_verification, "not_performed")
        self.assertTrue(any("No eligible strong_signal" in note for note in report.notes))
        self.assertTrue(any("no non-placeholder citation" in note for note in report.notes))

    def test_preliminary_mode_warns_about_bias_independence_and_audit(self):
        tree = model.load(GED)
        report = sample.draw_sample(tree, size=5, seed="img")
        self.assertEqual(report.pool_mode, "preliminary_cited")
        self.assertEqual(report.image_verification, "not_performed")
        for item in report.sample:
            self.assertEqual(item.citation_status, "cited")
            self.assertEqual(item.image_status, "unverified")
        joined_notes = " ".join(report.notes)
        self.assertIn("Preliminary sample only", joined_notes)
        self.assertIn("Do not drop missing images after drawing", joined_notes)
        self.assertIn("non-independent", joined_notes)
        self.assertIn("not an audit", joined_notes)
        self.assertIn("Do not share this output with the blind reader", joined_notes)

    def test_confirmed_available_pairs_narrow_pool_and_preserve_guards(self):
        tree = Tree({
            "C1": _person("C1", "One Example"),
            "P1": _person("P1", "Two Example"),
            "C2": _person("C2", "Three Example"),
            "P2": _person("P2", "Four Example"),
            "L1": _person("L1", "Living Example", living=True),
        }, root="C1")
        _link(tree, "C1", "P1", role="father", kind="adopted", sources=["Adoption decree 1905"])
        _link(tree, "C2", "P2", role="mother", kind="birth", sources=["Household register 1908"])
        _link(tree, "L1", "P1", role="father", kind="birth", sources=["Living note"])
        _link(tree, "C1", "P2", tier="moderate_signal", sources=["Moderate source"])

        report = sample.draw_sample(
            tree,
            size=5,
            seed="confirmed",
            available_pairs={("C1", "P1"), ("L1", "P1"), ("C1", "P2"), ("MISSING", "P9")},
        )
        self.assertEqual(report.pool_mode, "confirmed_available")
        self.assertEqual(report.image_verification, "organizer_confirmed")
        self.assertEqual(report.strong_total, 3)
        self.assertEqual(report.excluded_living, 1)
        self.assertEqual(report.excluded_unavailable, 1)
        self.assertEqual(report.with_citations, 2)
        self.assertEqual(report.candidate_pool, 1)
        self.assertEqual(report.sample[0].kind, "adopted")
        self.assertEqual(report.sample[0].image_status, "organizer_confirmed")
        self.assertTrue(any("3 entries in --available did not match" in note for note in report.notes))
        self.assertNotIn("Living Example", sample.render_organizer(report))

    def test_blind_packet_is_universal_neutral_and_omits_expected_facts(self):
        tree = Tree({
            "C1": _person("C1", "Avery Example"),
            "P1": _person("P1", "Ellis Example"),
        }, root="C1")
        _link(tree, "C1", "P1", role="father", kind="adopted", sources=["Adoption decree 1905"])
        report = sample.draw_sample(tree, size=1, seed="secret-seed-99")
        packet = sample.blind_packet(report)
        expected_question = (
            "Transcribe the specified entry. Identify the people, dates, places and relationships "
            "explicitly stated in the record. Mark uncertain readings."
        )
        self.assertEqual(packet["question_template"], expected_question)
        packet_text = json.dumps(packet, ensure_ascii=False) + "\n" + sample.render_blind(report)
        for forbidden in ("Who was born", "born", "birth", "adopted", "secret-seed-99", "strong_signal"):
            self.assertNotIn(forbidden, packet_text.casefold())
        for item in report.sample:
            for leak in (item.child_id, item.child_name, item.parent_id, item.parent_name, *item.sources):
                self.assertNotIn(leak, packet_text)
            for years in (item.child_years, item.parent_years):
                if years:
                    self.assertNotIn(years, packet_text)
            self.assertNotIn(f" {item.role} ", packet_text)

    def test_does_not_mutate_tree(self):
        tree = model.load(GED)
        before = copy.deepcopy(tree)
        sample.draw_sample(tree, size=10, seed="immutable")
        self.assertEqual(tree, before)


class SampleCommandTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def run_tool(self, *args, status=0):
        result = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], cwd=self.folder,
                                capture_output=True, encoding="utf-8", timeout=15)
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def test_cli_reproducible_json_and_blind_packet_read_only(self):
        ged_copy = self.folder / "family.ged"
        original = GED.read_bytes()
        ged_copy.write_bytes(original)

        org_a = self.folder / "organizer-a.json"
        blind_a = self.folder / "reader-a.json"
        org_b = self.folder / "organizer-b.json"
        blind_b = self.folder / "reader-b.json"

        res_a = self.run_tool("sample", ged_copy, "--seed", "42", "--size", "5", "--json",
                              "--out", org_a, "--blind-out", blind_a)
        self.run_tool("sample", ged_copy, "--seed", "42", "--size", "5", "--json",
                      "--out", org_b, "--blind-out", blind_b)

        self.assertEqual(ged_copy.read_bytes(), original)
        self.assertEqual(org_a.read_text(encoding="utf-8"), org_b.read_text(encoding="utf-8"))
        self.assertEqual(blind_a.read_text(encoding="utf-8"), blind_b.read_text(encoding="utf-8"))
        self.assertIn("Give only the blind reader packet", res_a.stderr)
        self.assertIn("mode: preliminary_cited", res_a.stderr)
        self.assertIn("seed: 42", res_a.stderr)
        self.assertNotIn("Starting with", res_a.stderr)
        self.assertNotIn("Jordan Example", res_a.stderr)

        data = json.loads(org_a.read_text(encoding="utf-8"))
        reader = json.loads(blind_a.read_text(encoding="utf-8"))
        self.assertEqual(data["seed"], "42")
        self.assertEqual(data["pool_mode"], "preliminary_cited")
        self.assertEqual(data["without_citations"], 4)
        self.assertEqual(data["candidate_pool"], 34)
        self.assertEqual(len(data["candidates"]), 34)
        self.assertEqual(data["image_verification"], "not_performed")
        self.assertEqual(len(data["sample"]), 5)
        self.assertEqual(len(reader["items"]), 5)
        reader_text = blind_a.read_text(encoding="utf-8")
        for item in data["sample"]:
            self.assertNotIn(item["child_name"], reader_text)
            self.assertNotIn(item["parent_name"], reader_text)

    def test_cli_two_step_available_workflow(self):
        prelim = self.folder / "prelim.json"
        self.run_tool("sample", GED, "--seed", "7", "--size", "3", "--json", "--out", prelim)
        prelim_data = json.loads(prelim.read_text(encoding="utf-8"))
        confirmed_subset = prelim_data["candidates"][:4]

        confirmed_from_report = self.folder / "confirmed-report.json"
        confirmed_from_report.write_text(json.dumps({"candidates": confirmed_subset}), encoding="utf-8")
        final_a = self.folder / "final-a.json"
        res = self.run_tool("sample", GED, "--seed", "7", "--size", "3", "--json",
                            "--available", confirmed_from_report, "--out", final_a)
        self.assertIn("mode: confirmed_available", res.stderr)
        self.assertIn("unavailable: 30", res.stderr)

        confirmed_list = self.folder / "confirmed-list.json"
        confirmed_list.write_text(
            json.dumps([{"child_id": c["child_id"], "parent_id": c["parent_id"]} for c in confirmed_subset]),
            encoding="utf-8",
        )
        final_b = self.folder / "final-b.json"
        self.run_tool("sample", GED, "--seed", "7", "--size", "3", "--json",
                      "--available", confirmed_list, "--out", final_b)

        data_a = json.loads(final_a.read_text(encoding="utf-8"))
        data_b = json.loads(final_b.read_text(encoding="utf-8"))
        self.assertEqual(data_a, data_b)
        self.assertEqual(data_a["pool_mode"], "confirmed_available")
        self.assertEqual(data_a["image_verification"], "organizer_confirmed")
        self.assertEqual(data_a["candidate_pool"], 4)
        self.assertEqual(data_a["excluded_unavailable"], 30)
        self.assertEqual(len(data_a["sample"]), 3)

    def test_cli_does_not_leak_living_root_in_stderr(self):
        res = self.run_tool("sample", VAULT, "--size", "5")
        self.assertNotIn("Starting with", res.stderr)
        self.assertNotIn("Jordan Example", res.stderr)
        self.assertNotIn("P-000001", res.stderr)
        self.assertIn("Blind Record Check Sample (Organizer Key)", res.stdout)
        self.assertIn("Seed:", res.stdout)
        self.assertIn("Shortfall: 3", res.stdout)
        self.assertIn("Image verification: not_performed", res.stdout)
        self.assertIn("not an audit", res.stdout)

    def test_cli_help_omits_root_and_rejects_bad_inputs(self):
        help_res = self.run_tool("sample", "--help")
        self.assertNotIn("--root", help_res.stdout)
        self.assertIn("--available", help_res.stdout)
        self.assertIn("whole tree", help_res.stdout)

        self.run_tool("sample", GED, "--root", "I1", status=2)
        self.run_tool("sample", GED, "--size", "0", status=2)

        bad_json = self.folder / "bad.json"
        bad_json.write_text("{not json", encoding="utf-8")
        self.run_tool("sample", GED, "--available", bad_json, status=2)

        bad_shape = self.folder / "bad-shape.json"
        bad_shape.write_text(json.dumps([{"child_id": "I1"}]), encoding="utf-8")
        self.run_tool("sample", GED, "--available", bad_shape, status=2)

        same = self.folder / "same.json"
        self.run_tool("sample", GED, "--seed", "1", "--out", same, "--blind-out", same, status=2)
        self.assertFalse(same.exists())

        existing = self.folder / "reader.md"
        existing.write_text("Keep these notes.\n", encoding="utf-8")
        fresh_org = self.folder / "organizer.md"
        self.run_tool("sample", GED, "--seed", "1", "--out", fresh_org, "--blind-out", existing, status=2)
        self.assertEqual(existing.read_text(encoding="utf-8"), "Keep these notes.\n")
        self.assertFalse(fresh_org.exists())


if __name__ == "__main__":
    unittest.main()
