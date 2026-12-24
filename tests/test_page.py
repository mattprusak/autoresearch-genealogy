"""The family page must never carry a living person's details."""

from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GED = ROOT / "fixtures" / "example-family.ged"
VAULT = ROOT / "fixtures" / "example-vault"
sys.path.insert(0, str(ROOT / "scripts"))

from treekit import check, dates, model, page

RECENT = date.today().year - 50


def data_in(html):
    """Read the page the way the browser does."""
    return json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', html, re.S)[1])


class PageTests(unittest.TestCase):
    def gedcom(self, text):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "tree.ged"
        path.write_text(text, encoding="utf-8")
        return model.load(path)

    def test_page_shows_the_same_numbers_as_the_check(self):
        tree = model.load(GED)
        report = check.analyze(tree)
        data = data_in(page.render(tree))
        self.assertEqual(data["counts"]["ancestors"], report.ancestors)
        self.assertEqual(data["counts"]["proved"], report.proved)
        self.assertEqual(data["counts"]["known"], report.known)
        self.assertEqual([step["behind"] for step in data["steps"]],
                         [len(step.behind) for step in report.weak_steps])
        for card in data["people"].values():
            for parent in card["parents"]:
                self.assertIn(parent["id"], data["people"])

    def test_no_living_name_or_id_from_the_fixtures(self):
        for source in (GED, VAULT):
            tree = model.load(source)
            html = page.render(tree)
            self.assertTrue(any(person.living for person in tree.people.values()))
            for person in tree.people.values():
                if person.living:
                    self.assertNotIn(person.name, html)
                    if source == VAULT:
                        self.assertNotIn(person.id, html)
            self.assertEqual(set(data_in(html)["people"]),
                             {f"p{n}" for n in range(len(check.trace(tree)))})

    def test_living_names_in_other_notes_and_a_shared_marriage(self):
        tree = self.gedcom(
            "0 @A@ INDI\n1 NAME Robin /Private/\n1 BIRT\n2 DATE " + str(RECENT) + "\n"
            "0 @B@ INDI\n1 NAME Kay /Example/\n1 SEX M\n1 BIRT\n2 DATE 1940\n1 DEAT\n2 DATE 2001\n"
            "1 NOTE Informant was Robin  Private, his child. File robin_private.jpg\n"
            "0 @C@ INDI\n1 NAME Sam /Hidden/\n1 SEX F\n1 BIRT\n2 DATE 1943\n"
            "0 @F@ FAM\n1 HUSB @B@\n1 WIFE @C@\n1 CHIL @A@\n1 MARR\n2 DATE 7 JUN 1969\n2 PLAC Secretville\n")
        html = page.render(tree, notes=True)
        self.assertNotRegex(html, r"(?i)robin[\s_]+private")
        for secret in ("Sam Hidden", "Secretville", "1969", str(RECENT), "1943"):
            self.assertNotIn(secret, html)
        named = page.render(tree, living="names")
        self.assertIn("Sam Hidden", named)
        for secret in ("Secretville", "1969", str(RECENT), "1943"):
            self.assertNotIn(secret, named)

    def test_every_name_of_a_living_person_keeps_a_text_off_the_page(self):
        tree = self.gedcom(
            "0 @A@ INDI\n1 NAME Robin Lee /Private/\n2 NICK Robby\n2 _MARNM Married\n1 BIRT\n2 DATE " + str(RECENT) + "\n"
            "0 @B@ INDI\n1 NAME Kay /Private/\n1 SEX M\n1 DEAT Y\n1 BURI\n2 PLAC Grave paid by Robin Private\n"
            "1 OCCU Baker with Robby\n1 SOUR Interview with Private, Robin\n1 SOUR Letter of Robin Married, Marker Lane\n"
            "1 SOUR Kay Private in the 1950 directory, kay@example.test, +1 512 555 0100, (512) 555-0100\n"
            "1 NOTE Kay kept bees.\n2 CONT Robby Married has the hives.\n2 CONT He sang.\n"
            "0 @F@ FAM\n1 HUSB @B@\n1 CHIL @A@\n")
        for living in ("hide", "names"):
            html = page.render(tree, living=living, notes=True)
            card = data_in(html)["people"]["p1"]
            self.assertEqual(card["notes"], ["Kay kept bees.\nHe sang."])
            self.assertEqual(card["events"], [])
            self.assertEqual(card["sources"][:2], [page.HIDDEN_SOURCE] * 2)
            self.assertIn("Kay Private in the 1950 directory", card["sources"][2])
            for secret in ("Robby", "Married", "Marker Lane", "kay@", "555"):
                self.assertNotIn(secret, html.replace("Married to", "").replace('"Married"', ""))

    def test_a_dead_father_keeps_the_name_he_shares_with_his_son(self):
        tree = self.gedcom("0 @A@ INDI\n1 NAME Lou /Example/\n0 @B@ INDI\n1 NAME Lou /Example/\n1 DEAT Y\n"
                           "1 SOUR Burial of Lou Example\n0 @F@ FAM\n1 HUSB @B@\n1 CHIL @A@\n")
        card = data_in(page.render(tree))["people"]["p1"]
        self.assertEqual((card["name"], card["sources"]), ("Lou Example", ["Burial of Lou Example"]))

    def test_notes_stay_off_the_page_until_somebody_asks(self):
        tree = model.load(GED)
        cards = data_in(page.render(tree))["people"].values()
        self.assertFalse(any(card.get("notes") or any(e["note"] for e in card.get("events", [])) for card in cards))
        self.assertGreater(page.notes_left_out(tree), 5)
        self.assertTrue(any(card.get("notes") for card in data_in(page.render(tree, notes=True))["people"].values()))

    def test_nothing_shared_with_a_living_person_shows(self):
        family = ("0 @F@ FAM\n1 HUSB @B@\n1 WIFE @C@\n1 CHIL @A@\n1 RESI\n2 DATE 10 MAY 2019\n2 PLAC Secretville\n"
                  "2 NOTE Secret note\n2 SOUR Secret record\n1 EVEN\n2 TYPE Anniversary\n2 PLAC Secret hall\n"
                  "1 SOUR Secret file\n")
        child = "0 @A@ INDI\n1 NAME Jo /Example/\n{}1 FAMC @F@\n2 PEDI adopted\n2 SOUR Secret paper\n"
        dead, living = "1 DEAT Y\n", f"1 BIRT\n2 DATE {RECENT}\n"
        partner = "0 @C@ INDI\n1 NAME Lee /Example/\n" + living
        for first, second in ((dead, living), (living, dead)):
            tree = self.gedcom(child.format(first) + "0 @B@ INDI\n1 NAME Dee /Example/\n" + second + partner + family)
            for mode in ("hide", "names"):
                html = page.render(tree, living=mode, notes=True)
                self.assertNotIn("Secret", html)
                self.assertNotIn('"kind":"adopted"', html)

    def test_words_in_date_fields_names_and_titles(self):
        tree = self.gedcom(
            "0 @A@ INDI\n1 NAME Jo /Example/\n1 BIRT\n2 DATE 1991\n0 @B@ INDI\n1 NAME Kit /Example/\n1 BIRT\n2 DATE 1964\n"
            "0 @C@ INDI\n1 NAME Fay /Example/\n1 DEAT Y\n1 BIRT\n2 DATE (Jo Example)\n"
            "0 @D@ INDI\n1 NAME Mother of Kit /Example/\n1 DEAT Y\n"
            "0 @F@ FAM\n1 WIFE @B@\n1 CHIL @A@\n0 @G@ FAM\n1 WIFE @C@\n1 HUSB @D@\n1 CHIL @B@\n")
        html = page.render(tree)
        for name in ("Jo Example", "Kit Example"):
            self.assertNotIn(name, html)
            with self.assertRaisesRegex(ValueError, "title"):
                page.render(tree, title=f"{name} and family")
        self.assertIn("Fay Example", " ".join(data_in(html)["questions"]))
        self.assertIn("Jo Example", page.render(tree, title="Jo Example and family", living="names"))

    def test_only_an_unedited_page_counts_as_untouched(self):
        html = page.render(model.load(GED))
        self.assertTrue(page.untouched(html))
        for text in (html.replace("What do you remember?", "She said Tuesday."), html + "Tuesday", "", "1. Tuesday"):
            self.assertFalse(page.untouched(text))

    def test_a_marriage_shows_when_both_have_died(self):
        tree = model.load(GED)
        events = [event["what"] for card in data_in(page.render(tree))["people"].values()
                  for event in card.get("events", [])]
        self.assertIn("Married", events)

    def test_a_step_without_a_record_is_never_called_proved_by_a_record(self):
        tree = self.gedcom("0 @A@ INDI\n1 NAME Jo /Example/\n0 @B@ INDI\n1 NAME Kay /Example/\n1 DEAT Y\n"
                           "0 @F@ FAM\n1 WIFE @B@\n1 CHIL @A@\n")
        self.assertEqual(data_in(page.render(tree))["people"]["p0"]["parents"][0]["tier"], "known")

    def test_a_file_without_ratings_is_not_called_proved(self):
        tree = self.gedcom("0 @A@ INDI\n1 NAME Jo /Example/\n1 DEAT Y\n1 BIRT\n2 SOUR Birth index\n"
                           "0 @B@ INDI\n1 NAME Kay /Example/\n1 DEAT Y\n0 @F@ FAM\n1 WIFE @B@\n1 CHIL @A@\n")
        data = data_in(page.render(tree))
        self.assertFalse(data["rated"])
        self.assertTrue(data["people"]["p1"]["supported"])
        self.assertEqual(data["people"]["p1"]["strength"], "moderate_signal")
        self.assertTrue(data_in(page.render(model.load(GED)))["rated"])

    def test_text_from_the_file_cannot_become_code(self):
        attack = "</script><script>alert(1)</script><!-- & \u2028"
        tree = self.gedcom(
            "0 @A@ INDI\n1 NAME Jo /Example/\n1 DEAT\n2 DATE 1900\n1 NOTE " + attack + "\n")
        html = page.render(tree, title="<img src=x onerror=alert(1)>", notes=True)
        self.assertNotIn("<script>alert", html)
        self.assertNotIn("<img src=x", html)
        self.assertEqual(html.count("</script>"), 2)
        self.assertIn("</script><script>alert(1)</script>", data_in(html)["people"]["p0"]["notes"][0])

    def test_the_page_never_calls_the_internet(self):
        html = page.render(model.load(GED))
        self.assertEqual(set(re.findall(r"https?://[^\"'\s)]+", html)), {"http://www.w3.org/2000/svg"})
        self.assertNotRegex(html, r"(?i)<link\b|@import|\bfetch\(|XMLHttpRequest|url\(")

    def test_life_events_run_from_birth_to_burial(self):
        person = model.Person("X", "Jo Example", events=[
            model.Event("burial", dates.parse_date("1901")), model.Event("occupation", detail="Baker"),
            model.Event("marriage", dates.parse_date("1870")), model.Event("birth", dates.parse_date("1850")),
            model.Event("death", dates.parse_date("1901"))])
        rows = page._events(person, lambda text, instead="": text or "", False, False)
        self.assertEqual([row["what"] for row in rows], ["Born", "Married", "Worked as", "Died", "Buried"])

    def test_short_dates_and_relationship_words(self):
        for text, short in (("12 MAR 1850", "1850"), ("ABT 1850", "about 1850"), ("1850/51", "1850/51"),
                            ("BEF 1850", "before 1850"), ("AFT 1850", "after 1850"),
                            ("BET 1800 AND 1850", "1800 or later"), ("spring", "")):
            self.assertEqual(dates.parse_date(text).short, short)
        self.assertEqual([model.relationship(n, "F") for n in range(1, 7)],
                         ["start of this tree", "mother", "grandmother", "great-grandmother",
                          "great-great-grandmother", "3 times great-grandmother"])
        self.assertEqual(model.relationship(3, None), "grandparent")


if __name__ == "__main__":
    unittest.main()
