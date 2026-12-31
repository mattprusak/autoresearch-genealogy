"""Reader tests use only invented people and temporary files."""

from __future__ import annotations

import heapq
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from treekit import check, model
from treekit.dates import parse_date


class DateTests(unittest.TestCase):
    def test_boundaries_and_precision(self):
        cases = [
            ("1904", "1904-01-01", "1904-12-31", "1904"),
            ("FEB 1904", "1904-02-01", "1904-02-29", "Feb 1904"),
            ("3 MAY 1901", "1901-05-03", "1901-05-03", "3 May 1901"),
            ("1901-05-03", "1901-05-03", "1901-05-03", "3 May 1901"),
            ("ABT 1870", "1868-01-01", "1872-12-31", "about 1870"),
            ("c. 1870", "1868-01-01", "1872-12-31", "about 1870"),
            ("EST 1870", "1868-01-01", "1872-12-31", "estimated 1870"),
            ("CAL 1870", "1869-01-01", "1871-12-31", "calculated 1870"),
            ("BEF 1870", None, "1869-12-31", "before 1870"),
            ("AFT 3 MAY 1901", "1901-05-04", None, "after 3 May 1901"),
            ("BET 1870 AND 1875", "1870-01-01", "1875-12-31", "between 1870 and 1875"),
            ("FROM 1870 TO 1875", "1870-01-01", "1875-12-31", "from 1870 to 1875"),
            ("FROM MAY 1901", "1901-05-01", None, "from May 1901"),
            ("TO MAY 1901", None, "1901-05-31", "to May 1901"),
            ("INT 1900 (estimated)", "1900-01-01", "1900-12-31", "interpreted as 1900"),
            ("1731/32", "1731-01-01", "1732-12-31", "1731/32"),
            ("4 MAR 1699/00", "1699-03-04", "1700-03-04", "4 Mar 1699/00"),
            ("1904 or 1905", "1904-01-01", "1905-12-31", "1904 or 1905"),
            # The spellings that Ancestry, MyHeritage and older programs write.
            ("Abt. 1850", "1848-01-01", "1852-12-31", "about 1850"),
            ("about 1850", "1848-01-01", "1852-12-31", "about 1850"),
            ("approx. 1850", "1848-01-01", "1852-12-31", "about 1850"),
            ("Around May 1850", "1848-05-01", "1852-05-31", "about May 1850"),
            ("1850?", "1848-01-01", "1852-12-31", "about 1850"),
            ("Bef. 3 May 1901", None, "1901-05-02", "before 3 May 1901"),
            ("Aft. 1890", "1891-01-01", None, "after 1890"),
            ("Bet. 1850\u20131855", "1850-01-01", "1855-12-31", "between 1850 and 1855"),
            ("1850-1855", "1850-01-01", "1855-12-31", "1850 to 1855"),
            ("1850s", "1850-01-01", "1859-12-31", "1850s"),
            ("Oct-Nov-Dec 1850", "1850-10-01", "1850-12-31", "Oct to Dec 1850"),
            ("3 September 1901", "1901-09-03", "1901-09-03", "3 Sep 1901"),
            ("Sept. 3, 1901", "1901-09-03", "1901-09-03", "3 Sep 1901"),
            ("13/05/1901", "1901-05-13", "1901-05-13", "13 May 1901"),
        ]
        for raw, lo, hi, label in cases:
            with self.subTest(raw=raw):
                d = parse_date(raw)
                self.assertEqual(d.raw, raw)
                self.assertEqual(d.earliest, date.fromisoformat(lo) if lo else None)
                self.assertEqual(d.latest, date.fromisoformat(hi) if hi else None)
                self.assertEqual(d.display, label)
                self.assertEqual(d.exact_day, lo == hi)

    def test_day_first_or_month_first_keeps_both_readings(self):
        d = parse_date("03/05/1901")
        self.assertEqual((d.earliest, d.latest), (date(1901, 3, 5), date(1901, 5, 3)))
        self.assertEqual(d.display, "03/05/1901")
        self.assertTrue(d.exact_day)  # A living person's birthday is still a birthday.
        self.assertEqual(parse_date("AFT 03/05/1901").earliest, date(1901, 3, 6))
        self.assertEqual(parse_date("BEF 03/05/1901").latest, date(1901, 5, 2))
        d = parse_date("1945/04/01")
        self.assertEqual((d.earliest, d.latest, d.exact_day), (date(1945, 4, 1), date(1945, 4, 1), True))

    def test_other_calendars(self):
        for raw, lo, hi, short in [
            ("@#DJULIAN@ 5 FEB 1700", (1700, 2, 5), (1700, 2, 18), "1700"),
            ("@#DJULIAN@ 31 DEC 1699", (1699, 12, 31), (1700, 1, 13), "1699"),
            ("JULIAN 1700", (1700, 1, 1), (1701, 1, 13), "1700"),
            ("29 FEB 1900", (1900, 2, 28), (1900, 3, 1), "1900"),
            ("29 FEB 1699/00", (1699, 2, 28), (1700, 3, 1), "1699/00"),
            ("@#DFRENCH R@ 1 VEND 3", (1794, 9, 22), (1795, 9, 24), "1794/95"),
            ("@#DHEBREW@ 1 TSH 5678", (1917, 9, 1), (1918, 10, 10), "1917/18"),
        ]:
            with self.subTest(raw=raw):
                d = parse_date(raw)
                self.assertEqual((d.raw, d.earliest, d.latest, d.short), (raw, date(*lo), date(*hi), short))
        self.assertIn("Julian", parse_date("@#DJULIAN@ 5 FEB 1700").display)

    def test_an_unknown_last_digit_means_a_decade(self):
        for raw, first, last in (("199?", 1990, 1999), ("(199 ?)", 1990, 1999), ("ABT 185?", 1848, 1861), ("850?", 848, 852)):
            with self.subTest(raw=raw):
                d = parse_date(raw)
                self.assertEqual((d.earliest.year, d.latest.year), (first, last))
        self.assertIsNone(parse_date("5 MAY 199?").latest)

    def test_invalid_input_never_guesses(self):
        self.assertIsNone(parse_date("  "))
        for raw in ("31 FEB 1900", "31/02/1901", "@#DHEBREW@ BET 1 AND 2", "1901/05", "44 B.C.",
                    "AFT 9999", "TO 9999", "BEF 0001", "not recorded",
                    "2000-13-01", "03/04/0000", "1945/13/01", "9" * 5000):
            d = parse_date(raw)
            self.assertEqual((d.raw, d.display, d.earliest, d.latest), (raw, raw, None, None))
            self.assertFalse(d.exact_day)


class ReaderTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.ged = self.folder / "sample.ged"

    def read(self, text, encoding="utf-8", root=None):
        self.ged.write_bytes(text.encode(encoding))
        return model.load(self.ged, root)

    def note(self, stem, metadata, body=""):
        path = self.folder / f"{stem}.md"
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"---\ntype: person\n{metadata}\n---\n{body}\n", encoding="utf-8")

    def test_encodings_and_malformed_lines(self):
        ged = "0 HEAD\n1 CHAR UTF-8\n0 @I1@ INDI\n1 NAME Léa /Méron/\n0 TRLR\n"
        for encoding in ("utf-8", "utf-8-sig", "utf-16", "utf-16-be", "utf-16-le", "cp1252"):
            with self.subTest(encoding=encoding):
                tree = self.read(ged, encoding)
                self.assertEqual(tree.people["I1"].name, "Léa Méron")
        tree = self.read(ged.replace("UTF-8", "ANSEL"), "cp1252")
        self.assertIn("ANSEL", " ".join(tree.warnings))
        tree = self.read("garbage\n0 @I@ INDI\n4 DATE 1900\n1 NAME Jo /Example/\n"
                         "999999999999 BIRT\n1 NOTE Still here\n0 INDI\n0 TRLR")
        self.assertEqual(tree.skipped_lines, 4)
        self.assertIn("4 unreadable", " ".join(tree.warnings))
        self.assertEqual(tree.people["I"].notes, ["Still here"])

    def test_a_few_broken_letters_do_not_garble_the_rest(self):
        text = ("0 HEAD\n1 CHAR UTF-8\n0 @A@ INDI\n1 NAME \u00c1rp\u00e1d /Marl\u00f3/\n1 NOTE caf#\n1 FAMC @F@\n"
                "0 @B@ INDI\n1 NAME \u017dofia /L\u00e1zn\u00e1/\n0 @F@ FAM\n1 WIFE @B@\n1 CHIL @A@\n")
        self.ged.write_bytes(text.encode("utf-8").replace(b"#", b"\xc3"))
        tree = model.load(self.ged)
        self.assertEqual([p.name for p in tree.people.values()], ["\u00c1rp\u00e1d Marl\u00f3", "\u017dofia L\u00e1zn\u00e1"])
        self.assertEqual(tree.skipped_lines, 0)
        self.assertIn("could not be read on 1 line.", " ".join(tree.warnings))
        self.ged.write_bytes(b"0 HEAD\n1 CHAR UTF-8\n0 @A@ INDI\n1 NAME Zo\xc3\xab /Example/\n1 NOTE \xc3 \xc3\n")
        self.assertEqual(model.load(self.ged).people["A"].name, "Zo\u00eb Example")

    def family(self, child="", family="", source="Birth register", status=""):
        """A child who has died, so that a missing record is never taken as known."""
        return self.read("0 @K@ INDI\n1 NAME Kit /Example/\n1 DEAT Y\n1 FAMC @F@\n" + status + child +
                         "0 @P@ INDI\n1 NAME Pat /Example/\n0 @F@ FAM\n1 WIFE @P@\n"
                         "1 CHIL @K@\n" + family + "0 @S@ SOUR\n1 TITL " + source + "\n0 TRLR")

    def test_citation_locations_ratings_and_reasons(self):
        for tag in ("BIRT", "BAPM", "CHR", "FAMC", "FAM"):
            for rating, tier in [("3", 0), ("2", 1), ("", 1), ("1", 2), ("0", 2)]:
                with self.subTest(tag=tag, rating=rating):
                    lev = 1 if tag == "FAM" else 2
                    lines = f"{lev} SOUR @S@\n"
                    if rating:
                        lines += f"{lev + 1} QUAY {rating}\n"
                    if tag not in ("FAMC", "FAM"):
                        lines = f"1 {tag}\n" + lines
                    tree = self.family(family=lines) if tag == "FAM" else self.family(child=lines)
                    link = tree.people["K"].parents[0]
                    # A marriage entry can sit on the family and name no children.
                    whole = tag == "FAM" and rating == "3"
                    self.assertEqual(link.tier, model.TIERS[max(tier, whole)])
                    self.assertEqual(link.sources, ["Birth register"])
                    self.assertTrue(link.reason.endswith("."))
                    self.assertIn("names this child" if whole else f"{rating} of 3" if rating
                                  else "nobody has rated", link.reason)
        tree = self.family(child="1 SOUR @S@\n1 DEAT\n2 SOUR @S@\n3 QUAY 3\n")
        self.assertEqual(tree.people["K"].parents[0].tier, "unsourced")

    def test_online_trees_and_best_citation(self):
        for name in ("Ancestry Family Trees", "Public Member Trees", "Geni.com", "MyHeritage trees",
                     "WikiTree", "FamilySearch Family Tree", "GEDCOM file", "OneWorldTree",
                     "Geneanet Community Trees Index", "Ancestral File"):
            with self.subTest(name=name):
                tree = self.family(child="2 SOUR @S@\n3 QUAY 3\n", source=name)
                link = tree.people["K"].parents[0]
                self.assertEqual(link.tier, "speculative")
                self.assertIn("another family tree", link.reason)
        tree = self.family(child="2 SOUR @S@\n3 QUAY 3\n", source="Geni",
                           family="1 SOUR Baptism register\n2 QUAY 2\n")
        self.assertEqual(tree.people["K"].parents[0].tier, "moderate_signal")

    def test_missing_title_and_blank_family_references(self):
        tree = self.family(child="2 SOUR @MISSING@\n")
        self.assertIn("no source title", " ".join(tree.warnings))
        self.assertEqual(tree.people["K"].parents[0].tier, "moderate_signal")
        tree = self.read("0 @K@ INDI\n1 FAMC\n0 @P@ INDI\n1 FAMS\n")
        self.assertFalse(tree.people["K"].parents)
        self.assertEqual(tree.skipped_lines, 2)

    def test_a_source_on_the_person_is_not_a_source_for_the_parent(self):
        link = self.family(child="1 SOUR @S@\n2 QUAY 3\n").people["K"].parents[0]
        self.assertEqual((link.tier, link.reason), ("unsourced", model.ELSEWHERE))

    def test_a_file_without_ratings_never_says_proved(self):
        tree = self.family(child="1 BIRT\n2 SOUR @S@\n")
        report = check.analyze(tree)
        self.assertEqual((report.rated, report.proved, report.weak_steps), (False, 1, []))
        text = check.render(tree, report)
        self.assertIn("all have a source", text)
        self.assertNotIn("How much of this tree is proved", text)
        # One rating anywhere means the owner rates sources, so an unrated one is a gap.
        tree = self.family(child="1 BIRT\n2 SOUR @S@\n1 OCCU Baker\n2 SOUR @S@\n3 QUAY 3\n")
        report = check.analyze(tree)
        self.assertEqual((report.rated, report.proved, len(report.weak_steps)), (True, 0, 1))
        # An online tree is still weak, and a file with no sources at all has nothing to explain.
        self.assertEqual(len(check.weak_steps(self.family(child="1 BIRT\n2 SOUR @S@\n", source="Geni"))), 1)
        tree = self.family()
        self.assertFalse(tree.rated)
        self.assertNotIn("Nobody has rated", check.render(tree, check.analyze(tree)))

    def test_known_steps_are_an_assumption_and_not_proof(self):
        for sources in ("", "1 BIRT\n2 SOUR Register\n", "1 BIRT\n2 SOUR Register\n3 QUAY 3\n"):
            with self.subTest(sources=sources):
                tree = self.read("0 @A@ INDI\n1 NAME Jo /Example/\n" + sources + "0 @B@ INDI\n1 NAME Kay /Example/\n"
                                 "1 DEAT Y\n0 @F@ FAM\n1 WIFE @B@\n1 CHIL @A@\n")
                report = check.analyze(tree)
                proved = int("QUAY" in sources)
                self.assertEqual((report.proved, report.known, report.rated), (proved, 1 - proved, bool(proved)))
                if not proved:
                    self.assertIn("1 more is known to your family", check.render(tree, report))

    def test_a_birth_mother_beside_a_stepfather(self):
        people = ("0 @K@ INDI\n1 NAME Kit /Example/\n1 DEAT Y\n1 FAMC @F@\n2 PEDI step\n1 FAMC @G@\n2 PEDI birth\n"
                  "2 STAT proven\n0 @M@ INDI\n1 NAME Mary /Example/\n0 @S@ INDI\n1 NAME Bob /Example/\n"
                  "0 @D@ INDI\n1 NAME Al /Example/\n0 @F@ FAM\n1 HUSB @S@\n1 WIFE @M@\n1 CHIL @K@\n"
                  "0 @G@ FAM\n1 HUSB @D@\n1 WIFE @M@\n1 CHIL @K@\n")
        links = {link.parent: (link.kind, link.tier) for link in self.read(people).people["K"].parents}
        self.assertEqual(links, {"S": ("step", "unsourced"), "M": ("birth", "strong_signal"),
                                 "D": ("birth", "strong_signal")})
        self.assertEqual(self.read(people).people["M"].children, ["K"])

    def test_a_birth_record_proves_only_the_birth_family(self):
        people = ("0 @K@ INDI\n1 NAME Kit /Example/\n1 DEAT Y\n1 BIRT\n2 SOUR Birth certificate\n3 QUAY 3\n{}"
                  "1 FAMC @F@\n2 PEDI birth\n1 FAMC @G@\n2 PEDI {}\n{}"
                  "0 @M@ INDI\n1 NAME Mary /Example/\n0 @N@ INDI\n1 NAME Nell /Example/\n"
                  "0 @F@ FAM\n1 WIFE @M@\n1 CHIL @K@\n0 @G@ FAM\n1 WIFE @N@\n1 CHIL @K@\n")
        order = "2 SOUR Adoption order\n3 QUAY 3\n"
        for family, kind, extra, tiers in (
                ("", "adopted", "", ("strong_signal", "unsourced")),
                ("2 FAMC @F@\n", "birth", "", ("strong_signal", "unsourced")),
                ("2 FAMC @G@\n", "adopted", "", ("unsourced", "strong_signal")),
                ("", "adopted", order, ("strong_signal", "strong_signal"))):
            with self.subTest(family=family, kind=kind, extra=extra):
                links = self.read(people.format(family, kind, extra)).people["K"].parents
                self.assertEqual(tuple(link.tier for link in links), tiers)
        # A certificate tied to the family of a mother and a stepfather names the mother.
        tree = self.read("0 @K@ INDI\n1 NAME Kit /Example/\n1 DEAT Y\n1 BIRT\n2 FAMC @F@\n2 SOUR Birth certificate\n3 QUAY 3\n"
                         "0 @M@ INDI\n1 NAME Mary /Example/\n0 @S@ INDI\n1 NAME Bob /Example/\n"
                         "0 @F@ FAM\n1 HUSB @S@\n1 WIFE @M@\n1 CHIL @K@\n2 _FREL Step\n2 _MREL Natural\n")
        self.assertEqual({link.parent: link.tier for link in tree.people["K"].parents},
                         {"S": "unsourced", "M": "strong_signal"})

    def test_which_record_speaks_for_which_parent(self):
        ged = ("0 @K@ INDI\n1 NAME Kit /Example/\n1 DEAT Y\n1 {}\n2 FAMC @F@\n2 SOUR Entry\n3 QUAY 3\n"
               "0 @M@ INDI\n1 NAME Mary /Example/\n0 @S@ INDI\n1 NAME Bob /Example/\n"
               "0 @F@ FAM\n1 HUSB @S@\n1 WIFE @M@\n1 CHIL @K@\n{}")
        for tag, father, mother, tiers in (
                ("BIRT", "Step", "", (3, 0)), ("BIRT", "Step", "Natural", (3, 0)), ("BIRT", "Foster", "Foster", (3, 3)),
                ("BIRT", "Adopted", "Natural", (3, 0)), ("BIRT", "Adopted", "Adopted", (0, 0)), ("BIRT", "", "", (0, 0)),
                ("CHR", "Adopted", "Natural", (0, 0))):
            with self.subTest(tag=tag, father=father, mother=mother):
                kinds = "".join(f"2 {name} {kind}\n" for name, kind in (("_FREL", father), ("_MREL", mother)) if kind)
                tiers_now = {link.parent: link.tier for link in self.read(ged.format(tag, kinds)).people["K"].parents}
                self.assertEqual(tiers_now, {"S": model.TIERS[tiers[0]], "M": model.TIERS[tiers[1]]})

    def test_each_parent_has_a_relationship_in_family_tree_maker_files(self):
        tree = self.read("0 @K@ INDI\n1 NAME Kit /Example/\n1 DEAT Y\n0 @M@ INDI\n1 NAME Mary /Example/\n1 SEX F\n"
                         "0 @S@ INDI\n1 NAME Bob /Example/\n1 SEX M\n0 @F@ FAM\n1 HUSB @S@\n1 WIFE @M@\n"
                         "1 CHIL @K@\n2 _FREL Step\n2 _MREL Natural\n")
        self.assertEqual({link.parent: link.kind for link in tree.people["K"].parents}, {"S": "step", "M": "birth"})

    def test_two_mothers(self):
        tree = self.read("0 @K@ INDI\n1 NAME Kit /Example/\n0 @A@ INDI\n1 NAME Ann /Example/\n1 SEX F\n"
                         "0 @B@ INDI\n1 NAME Beth /Example/\n1 SEX F\n0 @F@ FAM\n1 HUSB @A@\n1 WIFE @B@\n1 CHIL @K@\n")
        self.assertEqual([link.role for link in tree.people["K"].parents], ["mother", "mother"])

    def test_status_and_continuations(self):
        tree = self.family(status="2 STAT proven\n2 PEDI adopted\n", child="2 SOUR @S@\n",
                           source="Birth regis\n2 CONC ter\n2 CONT Second volume")
        link = tree.people["K"].parents[0]
        self.assertEqual((link.tier, link.kind, link.role), ("strong_signal", "adopted", "mother"))
        self.assertEqual(link.sources, ["Birth register\nSecond volume"])
        tree = self.family(status="2 STAT challenged\n", child="2 SOUR @S@\n3 QUAY 3\n")
        self.assertEqual(tree.people["K"].parents[0].tier, "speculative")
        tree = self.family(status="2 STAT disproven\n")
        self.assertEqual(list(check.trace(tree)), ["K"])
        self.assertIn("disproven", [p.code for p in check.problems(tree)])
        self.assertFalse(tree.people["P"].children)

    def test_root_names_and_one_sided_relationships(self):
        tree = self.read("0 @P@ INDI\n1 NAME Ana /Example/\n1 FAMS @F@\n"
                         "0 @K@ INDI\n1 NAME Bláir /Vale/\n1 FAMC @F@\n0 @F@ FAM\n")
        self.assertEqual(tree.root, "K")
        self.assertEqual(tree.people["P"].children, ["K"])
        self.assertEqual(model.load(self.ged, "BLAIR VALE").root, "K")
        self.assertEqual(model.load(self.ged, "@P@").root, "P")
        tree = self.read("0 @P@ INDI\n1 NAME Jo /Example/\n0 @K@ INDI\n1 NAME Jo /Example/\n")
        self.assertEqual(tree.root, "P")
        with self.assertRaisesRegex(ValueError, r"Jo Example \(P\).*Jo Example \(K\)"):
            model.load(self.ged, "Jo Example")
        with self.assertRaisesRegex(ValueError, "could not find"):
            model.load(self.ged, "Missing")

    def test_vault_subset_and_fallbacks(self):
        self.note("Root", 'name: "June #1 Example" # an inline comment\nroot: true\nid: K\n'
                          'parents: [A, "B"]\nspouse:\n  - S\nsources: ["Book, volume 1", Ledger]\n'
                          'born: YYYY-MM-DD\nevidence_tier: strong_signal')
        self.note("Parent_A", "name: 'Jo Example'\nid: A\nparents:\n  - C\n  - D",
                  "## Vital Information\n| Father | [[Parent_C]] | [[Register]] |\n"
                  "| Mother | [[Parent_D]] | [source] |")
        self.note("Parent_B", "name: Anne Example\nid: B",
                  "## Parent Links\n| Parent | Role | Tier | Source | Need |\n|---|---|---|---|---|\n"
                  "| [[Parent_C]] | father | speculative | [[Census]] | A birth entry |\n")
        self.note("Parent_C", "name: Ren Example\nid: C")
        self.note("Parent_D", "name: Rae Example\nid: D")
        self.note("Spouse", "name: Sam Example\nid: S")
        self.note("Unfilled", 'name: "[Full Name]"\nid: P-XXXXXX')
        self.note("templates/Person", "name: Template Person")
        self.note("Regional", "type: region\nname: Region Example")
        tree = model.load(self.folder)
        self.assertEqual(tree.root, "K")
        self.assertEqual(set(tree.people), set("KABCDS"))
        root = tree.people["K"]
        self.assertEqual(root.name, "June #1 Example")
        self.assertEqual(root.sources, ["Book, volume 1", "Ledger"])
        self.assertIsNone(root.birth)
        self.assertEqual(tree.people["S"].spouses, ["K"])
        # No proof here, but the root and their parent A may be living.
        self.assertEqual([link.known for link in root.parents], [True, True])
        self.assertEqual([(link.role, link.tier, link.known) for link in tree.people["A"].parents],
                         [("father", "strong_signal", True), ("mother", "strong_signal", True)])
        link = tree.people["B"].parents[0]
        self.assertEqual((link.parent, link.tier, link.settle), ("C", "speculative", "A birth entry"))
        self.assertEqual(model.load(self.folder, "A").root, "A")

    def test_a_table_for_one_parent_keeps_the_other(self):
        self.note("Kit", "name: Kit Example\nroot: true\ndied: 1980\nparents: [Al, Mary, Other]",
                  "## Vital Information\n| Father | [[Al]] | [[Register]] |\n| Mother | [[Mary]] | [[Register]] |\n"
                  "## Parent Links\n| [[Al]] | father | speculative | [[Register]] | |\n")
        for name in ("Al", "Mary", "Other"):
            self.note(name, f"name: {name} Example\ndied: 1940")
        tree = model.load(self.folder)
        self.assertEqual([(link.parent, link.role, link.tier) for link in tree.people["Kit"].parents],
                         [("Al", "father", "speculative"), ("Mary", "mother", "moderate_signal")])

    def test_vault_only_has_narrative(self):
        (self.folder / "Family_Tree.md").write_text("# A tree\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Family_Tree.md.*04-gedcom-completeness.md"):
            model.load(self.folder)

    def test_a_birth_year_with_an_unknown_last_digit_is_not_long_ago(self):
        tree = self.read("0 @A@ INDI\n1 BIRT\n2 DATE 199?\n0 @B@ INDI\n1 BIRT\n2 DATE 185?\n")
        self.assertEqual([p.id for p in tree.people.values() if p.living], ["A"])

    def test_living_cutoff_burial_contacts_and_overrides(self):
        recent = date.today().year - 40
        old = date.today().year - 111
        tree = self.read(f"0 @A@ INDI\n1 BIRT\n2 DATE 2 MAY {recent}\n1 RESI\n2 ADDR Private\n"
                         "3 PHON Private\n3 EMAIL Private\n0 @B@ INDI\n1 BURI Y\n"
                         "0 @C@ INDI\n1 CREM Y\n0 @D@ INDI\n1 DEAT Y\n"
                         f"0 @E@ INDI\n1 BIRT\n2 DATE {old}\n0 @F@ INDI\n1 DEAT N\n"
                         "0 @Z@ FAM\n1 HUSB @A@\n1 WIFE @F@\n1 CHIL @G@\n0 @G@ INDI\n")
        self.assertEqual({p.id for p in tree.people.values() if p.living}, set("AFG"))
        report = check.analyze(tree)
        self.assertEqual(report.privacy, {"living": 3, "exact_birth_dates": 1, "addresses": 1,
                                          "phones": 1, "emails": 1, "with_details": 1})
        self.note("Ancient", "name: Old Example\nlife_status: living\nborn: 1700")
        self.note("Recent", f"name: Young Example\nlife_status: deceased\nborn: {recent}")
        tree = model.load(self.folder)
        self.assertTrue(tree.people["Ancient"].living)
        self.assertFalse(tree.people["Recent"].living)

    def person(self, *lines):
        return self.read("0 @A@ INDI\n1 NAME Jo /Example/\n" + "".join(line + "\n" for line in lines)).people["A"]

    def test_only_a_real_death_entry_counts(self):
        birth = (f"1 BIRT", f"2 DATE {date.today().year - 90}")
        for entry in (("1 DEAT",), ("1 DEAT", "2 DATE Living"), ("1 DEAT", "2 PLAC Living"), ("1 DEAT Living",),
                      ("1 DEAT", "2 DATE unknown"), ("1 DEAT", "2 DATE"), ("1 DEAT N",), ("1 BURI",),
                      ("1 DEAT", "2 DATE Still alive"), ("1 DEAT", "2 PLAC Unknown"),
                      ("1 DEAT", "2 DATE Living in 2015"), ("1 DEAT", "2 PLAC Still living"), ("1 DEAT", "2 AGE"),
                      ("1 DEAT", "2 AGE 0"), ("1 DEAT", "2 DATE 0000"), ("1 DEAT", "2 SOUR"), ("1 DEAT No",),
                      ("1 DEAT", "2 PLAC not known yet"), ("1 DEAT", "2 CAUS ?"),
                      ("1 DEAT", "2 DATE (not deceased)"), ("1 DEAT Y", "2 DATE (hasn't died)"), ("1 DEAT", "2 DATE Dead?"),
                      ("1 DEAT", "2 DATE unknown if he is dead"),
                      ("1 DEAT", "2 DATE (Deceased: No)"), ("1 DEAT Deceased - no",), ("1 DEAT", "2 DATE may be dead"),
                      ("1 DEAT", "2 DATE Approx. 2020 (death unconfirmed)"), ("1 DEAT", "2 DATE about 2020, unconfirmed death"),
                      ("1 DEAT", "2 DATE (asked in 2024)"), ("1 DEAT", "2 DATE 2024, still with us"), ("1 BURI", "2 DATE never been buried")):
            with self.subTest(entry=entry):
                person = self.person(*birth, *entry)
                self.assertTrue(person.living)
                self.assertFalse(person.death)
        for entry in (("1 DEAT Y",), ("1 DEAT", "2 DATE Abt. 1990"), ("1 DEAT", "2 PLAC Living Springs, Montana"),
                      ("1 DEAT", "2 SOUR Death index"), ("1 DEAT", "2 DATE Deceased"), ("1 BURI", "2 PLAC Town"),
                      ("1 DEAT", "2 CAUS Fever"), ("1 DEAT Killed in action",), ("1 DEAT", "2 DATE died young"),
                      ("1 DEAT", "2 AGE 71y"), ("1 DEAT", "2 DATE died, year not known"),
                      ("1 DEAT Y", "2 DATE ?"), ("1 DEAT Y", "2 DATE unknown"), ("1 DEAT", "2 DATE no date, died young"),
                      ("1 DEAT", "2 DATE spring 2021"), ("1 DEAT", "2 DATE about 2020 (date unconfirmed)"), ("1 DEAT", "2 DATE (2021 in Boston)"), ("1 DEAT", "2 DATE flu of 1968"),
                      ("1 DEAT", "2 PLAC Boston", "2 DATE not known"), ("1 DEAT", "2 PLAC Assisted Living Center, Harbor Town")):
            with self.subTest(entry=entry):
                self.assertFalse(self.person(*birth, *entry).living)
        old = self.person("1 BIRT", "2 DATE Abt. 1850", "1 DEAT")
        self.assertFalse(old.living)
        for died, living in (("living", True), ("no", True), ("not yet", True), ("ask Aunt Jo", True), ("0", True),
                             ("not deceased", True), ("not known to be dead", True),
                             ('"No, checked in 2024"', True), ("asked in 2024", True), ("in 2021, in Boston", False),
                             ("approx. 2020", False), ("possibly 2020?", True), ("around 2020", False),
                             ("yes", False), ("1990", False), ("in childhood", False)):
            with self.subTest(died=died):
                self.note("Kit", f"name: Kit Example\nroot: true\nborn: {date.today().year - 90}\ndied: {died}")
                self.assertEqual(model.load(self.folder).people["Kit"].living, living)

    def test_a_russian_death_entry_follows_the_same_rules(self):
        birth = ("1 BIRT", f"2 DATE {date.today().year - 90}")
        for entry in (("1 DEAT жив",), ("1 DEAT Жива",), ("1 DEAT ещё в живых",), ("1 DEAT живёт в Твери",), ("1 DEAT нет",),
                      ("1 DEAT пока нет",), ("1 DEAT неизвестно",), ("1 DEAT нет данных",), ("1 DEAT н/д",), ("1 DEAT не умер",),
                      ("1 DEAT", "2 DATE жив"), ("1 DEAT", "2 DATE ещё не умерла"), ("1 DEAT", "2 DATE (умер: нет)"),
                      ("1 DEAT", "2 DATE умер?"), ("1 DEAT", "2 DATE неизвестно, умер ли он"), ("1 DEAT", "2 DATE возможно, умер"),
                      ("1 DEAT Y", "2 DATE смерть не подтверждена"), ("1 DEAT", "2 DATE жива, спрошена в 2024"),
                      ("1 DEAT", "2 PLAC жив"), ("1 DEAT", "2 PLAC Неизвестно"), ("1 DEAT", "2 PLAC неизвестно где"),
                      ("1 DEAT", "2 PLAC Ещё жива"), ("1 DEAT", "2 PLAC проживает в Твери"), ("1 DEAT", "2 CAUS неизвестна")):
            with self.subTest(entry=entry):
                person = self.person(*birth, *entry)
                self.assertTrue(person.living)
                self.assertFalse(person.death)
        for entry in (("1 DEAT да",), ("1 DEAT умер",), ("1 DEAT", "2 DATE умерла в детстве"), ("1 DEAT", "2 DATE не жив"),
                      ("1 DEAT нет в живых",), ("1 DEAT", "2 DATE уже нет в живых"), ("1 DEAT", "2 DATE умер, год неизвестен"),
                      ("1 DEAT не вернулся с фронта",), ("1 DEAT пропал без вести",), ("1 DEAT", "2 PLAC Тверь"),
                      ("1 DEAT", "2 PLAC Живой Ключ"), ("1 DEAT", "2 DATE неизвестно", "2 PLAC Тверь"),
                      ("1 DEAT", "2 DATE не позднее 1950"), ("1 DEAT", "2 AGE 71 год"), ("1 DEAT", "2 CAUS тиф")):
            with self.subTest(entry=entry):
                self.assertFalse(self.person(*birth, *entry).living)
        for died, living in (("жив", True), ("нет", True), ("неизвестно", True), ("спросить тётю Аду", True),
                             ("умер", False), ("нет в живых", False), ("1990", False)):
            with self.subTest(died=died):
                self.note("Kit", f"name: Мира Тумова\nroot: true\nborn: {date.today().year - 90}\ndied: {died}")
                self.assertEqual(model.load(self.folder).people["Kit"].living, living)

    def test_russian_letters_in_an_old_encoding(self):
        ged = "0 HEAD\n{}0 @A@ INDI\n1 NAME Мира /Тумова/\n1 DEAT жива\n1 NOTE Kept bees, и сад у неё был\n"
        for char in ("1 CHAR WINDOWS-1251\n", "1 CHAR CP1251\n", "1 CHAR ANSI\n", ""):
            with self.subTest(char=char):
                person = self.read(ged.format(char), "cp1251").people["A"]
                self.assertEqual((person.name, person.living), ("Мира Тумова", True))
        # One odd row of letters does not make a Western file Russian.
        ged = "0 HEAD\n{}0 @A@ INDI\n1 NAME Zoë /Çinar/\n1 NOTE Née à Orléans, élevée à Besançon. ÄÖÜß\n"
        for char in ("1 CHAR WINDOWS-1252\n", "1 CHAR ANSI\n", ""):
            with self.subTest(char=char):
                self.assertEqual(self.read(ged.format(char), "cp1252").people["A"].name, "Zoë Çinar")

    def test_a_name_that_says_living(self):
        old = "1 BIRT\n2 DATE 1850\n"
        self.assertTrue(self.read("0 @A@ INDI\n1 NAME Living /Example/\n" + old).people["A"].living)
        self.assertFalse(self.read("0 @A@ INDI\n1 NAME Living /Example/\n1 DEAT\n2 DATE 2001\n").people["A"].living)

    def test_relatives_show_when_somebody_undated_lived(self):
        year = date.today().year
        ged = (f"0 @K@ INDI\n1 NAME Kit /Example/\n1 BIRT\n2 DATE {year - 35}\n1 FAMC @F@\n"
               f"0 @P@ INDI\n1 NAME Al /Example/\n1 SEX M\n1 BIRT\n2 DATE {year - 62}\n1 FAMC @G@\n"
               f"0 @U@ INDI\n1 NAME Ed /Example/\n1 SEX M\n1 BIRT\n2 DATE {year - 64}\n1 DEAT\n2 DATE {year - 6}\n"
               f"0 @D@ INDI\n1 NAME Dan /Example/\n1 SEX M\n1 BIRT\n2 DATE {year - 86}\n1 DEAT\n2 DATE {year - 11}\n"
               f"0 @S@ INDI\n1 NAME Sam /Example/\n1 SEX M\n1 BIRT\n2 DATE {year - 111}\n1 DEAT\n2 DATE {year - 46}\n"
               "0 @AUNT@ INDI\n1 NAME Betty /Example/\n0 @COUSIN@ INDI\n1 NAME Cass /Example/\n"
               "0 @F@ FAM\n1 HUSB @P@\n1 CHIL @K@\n0 @G@ FAM\n1 HUSB @D@\n1 CHIL @P@\n1 CHIL @U@\n"
               "0 @H@ FAM\n1 HUSB @S@\n1 CHIL @D@\n1 CHIL @AUNT@\n0 @J@ FAM\n1 HUSB @U@\n1 CHIL @COUSIN@\n")
        living = {p.id for p in self.read(ged).people.values() if p.living}
        self.assertEqual(living, {"K", "P", "AUNT", "COUSIN"})
        # An undated father of somebody born in 1850 cannot be living, however close he is to the start.
        ged = ("0 @K@ INDI\n1 NAME Kit /Example/\n1 BIRT\n2 DATE 1850\n1 DEAT\n2 DATE 1910\n"
               "0 @P@ INDI\n1 NAME Al /Example/\n0 @W@ INDI\n1 NAME May /Example/\n"
               "0 @F@ FAM\n1 HUSB @P@\n1 WIFE @W@\n1 CHIL @K@\n")
        self.assertFalse(any(p.living for p in self.read(ged).people.values()))

    def test_nobody_becomes_old_by_a_loop_of_parents(self):
        year = date.today().year - 40
        tree = self.read(f"0 @A@ INDI\n1 NAME Jo /Example/\n0 @B@ INDI\n1 NAME Kay /Example/\n0 @C@ INDI\n"
                         f"1 NAME Lee /Example/\n1 BIRT\n2 DATE {year}\n0 @F@ FAM\n1 HUSB @A@\n1 CHIL @B@\n1 CHIL @C@\n"
                         "0 @G@ FAM\n1 HUSB @B@\n1 CHIL @A@\n")
        self.assertTrue(all(p.living for p in tree.people.values()))

    def test_nobody_is_called_dead_for_being_far_up_the_tree(self):
        year = date.today().year
        people = "".join(f"0 @{i}@ INDI\n1 NAME Test{i} /Example/\n" for i in range(9))
        families = "".join(f"0 @F{i}@ FAM\n1 WIFE @{i + 1}@\n1 CHIL @{i}@\n" for i in range(8))
        self.assertTrue(all(p.living for p in self.read(people + families).people.values()))
        # With a birth date at the start, the ages of the generations add up.
        dated = people.replace("Test0 /Example/\n", f"Test0 /Example/\n1 BIRT\n2 DATE {year - 30}\n")
        living = [p.living for p in self.read(dated + families).people.values()]
        self.assertEqual(living, [True] * 7 + [False] * 2)
        after = dated.replace("Test8 /Example/\n", f"Test8 /Example/\n1 BIRT\n2 DATE AFT {year - 115}\n")
        self.assertFalse(self.read(after + families).people["8"].living)
        young = after.replace(str(year - 30), str(year - 5))
        self.assertTrue(self.read(young + families).people["7"].living)

    def test_two_birth_dates_and_adoption_leave_the_age_open(self):
        old, year = date.today().year - 116, date.today().year
        for second in ("sometime in 1945", "AFT 1905", f"{year - 81}/04/01"):
            with self.subTest(second=second):
                self.assertTrue(self.person("1 BIRT", f"2 DATE {old}", "1 BIRT", f"2 DATE {second}").living)
        self.assertFalse(self.person("1 BIRT", f"2 DATE {old}", "1 BIRT", "2 DATE unknown").living)
        ged = (f"0 @A@ INDI\n1 NAME Jo /Example/\n1 BIRT\n2 DATE {year - 100}\n1 FAMC @F@\n2 PEDI %s\n"
               "0 @B@ INDI\n1 NAME Kay /Example/\n%s0 @F@ FAM\n1 WIFE @B@\n")
        self.assertTrue(self.read(ged % ("adopted", "")).people["B"].living)
        self.assertFalse(self.read(ged % ("birth", "")).people["B"].living)
        self.assertTrue(self.read(ged % ("birth", f"1 RESI\n2 DATE {year - 1}\n")).people["B"].living)

    def test_loops_of_ages_end_quickly(self):
        size = 196
        ged = "".join(f"0 @{i}@ INDI\n1 NAME Test{i} /Example/\n" for i in range(size))
        ged = ged.replace("Test0 /Example/\n", "Test0 /Example/\n1 BIRT\n2 DATE 2000\n")
        ged += "".join(f"0 @F{i}@ FAM\n1 WIFE @{i + 1}@\n1 CHIL @{i}@\n" for i in range(size - 1))
        ged += "".join(f"0 @G{i}@ FAM\n1 WIFE @{i + 2}@\n1 CHIL @{i}@\n" for i in range(167, 194))
        with mock.patch.object(model, "heappop", side_effect=heapq.heappop) as removals:
            self.read(ged)
        self.assertLess(removals.call_count, 10 * size)

    def test_other_names_somebody_goes_by(self):
        person = self.person("2 NICK Jojo", "2 _MARNM Vale", "1 NAME /Carter/", "1 NAME Josephine /Example/")
        self.assertEqual(person.aliases, ["Jo Carter", "Josephine Example", "Jojo", "Jo Vale"])
        self.note("Jo_Vale", "name: Jo Example\naliases: [Josie]\nmaiden_name: Carter")
        self.assertEqual(set(model.load(self.folder).people["Jo_Vale"].aliases), {"Jo Vale", "Josie", "Jo Carter"})

    def test_unknown_dates_propagate_to_spouses_and_children(self):
        self.note("Me", "name: Root Example\nroot: true\nparents: [Parent]")
        self.note("Parent", "name: Jo Example\nparents: [Grand]")
        self.note("Grand", "name: Ren Example\nparents: [Great]")
        self.note("Great", "name: May Example\nparents: [Far]")
        self.note("Far", "name: Lou Example")
        self.note("Out", "name: Kay Example\nlife_status: living\nspouse: [Partner]")
        self.note("Partner", "name: Quin Example")
        self.note("Child", "name: Pat Example\nparents: [Partner]")
        self.note("Dead", "name: Lee Example\nparents: [Partner]\ndied: 1990")
        tree = model.load(self.folder)
        self.assertEqual({p.id for p in tree.people.values() if p.living},
                         {"Me", "Parent", "Grand", "Great", "Far", "Out", "Partner", "Child"})


if __name__ == "__main__":
    unittest.main()
