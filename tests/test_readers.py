"""Reader tests use only invented people and temporary files."""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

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
        ]
        for raw, lo, hi, label in cases:
            with self.subTest(raw=raw):
                d = parse_date(raw)
                self.assertEqual(d.raw, raw)
                self.assertEqual(d.earliest, date.fromisoformat(lo) if lo else None)
                self.assertEqual(d.latest, date.fromisoformat(hi) if hi else None)
                self.assertEqual(d.display, label)
                self.assertEqual(d.exact_day, lo == hi)

    def test_unknown_calendar_or_invalid_input_never_guesses(self):
        self.assertIsNone(parse_date("  "))
        for raw in ("@#DFRENCH R@ 1 VEND 3", "@#DHEBREW@ 1 TSH 5678", "31 FEB 1900",
                    "AFT 9999", "BEF 0001", "not recorded", "9" * 5000):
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

    def family(self, child="", family="", source="Birth register", status=""):
        return self.read("0 @K@ INDI\n1 NAME Kit /Example/\n1 FAMC @F@\n" + status + child +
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
                    self.assertEqual(link.tier, model.TIERS[tier])
                    self.assertEqual(link.sources, ["Birth register"])
                    self.assertTrue(link.reason.endswith("."))
                    self.assertIn(f"{rating} of 3" if rating else "nobody has rated", link.reason)
        tree = self.family(child="1 SOUR @S@\n1 DEAT\n2 SOUR @S@\n3 QUAY 3\n")
        self.assertEqual(tree.people["K"].parents[0].tier, "unsourced")

    def test_online_trees_and_best_citation(self):
        for name in ("Ancestry Family Trees", "Public Member Trees", "Geni.com", "MyHeritage trees",
                     "WikiTree", "FamilySearch Family Tree", "GEDCOM file", "OneWorldTree"):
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
        # No records here, but the root and their parent A may be living.
        self.assertEqual([link.known for link in root.parents], [True, True])
        self.assertEqual([(link.tier, link.known) for link in tree.people["A"].parents],
                         [("moderate_signal", False), ("strong_signal", True)])
        link = tree.people["B"].parents[0]
        self.assertEqual((link.parent, link.tier, link.settle), ("C", "speculative", "A birth entry"))
        self.assertEqual(model.load(self.folder, "A").root, "A")

    def test_vault_only_has_narrative(self):
        (self.folder / "Family_Tree.md").write_text("# A tree\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Family_Tree.md.*04-gedcom-completeness.md"):
            model.load(self.folder)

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

    def test_unknown_dates_propagate_to_spouses_and_children(self):
        self.note("Me", "name: Root Example\nroot: true\nparents: [Parent]")
        self.note("Parent", "name: Jo Example\nparents: [Grand]")
        self.note("Grand", "name: Ren Example\nparents: [Great]")
        self.note("Great", "name: May Example\nparents: [Far]")
        self.note("Far", "name: Lou Example")
        self.note("Out", "name: Kay Example\nlife_status: living\nspouse: [Partner]")
        self.note("Partner", "name: Quin Example")
        self.note("Child", "name: Pat Example\nparents: [Partner]")
        self.note("Dead", "name: Lee Example\nparents: [Partner]\ndied: 1900")
        tree = model.load(self.folder)
        self.assertEqual({p.id for p in tree.people.values() if p.living},
                         {"Me", "Parent", "Grand", "Great", "Out", "Partner", "Child"})


if __name__ == "__main__":
    unittest.main()
