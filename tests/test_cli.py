"""Exercise the command line from outside the repository."""

from __future__ import annotations

import json
import re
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

from treekit import check, model, questions


class FixtureTests(unittest.TestCase):
    def test_demo_family(self):
        tree = model.load(GED)
        self.assertEqual(len(tree.people), 52)
        self.assertFalse(tree.warnings)
        self.assertGreaterEqual(max(spot.generation for spot in check.trace(tree).values()), 7)
        self.assertEqual(tree.people["I5"].years, "1932 to 2014")
        self.assertEqual(tree.people["I5"].marriages[0].date.display, "1954")
        self.assertEqual(tree.people["I47"].parents[0].kind, "adopted")
        self.assertEqual(tree.people["I13"].name, "Noélia Serra")
        report = check.analyze(tree)
        self.assertEqual((report.ancestors, report.proved), (44, 28))
        self.assertEqual((report.weak_steps[0].tier, len(report.weak_steps[0].behind)),
                         ("moderate_signal", 9))
        self.assertEqual([problem.code for problem in report.problems], ["burial_before_death"])
        self.assertEqual(report.mixups, [("I10", "I48")])
        self.assertEqual(len(report.repeated), 2)
        self.assertEqual(report.privacy["living"], 6)
        self.assertEqual(report.privacy["with_details"], 0)

    def test_demo_vault(self):
        tree = model.load(VAULT)
        self.assertEqual(len(tree.people), 7)
        self.assertFalse(tree.warnings)
        self.assertEqual(tree.people[tree.root].name, "Jordan Example")
        self.assertEqual(check.analyze(tree).proved, 4)
        self.assertEqual([step.tier for step in check.weak_steps(tree)], ["moderate_signal", "unsourced"])

    def test_adoptive_parents_are_visible_even_when_proven(self):
        tree = model.load(GED, "I47")
        report = check.analyze(tree)
        self.assertEqual({entry["parent"] for entry in report.family_links}, {"I6", "I7"})
        self.assertIn("Jules Vale (I6) (adopted)", check.render(tree, report))

    def test_questions_are_specific_short_mixed_and_private(self):
        tree = model.load(GED)
        items = questions.questions(tree)
        self.assertEqual(len(items), 12)
        self.assertEqual(items[-3:], questions.CLOSING)
        self.assertEqual(len(items), len(set(items)))
        self.assertTrue(any("Marisol" in text for text in items[:2]))
        self.assertTrue(any("Mercer" in text for text in items[:2]))
        self.assertTrue(any("1904" in text and "1905" in text for text in items))
        self.assertTrue(any("Samuel Reed" in text and "Martin Reed" in text for text in items))
        # The person who answers may be a child or a cousin of the ancestor.
        self.assertFalse(any("your " in text for text in items))
        self.assertTrue(any("(great-grandfather, " in text for text in items))
        many = questions.questions(tree, 500)
        self.assertEqual(len(many), len(set(many)))
        self.assertTrue(any("before leaving" in text for text in many))
        self.assertTrue(any("do for work" in text for text in many))
        self.assertTrue(any("parents" in text for text in many))
        self.assertTrue(any("letters" in text for text in many))
        for person in tree.people.values():
            if person.living:
                self.assertNotIn(person.name, " ".join(many))
        self.assertNotIn("Louis Reed", " ".join(many))
        for maximum in range(1, 13):
            self.assertLessEqual(len(questions.questions(tree, maximum)), maximum)


class CommandTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def run_tool(self, *args, status=0):
        result = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], cwd=self.folder,
                                capture_output=True, encoding="utf-8", timeout=15)
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        if status == 2:
            self.assertEqual(len(result.stderr.splitlines()), 1, result.stderr)
        else:
            self.assertIn("--root", result.stderr)
        return result

    def test_read_only_and_strict_errors(self):
        path = self.folder / "input.ged"
        original = GED.read_bytes()
        path.write_bytes(original)
        normal = self.run_tool("check", path)
        self.assertIn("Jordan Example (I1)", normal.stderr)
        self.assertIn("Fix this one first", normal.stdout)
        strict = self.run_tool("check", path, "--strict", "--json", status=1)
        report = json.loads(strict.stdout)
        self.assertEqual(report["problems"][0]["level"], "error")
        self.assertEqual(report["mixups"], [["I10", "I48"]])
        self.assertEqual(self.run_tool("check", VAULT, "--strict").returncode, 0)
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(list(self.folder.iterdir()), [path])

    def test_json_never_says_proved_without_ratings(self):
        path = self.folder / "tree.ged"
        path.write_text("0 @A@ INDI\n1 NAME Jo /Example/\n1 DEAT Y\n1 BIRT\n2 SOUR Register\n"
                        "0 @B@ INDI\n1 NAME Kay /Example/\n0 @F@ FAM\n1 WIFE @B@\n1 CHIL @A@\n", encoding="utf-8")
        report = json.loads(self.run_tool("check", path, "--json").stdout)
        self.assertEqual((report["rated"], report["with_sources"], "proved" in report), (False, 1, False))
        self.assertEqual(json.loads(self.run_tool("check", GED, "--json").stdout)["proved"], 28)

    def test_no_overwriting_input_or_vault_notes(self):
        path = self.folder / "input.ged"
        path.write_bytes(GED.read_bytes())
        self.run_tool("questions", path, "--out", path, status=2)
        self.assertEqual(path.read_bytes(), GED.read_bytes())
        vault = self.folder / "vault"
        vault.mkdir()
        note = vault / "person.md"
        source = "---\ntype: person\nname: June Example\n---\n"
        note.write_text(source, encoding="utf-8")
        self.run_tool("check", vault, "--out", note, status=2)
        self.assertEqual(note.read_text(encoding="utf-8"), source)

    def test_no_overwriting_other_files(self):
        notes = self.folder / "questions.md"
        self.run_tool("questions", GED, "--out", notes)
        notes.write_text("1. She said Tuesday.\n", encoding="utf-8")
        for name in ("questions.md", "saved.html"):
            path = self.folder / name
            path.write_text("1. She said Tuesday.\n", encoding="utf-8")
            result = self.run_tool("questions", GED, "--out", path, status=2)
            self.assertIn("already exists", result.stderr)
            self.assertEqual(path.read_text(encoding="utf-8"), "1. She said Tuesday.\n")
        # A new page replaces an old one, unless somebody typed into it.
        self.run_tool("page", GED, "--title", "First")
        self.run_tool("page", GED, "--title", "Second")
        path = self.folder / "family-page.html"
        text = path.read_text(encoding="utf-8")
        self.assertIn("Second", text)
        self.run_tool("questions", GED, "--out", path, status=2)
        path.write_text(text.replace("<h2>", "<h2>She said Tuesday. ", 1), encoding="utf-8")
        self.run_tool("page", GED, status=2)
        self.assertIn("She said Tuesday.", path.read_text(encoding="utf-8"))

    def test_page_says_what_it_left_out(self):
        result = self.run_tool("page", GED)
        self.assertIn("read it yourself", result.stderr)
        self.assertIn("--details", result.stderr)
        result = self.run_tool("page", GED, "--details")
        self.assertNotIn("--details", result.stderr)
        result = self.run_tool("page", GED, "--title", "Jordan Example", "--out", "other.html", status=2)
        self.assertIn("may be living", result.stderr)
        self.assertFalse((self.folder / "other.html").exists())

    def test_questions_leave_living_relatives_out(self):
        year = date.today().year
        path = self.folder / "tree.ged"
        path.write_text("0 @A@ INDI\n1 NAME Jo /Example/\n0 @B@ INDI\n1 NAME Kay /Example/\n1 SEX F\n"
                        "0 @C@ INDI\n1 NAME Ada /Marsh/\n1 SEX F\n1 DEAT\n2 DATE 2001\n"
                        "0 @D@ INDI\n1 NAME Ivy /Secret/\n1 SEX F\n1 BIRT\n2 DATE " + str(year - 95) + "\n"
                        "0 @E@ INDI\n1 NAME Bo /Marsh/\n1 SEX M\n1 BIRT\n2 DATE " + str(year - 80) + "\n"
                        "0 @F@ FAM\n1 WIFE @B@\n1 CHIL @A@\n0 @G@ FAM\n1 HUSB @E@\n1 WIFE @C@\n1 CHIL @B@\n"
                        "0 @H@ FAM\n1 WIFE @D@\n1 CHIL @C@\n", encoding="utf-8")
        text = " ".join(questions.questions(model.load(path), 100))
        self.assertIn("Ada Marsh", text)
        # The weak step to a living mother, and a surname shared with a living husband, stay out.
        self.assertNotIn("Ivy", text)
        self.assertNotIn("Bo Marsh", text)
        self.assertNotIn("before she married", text)

    def test_root_choice_and_bad_input(self):
        result = self.run_tool("questions", GED, "--root", "Samuel Reed", status=2)
        for pid in ("I10", "I48"):
            self.assertIn(pid, result.stderr)
        result = self.run_tool("check", GED, "--root", "Éva Bellmont", "--json")
        self.assertEqual(json.loads(result.stdout)["root"], "I15")
        self.run_tool("check", GED, "--root", "Nobody", status=2)
        self.run_tool("check", "missing-file.ged", status=2)
        self.run_tool("questions", GED, "--max", "0", status=2)
        self.run_tool("questions", GED, "--max", "many", status=2)
        self.run_tool("check", ROOT / "fixtures" / "minimal-vault", status=2)
        path = self.folder / "empty.ged"
        path.write_bytes(b"\0bad\x81data")
        self.run_tool("check", path, status=2)

    def test_markdown_and_json_output(self):
        result = self.run_tool("questions", GED, "--max", 6, "--out", "interview.md")
        self.assertFalse(result.stdout)
        text = (self.folder / "interview.md").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r"^\d+\. ", text, re.M)), 6)
        self.assertIn("permission", text)
        self.assertIn("who said it and when", text)
        self.assertNotIn("Jordan Example", text)
        result = self.run_tool("questions", GED, "--max", 6, "--json")
        self.assertEqual(len(json.loads(result.stdout)["questions"]), 6)
        self.assertNotIn("Alex Example", result.stdout)

    def test_living_vault_research_notes_do_not_enter_reports(self):
        source = "---\ntype: person\nlife_status: living\nname: Kit Example\nroot: true\n---\n"
        source += "## Parent Links\n| [[Parent]] | mother | unsourced | | Private note about a birthday |\n"
        (self.folder / "Child.md").write_text(source, encoding="utf-8")
        (self.folder / "Parent.md").write_text("---\ntype: person\nname: Lee Example\n---\n", encoding="utf-8")
        for options in ([], ["--json"]):
            self.assertNotIn("Private note", self.run_tool("check", self.folder, *options).stdout)

    def test_living_grandparent_details_are_absent_from_outputs(self):
        year = date.today().year - 67
        path = self.folder / "tree.ged"
        path.write_text("0 @A@ INDI\n1 NAME Jo /Example/\n0 @B@ INDI\n1 NAME Kay /Example/\n"
                        "0 @C@ INDI\n1 NAME Private /Example/\n"
                        f"1 BIRT\n2 DATE 17 SEP {year}\n2 PLAC Secretville\n"
                        "1 NOTE Secret note\n1 PHON Secret phone\n1 EMAIL Secret email\n"
                        "0 @D@ INDI\n1 NAME Merle /Example/\n1 DEAT Y\n"
                        "0 @F@ FAM\n1 CHIL @A@\n1 WIFE @B@\n0 @G@ FAM\n1 CHIL @B@\n1 HUSB @C@\n"
                        "1 WIFE @D@\n1 MARR\n2 DATE 1900\n0 TRLR\n", encoding="utf-8")
        for command in ("check", "questions"):
            for options in ([], ["--json"]):
                result = self.run_tool(command, path, *options)
                output = result.stdout + result.stderr
                self.assertNotIn(str(year), output)
                self.assertNotIn("Secret", output)
                if command == "questions":
                    self.assertNotIn("Private Example", result.stdout)
                    self.assertIn("Merle Example", result.stdout)
        self.run_tool("page", path)
        page = (self.folder / "family-page.html").read_text(encoding="utf-8")
        self.assertNotIn("Private Example", page)
        self.assertNotIn(f"17 Sep {year}", page)
        self.assertNotIn("Secretville", page)
        self.run_tool("page", path, "--living", "names", "--title", "Reed & Vale", "--out", "page.html")
        page = (self.folder / "page.html").read_text(encoding="utf-8")
        self.assertIn("Private Example", page)
        self.assertIn("Reed &amp; Vale", page)
        self.assertNotIn(f"17 Sep {year}", page)


if __name__ == "__main__":
    unittest.main()
