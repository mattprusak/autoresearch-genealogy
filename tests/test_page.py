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

from treekit import check, dates, i18n, model, page, private, questions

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
        html = page.render(tree, details=True)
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
            "1 NOTE Kay kept bees.\n2 CONT Robby Married has the hives.\n1 NOTE He sang.\n"
            "0 @F@ FAM\n1 HUSB @B@\n1 CHIL @A@\n")
        for living in ("hide", "names"):
            html = page.render(tree, living=living, details=True)
            card = data_in(html)["people"]["p1"]
            self.assertEqual(card["notes"], ["He sang."])
            self.assertEqual(card["events"], [])
            self.assertEqual(card["sources"][0], page.HIDDEN_SOURCE)
            self.assertIn("Kay Private in the 1950 directory", card["sources"][1])
            for secret in ("Robby", "Married", "Marker Lane", "kay@", "555"):
                self.assertNotIn(secret, html.replace("Married to", "").replace('"Married"', ""))

    def test_a_dead_father_keeps_the_name_he_shares_with_his_son(self):
        tree = self.gedcom("0 @A@ INDI\n1 NAME Lou /Example/\n0 @B@ INDI\n1 NAME Lou /Example/\n1 DEAT Y\n"
                           "1 SOUR Letter of Lou Example, Marker Lane\n0 @F@ FAM\n1 HUSB @B@\n1 CHIL @A@\n")
        card = data_in(page.render(tree, details=True))["people"]["p1"]
        # The letter may be from the son, so its title stays off.
        self.assertEqual((card["name"], card["sources"]), ("Lou Example", [page.HIDDEN_SOURCE]))

    def test_free_text_stays_off_the_page_until_somebody_asks(self):
        marks = ["Marker" + letter for letter in "abcdefghijkl"]
        text = ("0 @A@ INDI\n1 NAME Jo /Example/\n1 DEAT Y\n1 BIRT\n2 DATE 1900\n2 SOUR {0}\n2 NOTE {1}\n"
                "1 OCCU {2}\n1 NOTE {3}\n1 SOUR {4}\n1 EVEN\n2 TYPE {5}\n2 PLAC {6}\n1 RESI\n2 PLAC {7}\n"
                "1 BURI {8}\n2 DATE ({9})\n1 FAMC @F@\n2 SOUR {10}\n"
                "0 @B@ INDI\n1 NAME Kay /Example/\n1 DEAT Y\n0 @F@ FAM\n1 WIFE @B@\n1 CHIL @A@\n1 SOUR {11}\n")
        tree = self.gedcom(text.format(*marks))
        html = page.render(tree)
        self.assertNotIn("Marker", html)
        card = data_in(html)["people"]["p0"]
        self.assertEqual((card["cited"], card["parents"][0]["cited"]), (2, 3))
        self.assertEqual(page.details_left_out(tree), 1)
        everything = page.render(tree, details=True)
        self.assertEqual([mark for mark in marks if mark not in everything], ["Markerj"])

        demo = model.load(GED)
        self.assertGreater(page.details_left_out(demo), 5)
        self.assertTrue(any(card.get("notes") for card in data_in(page.render(demo, details=True))["people"].values()))

    def test_remarks_in_names_and_places_stay_off(self):
        tree = self.gedcom(
            "0 @A@ INDI\n1 NAME Robin /Private/\n0 @B@ INDI\n1 NAME Kay /Example/ (daughter's cell 202-555-0143)\n1 SEX F\n"
            "1 DEAT\n2 PLAC Living niece Tansy's house, 19 Fir Row\n1 BURI\n2 PLAC Plot paid by daughter Ivy\n"
            "1 BIRT\n2 PLAC 12 Mill Lane, Ward 5, Springfield, Ohio\n"
            "0 @C@ INDI\n1 NAME Ann (Marsh) /Example/ kay@@example.test\n1 DEAT Y\n"
            "0 @F@ FAM\n1 WIFE @B@\n1 CHIL @A@\n0 @G@ FAM\n1 WIFE @C@\n1 CHIL @B@\n")
        for details in (False, True):
            html = page.render(tree, details=details)
            data = data_in(html)
            self.assertEqual([data["people"][p]["name"] for p in ("p1", "p2")], ["Kay Example", "Ann (Marsh) Example"])
            self.assertEqual(data["people"]["p1"]["events"][0]["where"], "Springfield, Ohio")
            for secret in ("555", "cell", "Tansy", "Fir Row", "Ivy", "Mill Lane", "example.test"):
                self.assertNotIn(secret, html)
        self.assertNotIn("example.test", " ".join(questions.questions(tree, 50)))

    def two_dead(self, first, second="1 NAME Ren /Glim/\n1 DEAT Y\n", child="Livia /Moss/", family=""):
        """A living child, a parent and a grandparent who have died."""
        return self.gedcom(f"0 @A@ INDI\n1 NAME {child}\n0 @B@ INDI\n{second}0 @C@ INDI\n{first}"
                           f"0 @F@ FAM\n1 WIFE @B@\n1 CHIL @A@\n{family}0 @G@ FAM\n1 WIFE @C@\n1 CHIL @B@\n")

    def test_a_remark_behind_a_name_goes_and_the_name_stays(self):
        for written, shown in (
                ("Sona /Rain/ grandmother of Livia Moss", "Sona Rain"), ("Sona /Rain/, Mother of Livia Moss", "Sona Rain"),
                ("Sona Rain and Livia Moss", "Sona Rain"), ("Sona /Rain/ & Livia", "Sona Rain"),
                ("Sona /Rain/, Livia Moss", "Name unknown"), ("Mother of Livia /Moss/", "Name unknown"),
                ("Mother of Ren /Glim/", "Mother of Ren Glim"), ("Livia /Moss/ Sr.", "Livia Moss Sr."), ("Livia Moss Sr.", "Livia Moss Sr."),
                ("Julia /Child/", "Julia Child"), ("Mary (Jones) /Smith/", "Mary (Jones) Smith"), ("Ann /With/", "Ann With"),
                ("Li\u00e8vre /d\u2019Aub\u00e9/", "Li\u00e8vre d\u2019Aub\u00e9"), ("Mary of /Modena/", "Mary of Modena"),
                ("\u0417\u043b\u0430\u0442\u0430 /\u0412\u0435\u0440\u0435\u0441\u043a/", "\u0417\u043b\u0430\u0442\u0430 \u0412\u0435\u0440\u0435\u0441\u043a")):
            with self.subTest(written=written):
                tree = self.two_dead(f"1 NAME {written}\n1 DEAT Y\n")
                html = page.render(tree)
                self.assertEqual(data_in(html)["people"]["p2"]["name"], shown)
                if "Livia" not in shown:
                    self.assertNotIn("Livia", html)

    def test_maiden_names_of_the_living_and_the_dead(self):
        for alive, surname, both in (("Kay Example (née Reed)", "Example", ("Kay Example", "Kay Reed")),
                                     ("Вера Соколова (урожд. Иванова)", "Соколов / Иванов", ("Вера Соколова", "Вера Иванова"))):
            living = private.Living(model.Tree({"L": model.Person("L", alive, surname, living=True)}, root="L"))
            for name in both:
                self.assertTrue(living.named_in(f"Letter from {name}"), name)
        for name in ("Ann Lee (née Reed)", "Ольга Петрова (урожд. Иванова)"):
            self.assertEqual(living.name(model.Person("D", name, name.split()[1])), name)

    def test_russian_remarks_go_and_a_name_in_index_order_is_no_place(self):
        living = private.Living(model.Tree({"L": model.Person("L", "Мира Тумова", "Тумова", living=True)}, root="L"))
        for name in ("Ада Валь (мать Миры Тумовой)", "Ада Валь, мать Миры"):
            self.assertEqual(living.name(model.Person("D", name, "Валь")), "Ада Валь")
        self.assertEqual(living.place("Тумова, Мира"), "")
        self.assertEqual(living.place("Тумова, Россия"), "Тумова, Россия")
        living = private.Living(model.Tree({"L": model.Person("L", "Jordan Luma Quill", "Quill", living=True)}, root="L"))
        for place in ("Quill,, Jordan Luma", "Quill, 12 Mill Street, Jordan Luma", "Jordan Luma, Quill"):
            self.assertEqual(living.place(place), "", place)
        for place in ("Quill, Jordan", "Quill County, Ohio"):
            self.assertEqual(living.place(place), place)

    def living_people(self, *names):
        return private.Living(model.Tree({name: model.Person(name, name, name.split()[-1], living=True) for name in names}, root=names[0]))

    def test_russian_names_are_found_in_every_case(self):
        for name, texts in (
                ("Мира Тумова", ("Письмо от Миры Тумовой", "Передано Мире Тумовой", "Тумову Миру спросить", "Записано с Мирой Ивановной Тумовой")),
                ("Андрей Покровский", ("Рассказ Андрея Покровского", "Андрею Покровскому", "вместе с Андреем Покровским", "об Андрее Покровском")),
                ("Мария Белая", ("Марии Белой", "Марию Белую", "с Марией Белой")), ("Игорь Валь", ("Игоря Валя", "с Игорем Валем")),
                ("Павел Кравец", ("Павла Кравца", "Павлу Кравцу")), ("Лев Тумов", ("Льва Тумова", "со Львом Тумовым", "Лев и Ада Тумовы")),
                ("Ада Тумченко", ("Аде Тумченко",)), ("Zoë Vale", ("Letter from Zoe Vale",))):
            living = self.living_people(name)
            for text in (name, *texts):
                with self.subTest(text=text):
                    self.assertTrue(living.named_in(text))
                    self.assertEqual(living.clean(text), "")
        living = self.living_people("Мира Тумова")
        for text in ("Мира Валь", "Ада Тумова", "мир и труд", "Ревизская сказка деревни Тумово"):
            self.assertEqual(living.clean(text), text)
        tree = self.two_dead("1 NAME Ада /Валь/\n1 DEAT Y\n", child="Мира /Тумова/")
        with self.assertRaisesRegex(ValueError, "title"):
            page.render(tree, title="Семья Миры Тумовой")

    def test_the_dead_keep_russian_names_that_look_like_another_case(self):
        living = self.living_people("Александра Валь", "Иван Тумов")
        for name in ("Александр Валь", "Иван Тумов", "Дед Иван Тумов", "Ада Валь", "Иван Дедов", "Анна Сынова", "Пётр Внуков"):
            self.assertEqual(living.name(model.Person("D", name, name.split()[-1])), name)
        for name in ("Дед Ивана Тумова", "Мать Александры Валь"):
            for check_living in (True, False):
                self.assertEqual(living.name(model.Person("D", name, name.split()[-1]), check_living=check_living), "", name)
        for name in ("Ада Валь и Иван Тумов", "Ада Валь, у дочери Александры", "Ада Валь (со слов Ивана)", "Ада Валь (жива)",
                     "Ада Валь (тел. 12-34-56)", "Ада Валь, бабушка Ивана"):
            self.assertEqual(living.name(model.Person("D", name, "Валь")), "Ада Валь", name)

    def test_russian_places_stay_and_remarks_go(self):
        living = self.living_people("Мира Тумова")
        for place in ("Тверь", "с. Дедово, Тверская губерния", "Братск", "Сестрорецк", "Живой Ключ, Тверская губерния", "Дом престарелых, Тверь",
                      "Церковь Казанской иконы Божией матери, Тверь", "Троицкий собор, Тверь", "Мирный, Тверская губерния"):
            self.assertEqual(living.place(place), place)
        for remark in ("у дочери, Тверь", "Тверь, со слов внучки", "живёт в Твери", "Проживает в Твери", "дом Миры, Тверь", "Квартира Миры, Тверь",
                       "у Миры Тумовой, Тверь", "рядом с мужем, Тверь", "могила отца, Тверь"):
            self.assertEqual(living.place(remark), "", remark)

    def test_russian_phone_numbers_and_remarks_about_the_living_go(self):
        living = self.living_people("Мира Тумова")
        for number in ("8 (495) 123-45-67", "8-903-123-45-67", "8 903 123 45 67", "8(4822)12-34-56", "+7 495 123-45-67", "(495) 123-45-67",
                       "495 123-45-67", "123-45-67", "89031234567", "тел. 12-34-56", "Телефон: 2-34-56", "моб. 903 1234567"):
            with self.subTest(number=number):
                self.assertNotRegex(living.clean(f"Архив, {number}, Тверь"), r"\d")
        for text in ("Архив, ф. 350, оп. 2, д. 1234", "12-03-1890", "1890-12-31", "Перепись 1897, № 123-45", "1850-1860, 1861-1870"):
            self.assertEqual(living.clean(text), text)
        for text in ("Живёт в Твери", "сын жив", "Проживает у дочери", "ещё в живых"):
            self.assertEqual(living.clean(text), "", text)
        self.assertEqual(living.clean("Жил в Твери, держал пчёл"), "Жил в Твери, держал пчёл")

    def test_a_note_that_somebody_survived_stays(self):
        living = self.living_people("Мира Тумова")
        for text in ("Был ранен под Ржевом, остался жив", "Осталась жива после блокады", "Из всей роты остался в живых один"):
            self.assertEqual(living.clean(text), text)
        for text in ("Сын остался жив", "Мира Тумова осталась жива", "Остался жив, живёт в Твери", "Остались живы", "Жив на 1985 г."):
            self.assertEqual(living.clean(text), "", text)

    def test_nothing_about_a_living_person_in_a_russian_file(self):
        year = date.today().year
        tree = self.gedcom(
            f"0 @A@ INDI\n1 NAME Мира /Тумова/\n1 BIRT\n2 DATE {year - 40}\n1 DEAT жива\n1 FAMC @F@\n"
            f"0 @B@ INDI\n1 NAME Ада /Тумова/\n1 BIRT\n2 DATE {year - 89}\n1 DEAT\n2 DATE 1999\n2 PLAC у дочери Миры, Тверь\n"
            "1 NOTE Письмо от Миры Тумовой, 8 (495) 123-45-67\n1 NOTE Держала пчёл.\n1 SOUR Рассказ Миры Тумовой\n0 @F@ FAM\n1 WIFE @B@\n1 CHIL @A@\n")
        for details in (False, True):
            html = page.render(tree, details=details)
            for secret in ("Мир", "дочери", "123-45", str(year - 40)):
                self.assertNotIn(secret, html)
            self.assertIn("Ада Тумова", html)
            self.assertEqual("Держала пчёл." in html, details)

    def test_ordinary_places_stay_and_remarks_go(self):
        private = page.Living(self.two_dead("1 NAME Mary /King/\n", child="Zorali"))
        for place in ("St. Mary's Hospital, King County, Washington", "Assisted Living Center, Harbor Town",
                      "Sons of Jacob Cemetery, Chicago, Illinois", "Our Lady of Sorrows, Boston", "Home of Peace Cemetery, Colma",
                      "Children's Hospital, Denver", "Sister Bay, Wisconsin", "\u00c5lesund, M\u00f8re og Romsdal, Norge", "Rose Hill",
                      "King's Lynn, Norfolk", "Father Point, Quebec", "\u041a\u0438\u0435\u0432", "Somerset House, London"):
            self.assertEqual(private.place(place), place)
        for remark in ("At Zorali's home, Moonridge", "At the home of Kira Vane", "Home of Kira Vane, Reno", "her daughter Ivy, Reno",
                       "Daughter Ivy Vane, Reno", "c/o Ivy Vane, Reno", "with her niece, Reno", "Living in Reno", "Mary King, Reno",
                       "Ivy's apartment, Reno", "My house, Reno", "Plot paid for by Ivy"):
            self.assertEqual(private.place(remark), "", remark)

    def test_a_name_or_an_institution_with_a_family_word_in_it_stays(self):
        private = page.Living(self.gedcom("0 @A@ INDI\n1 NAME Robin /Example/\n1 BIRT\n2 DATE 1990\n"))
        for name, shown in (("Mi-son Park", "Mi-son Park"), ("Kay Example - mother", "Kay Example"), ("Kay Example- mother", "Kay Example"),
                            ("Kay Example-mother of Robin", "Kay Example")):
            self.assertEqual(private.name(model.Person("X", name, name.split()[1])), shown)
        for place in ("St. Joseph's Nursing Home, Dublin", "St Mary's Home, Leeds", "Soldiers' Home, Dayton, Ohio",
                      "Children's Home of Riga", "Masonic Home of Kentucky", "Smith's Funeral Home, Austin", "Robin's Ferry, Ohio"):
            self.assertEqual(private.place(place), place)
        for place in ("Robin's Nursing Home, Riga", "Mother's Care Home, Riga", "Kay's home, Riga", "Kay's Residence, Riga",
                      "home of Kay, Riga", "Home of Kay, Riga", "Nursing Home of Robin, Riga",
                      "Robin-Lee\u2019s Nursing Home, Riga", "Riga, at the Home of Kay", "nursing home of Kay, Riga"):
            self.assertEqual(private.place(place), "", place)
        private = page.Living(self.gedcom("0 @A@ INDI\n1 NAME Mary\n1 BIRT\n2 DATE 1990\n"))
        self.assertEqual(private.place("St. Mary's Church, Riga"), "St. Mary's Church, Riga")
        self.assertEqual(private.place("Mary's farm, Riga"), "")
        self.assertEqual(private.place("Nursing Home of Mary, Riga"), "")
        private = page.Living(self.gedcom("0 @A@ INDI\n1 NAME Li\n1 BIRT\n2 DATE 1990\n"))
        self.assertEqual(private.place("Li's Nursing Home, Riga"), "")

    def test_a_family_event_belongs_to_the_people_of_that_family(self):
        ged = ("0 @A@ INDI\n1 NAME Lee /Example/\n1 DEAT Y\n0 @M@ INDI\n1 NAME Kay /Example/\n1 DEAT Y\n"
               "0 @D@ INDI\n1 NAME Al /Example/\n1 DEAT Y\n0 @H@ INDI\n1 NAME Bo /Example/\n"
               "0 @C@ INDI\n1 NAME Robin /Example/\n1 BIRT\n2 DATE 1990\n"
               "0 @F@ FAM\n1 HUSB @D@\n1 WIFE @M@\n1 CHIL @A@\n1 MARR\n2 DATE 1938\n1 CENS\n2 DATE 1940\n2 SOUR Census\n"
               "0 @G@ FAM\n1 HUSB @H@\n1 WIFE @M@\n1 CHIL @C@\n1 MARR\n2 DATE 1989\n1 CENS\n2 DATE 1991\n")
        people = data_in(page.render(self.gedcom(ged)))["people"].values()
        for name in ("Al Example", "Kay Example"):
            card = next(card for card in people if card["name"] == name)
            self.assertEqual([event["when"] for event in card["events"]], ["1938", "1940"], name)
            self.assertEqual(card["cited"], 1)
        # Nobody knows whether a partner or a child who is not in the file has died, unless it was long ago.
        for year, relative, shown in ((1988, "", []), (1988, "1 HUSB @GONE@\n", []), (1888, "", ["1888"])):
            tree = self.gedcom("0 @M@ INDI\n1 NAME Kay /Example/\n1 DEAT Y\n0 @F@ FAM\n1 WIFE @M@\n"
                               f"{relative}1 MARR\n2 DATE {year}\n")
            self.assertEqual([event["when"] for event in data_in(page.render(tree))["people"]["p0"]["events"]], shown)
        year = str(date.today().year - 100)
        for child, shown in (("1 CHIL @GONE@\n1 HUSB @D@\n", []), ("1 CHIL @C@\n1 HUSB @D@\n", [year]), ("", [])):
            tree = self.gedcom("0 @M@ INDI\n1 NAME Kay /Example/\n1 DEAT Y\n0 @C@ INDI\n1 NAME Robin /Example/\n1 BIRT\n"
                               "2 DATE 1990\n1 FAMC @F@\n2 STAT disproven\n0 @D@ INDI\n1 NAME Al /Example/\n1 DEAT Y\n"
                               f"0 @F@ FAM\n1 WIFE @M@\n{child}1 CENS\n2 DATE {year}\n")
            self.assertEqual([event["when"] for event in data_in(page.render(tree, title="x"))["people"]["p0"]["events"]], shown)
        # Words that --details would not show either are not counted.
        both = self.gedcom("0 @C@ INDI\n1 NAME Robin /Example/\n0 @M@ INDI\n1 NAME Kay /Example/\n1 DEAT Y\n"
                           "0 @F@ FAM\n1 WIFE @M@\n1 CHIL @C@\n1 CENS\n2 DATE 1991\n2 SOUR Census\n")
        self.assertEqual(page.details_left_out(both), 0)

    def test_a_family_census_belongs_to_the_living_children_too(self):
        census = "1 CENS\n2 DATE 1 APR 2020\n2 PLAC Blueglen\n2 SOUR Census\n1 HUSB @H@\n1 MARR\n2 DATE 1990\n"
        tree = self.two_dead("1 NAME Sona /Rain/\n1 DEAT Y\n0 @H@ INDI\n1 NAME Jan /Lune/\n1 DEAT Y\n", family=census)
        for details in (False, True):
            html = page.render(tree, details=details)
            for secret in ("2020", "Blueglen", "Census"):
                self.assertNotIn(secret, html)
            self.assertIn("1990", html)

    def test_short_foreign_and_single_names_of_living_people(self):
        people = "".join(f"0 @L{n}@ INDI\n1 NAME {name}\n" for n, name in enumerate(
            ("Zorali", "T /Quill/", "Li /Li/", "\u0417\u043b\u0430\u0442\u0430 /\u0412\u0435\u0440\u0435\u0441\u043a/")))
        sources = ("Letter from Zorali, 9 Elm", "Visit with T. Quill, 9 Elm", "Call of Li Li, 9 Elm", "My living son, 9 Elm",
                   "Interview with \u0417\u043b\u0430\u0442\u0430\n2 CONT \u0412\u0435\u0440\u0435\u0441\u043a, 9 Elm")
        tree = self.gedcom("0 @A@ INDI\n1 NAME Jo /Example/\n1 DEAT Y\n"
                           + "".join(f"1 SOUR {source}\n" for source in sources) + people)
        self.assertEqual(data_in(page.render(tree, details=True))["people"]["p0"]["sources"], [page.HIDDEN_SOURCE])

    def test_nothing_shared_with_a_living_person_shows(self):
        family = ("0 @F@ FAM\n1 HUSB @B@\n1 WIFE @C@\n1 CHIL @A@\n1 RESI\n2 DATE 10 MAY 2019\n2 PLAC Secretville\n"
                  "2 NOTE Secret note\n2 SOUR Secret record\n1 EVEN\n2 TYPE Anniversary\n2 PLAC Secret hall\n"
                  "1 SOUR Secret file\n1 MARR\n2 DATE 1992\n2 PLAC Secret chapel\n2 SOUR Secret certificate\n")
        child = ("0 @A@ INDI\n1 NAME Jo /Example/\n{}1 FAMC @F@\n2 PEDI adopted\n2 SOUR Secret paper\n"
                 "1 ADOP\n2 DATE 3 MAY 1999\n2 PLAC Secret court\n2 SOUR Secret order\n2 FAMC @F@\n3 ADOP BOTH\n")
        dead, living = "1 DEAT Y\n", f"1 BIRT\n2 DATE {RECENT}\n"
        partner = "0 @C@ INDI\n1 NAME Lee /Example/\n" + living
        # With a dead child and a dead father, the living mother still shares the adoption.
        for first, second in ((dead, living), (living, dead), (dead, dead)):
            tree = self.gedcom(child.format(first) + "0 @B@ INDI\n1 NAME Dee /Example/\n" + second + partner + family)
            for mode in ("hide", "names"):
                html = page.render(tree, living=mode, details=True)
                self.assertNotIn("Secret", html)
                self.assertNotIn("1999", html)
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

    def test_living_names_formats_maiden_parentheticals_consistently(self):
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "v"
            vault.mkdir()
            (vault / "Root_Sample.md").write_text(
                "---\ntype: person\nname: Анна Петровна Иванова (урожд. Сидорова)\n"
                "family: Сидоров\nlife_status: living\nborn: 1960\n---\n"
                "## Parent Links\n"
                "| Parent | Role | Tier | Record that names the parent | What would settle it |\n"
                "|---|---|---|---|---|\n"
                "| [[Sister_Sample]] | mother | strong_signal | Birth cert | |\n"
                "| [[Collision_Sample]] | father | strong_signal | Birth cert | |\n",
                encoding="utf-8",
            )
            (vault / "Sister_Sample.md").write_text(
                "---\ntype: person\nname: Мария Петровна Петрова (урожд. Сидорова)\n"
                "family: Сидоров\nlife_status: deceased\nborn: 1958\ndied: 2020\n---\n"
                "## Parent Links\n"
                "| Parent | Role | Tier | Record that names the parent | What would settle it |\n"
                "|---|---|---|---|---|\n"
                "| [[Phone_Sample]] | mother | strong_signal | Birth cert | |\n",
                encoding="utf-8",
            )
            (vault / "Collision_Sample.md").write_text(
                "---\ntype: person\nname: Татьяна Петровна Смирнова (урожд. Сидорова)\n"
                "family: Сидоров\nlife_status: living\nborn: 1962\n---\n",
                encoding="utf-8",
            )
            (vault / "Phone_Sample.md").write_text(
                "---\ntype: person\nname: Ольга Иванова (cell 202-555-0143)\n"
                "family: Иванов\nlife_status: living\nborn: 1970\n---\n",
                encoding="utf-8",
            )
            tree = model.load(vault, "Root_Sample")
            html = page.render(tree, living="names", lang="ru")
            names = {p["name"] for p in data_in(html)["people"].values()}
            self.assertIn("Анна Петровна Иванова (урожд. Сидорова)", names)
            self.assertIn("Мария Петровна Петрова (урожд. Сидорова)", names)
            self.assertIn("Татьяна Петровна Смирнова (урожд. Сидорова)", names)
            # Phone remarks are still stripped even in living="names".
            self.assertIn("Ольга Иванова", names)
            self.assertNotIn("202-555-0143", html)

    def test_living_names_still_drops_remarks_about_somebody_else(self):
        for name in ("Ann Example (see Fay Sample)", "Ann Example (Fay Sample keeps the file)",
                     "Ann Example [adoption file, Fay Sample]", "Mother of Fay Sample"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                vault = Path(tmp) / "v"
                vault.mkdir()
                (vault / "Ann.md").write_text(
                    f'---\ntype: person\nname: "{name}"\nfamily: Example\nlife_status: deceased\n'
                    "born: 1900\ndied: 1970\n---\n", encoding="utf-8")
                (vault / "Fay.md").write_text(
                    "---\ntype: person\nname: Fay Sample\nfamily: Sample\nlife_status: living\n"
                    "born: 1980\n---\n", encoding="utf-8")
                self.assertNotIn("Fay", page.render(model.load(vault, "Ann"), living="names"))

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
        html = page.render(tree, title="<img src=x onerror=alert(1)>", details=True)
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
        tree = model.Tree({"X": person}, root="X")
        rows = page._events(tree, person, page.Living(tree), True)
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

    def test_russian_language_page(self):
        tree = model.load(GED)
        html = page.render(tree, lang="ru")
        self.assertIn('<html lang="ru">', html)
        self.assertIn("<noscript><p style=\"padding:24px\">Для отображения дерева требуется JavaScript.</p></noscript>", html)
        self.assertNotIn("{{NOSCRIPT}}", html)
        data = data_in(html)
        self.assertEqual(data["lang"], "ru")
        self.assertEqual(data["title"], "Наше семейное дерево")
        self.assertEqual(data["ui"]["find_placeholder"], "Найти человека")
        self.assertEqual(data["ui"]["sum_more"], "Ещё ")
        self.assertIn("sum_known_tail_one", data["ui"])
        self.assertIn("sum_generations_few", data["ui"])
        self.assertEqual(data["people"]["p0"]["relationship"], "Начало дерева")
        self.assertIn("Дедушка", {p["relationship"] for p in data["people"].values()})
        self.assertIn("Бабушка", {p["relationship"] for p in data["people"].values()})
        self.assertIn("Какую семейную историю", data["questions"][-3])
        self.assertEqual(i18n.translate_reason("The Parent Links table grades this step as speculative.", "ru"),
                         "В таблице Parent Links этот шаг оценён как предположение.")
        gedcom_reasons = (
            "A source is attached, and this file gives it the top rating (3 of 3).",
            "A source is attached, but this file rates it 2 of 3. Check that it names the parent.",
            "The best source is rated weak in this file (1 of 3).",
            "The best source is rated unreliable in this file (0 of 3).",
            "The source is another family tree, which may repeat a mistake.",
            "This file marks the link to this family as proven.",
            "Someone marked this link to the family as challenged.",
            "Taken as known, because this person may be living. A birth certificate settles it.",
        )
        for reason in gedcom_reasons:
            with self.subTest(reason=reason):
                self.assertEqual(i18n.translate_reason(reason, "ru"), i18n.REASONS_RU[reason])
        en_html = page.render(tree)
        self.assertIn('<html lang="en">', en_html)
        self.assertIn("This page needs JavaScript to draw the tree.", en_html)
        with self.assertRaises(ValueError):
            page.render(tree, lang="xx")

    def test_russian_i18n_helpers_and_questions(self):
        self.assertEqual([i18n.relationship(n, "F", "ru") for n in range(1, 7)],
                         ["Начало дерева", "Мать", "Бабушка", "Прабабушка",
                          "Прапрабабушка", "3-прабабушка"])
        self.assertEqual(i18n.relationship(3, None, "ru"), "Прародитель")
        self.assertEqual(i18n.event_word("birth", "ru"), "Рождение")
        self.assertEqual(i18n.event_word("unknown_event", "ru"), "Unknown event")
        person = model.Person(id="t1", name="Test", sex="M", events=[
            model.Event(kind="birth", date=dates.parse_date("ABT 1850")),
            model.Event(kind="death", date=dates.parse_date("BEF 1920")),
        ])
        self.assertEqual(i18n.format_years(person, "ru"), "ок. 1850 — до 1920")
        self.assertEqual(page.HIDDEN_SOURCE, i18n.UI["en"]["hidden_source"])

        tree = model.load(GED)
        items = questions.questions(tree, maximum=5, lang="ru")
        self.assertEqual(len(items), 5)
        self.assertIn("Какую семейную историю", items[-3])
        rendered = questions.render(items, lang="ru")
        self.assertTrue(rendered.startswith("Перед записью спросите разрешения."))
        with self.assertRaises(ValueError):
            questions.questions(tree, lang="xx")


if __name__ == "__main__":
    unittest.main()
