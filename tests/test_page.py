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
        html = page.render(tree)
        self.assertNotRegex(html, r"(?i)robin[\s_]+private")
        self.assertIn("a living relative", html)
        for secret in ("Sam Hidden", "Secretville", "1969", str(RECENT), "1943"):
            self.assertNotIn(secret, html)
        named = page.render(tree, living="names")
        self.assertIn("Sam Hidden", named)
        for secret in ("Secretville", "1969", str(RECENT), "1943"):
            self.assertNotIn(secret, named)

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
        html = page.render(tree, title="<img src=x onerror=alert(1)>")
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
            model.Event("burial", dates.parse_date("1901")), model.Event("occupation", note="Baker"),
            model.Event("marriage", dates.parse_date("1870")), model.Event("birth", dates.parse_date("1850")),
            model.Event("death", dates.parse_date("1901"))])
        rows = page._events(person, lambda text: text or "", False)
        self.assertEqual([row["what"] for row in rows], ["Born", "Married", "Worked as", "Died", "Buried"])

    def test_short_dates_and_relationship_words(self):
        for text, short in (("12 MAR 1850", "1850"), ("ABT 1850", "about 1850"), ("1850/51", "1850/51"),
                            ("BEF 1850", "before 1850"), ("AFT 1850", "after 1850"),
                            ("BET 1800 AND 1850", "1800 or later"), ("spring", "spring")):
            self.assertEqual(dates.parse_date(text).short, short)
        self.assertEqual([model.relationship(n, "F") for n in range(1, 7)],
                         ["start of this tree", "mother", "grandmother", "great-grandmother",
                          "great-great-grandmother", "3 times great-grandmother"])
        self.assertEqual(model.relationship(3, None), "grandparent")


if __name__ == "__main__":
    unittest.main()
