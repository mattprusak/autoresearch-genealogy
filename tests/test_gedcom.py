"""Tests for GEDCOM 5.5.1 (UTF-8) export and CLI integration."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "family_tree.py"
GED = ROOT / "fixtures" / "example-family.ged"
VAULT = ROOT / "fixtures" / "example-vault"
sys.path.insert(0, str(ROOT / "scripts"))

from treekit import gedcom, model
from treekit.dates import parse_date
from treekit.gedcom import (
    GedcomExporter,
    GedcomOptions,
    GedcomWriter,
    ParsedName,
    export_gedcom,
    format_gedcom_date,
    format_gedcom_name,
    parse_gedcom_name,
    transliterate_cyrillic,
)


class HelperTests(unittest.TestCase):
    def test_format_gedcom_name(self):
        self.assertEqual(format_gedcom_name("Jordan Example", "Example"), "Jordan /Example/")
        self.assertEqual(format_gedcom_name("Noélia Serra", "Serra"), "Noélia /Serra/")
        self.assertEqual(format_gedcom_name("Иван Петрович Иванов", "Иванов"), "Иван Петрович /Иванов/")
        self.assertEqual(format_gedcom_name("Jordan /Example/", "Example"), "Jordan /Example/")
        self.assertEqual(format_gedcom_name("Cher", None), "Cher")
        self.assertEqual(format_gedcom_name("", "Reed"), "/Reed/")
        self.assertEqual(format_gedcom_name("", None), "/Unknown/")

    def test_parse_gedcom_name_russian_maiden_and_married(self):
        parsed = parse_gedcom_name("Анна Петровна Иванова (урожд. Сидорова)", "Иванов")
        self.assertEqual(
            parsed,
            ParsedName(
                gedcom="Анна Петровна /Сидорова/",
                givn="Анна Петровна",
                surn="Сидорова",
                marnm="Иванова",
            ),
        )
        # Multi-variant family surname should never inject literal slashes into /SURN/.
        multi = parse_gedcom_name("Мария Ивановна Соколова (урожд. Ковалёва)", "Соколов / Ковалёв")
        self.assertEqual(multi.gedcom, "Мария Ивановна /Ковалёва/")
        self.assertEqual(multi.surn, "Ковалёва")
        self.assertEqual(multi.marnm, "Соколова")

        # Unknown maiden name keeps husband/family surname out of SURN and inside _MARNM.
        unknown = parse_gedcom_name("Елена Семёновна Петрова (девичья фамилия неизвестна)", "Петров")
        self.assertEqual(unknown.gedcom, "Елена Семёновна")
        self.assertEqual(unknown.surn, "")
        self.assertEqual(unknown.marnm, "Петрова")

        # Birth surname qualifier with masculine family field matches feminine ending.
        birth = parse_gedcom_name("Ольга Васильевна Иванова (по рождению)", "Иванов")
        self.assertEqual(birth.gedcom, "Ольга Васильевна /Иванова/")
        self.assertEqual(birth.surn, "Иванова")
        self.assertEqual(birth.marnm, "")

        # Editorial parenthetical in surname field is ignored rather than wrapped in slashes.
        editorial = parse_gedcom_name("Авдотья Фёдоровна (ошибочно Петрова)", "Не Петрова (описка 1840 г.)")
        self.assertNotIn("/", editorial.gedcom)

    def test_export_emits_marnm_and_strips_markdown_from_place(self):
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "v"
            vault.mkdir()
            (vault / "Anna_Sample.md").write_text(
                "---\ntype: person\nname: Анна Петровна Иванова (урожд. Сидорова)\n"
                "family: Иванов\nsex: F\nborn: 1900\ndied: 1980\nlife_status: deceased\n---\n"
                "## Vital Information\n"
                "| Burial | Город (**Новое кладбище**, `участок 1`) | |\n",
                encoding="utf-8",
            )
            tree = model.load(vault)
            text, _ = export_gedcom(tree, GedcomOptions(living="include"))
            self.assertIn("1 NAME Анна Петровна /Сидорова/", text)
            self.assertIn("2 GIVN Анна Петровна", text)
            self.assertIn("2 SURN Сидорова", text)
            self.assertIn("2 _MARNM Иванова", text)
            self.assertIn("2 PLAC Город (Новое кладбище, участок 1)", text)
            self.assertNotIn("**", text)
            self.assertNotIn("`", text)

    def test_transliterate_cyrillic_and_export_aka(self):
        self.assertEqual(transliterate_cyrillic("Анна Петровна /Сидорова/"), "Anna Petrovna /Sidorova/")
        self.assertEqual(transliterate_cyrillic("Юрий Щербаков"), "Yuriy Shcherbakov")
        self.assertEqual(transliterate_cyrillic("Jordan Example"), "Jordan Example")

        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "v"
            vault.mkdir()
            (vault / "Anna_Sample.md").write_text(
                "---\ntype: person\nname: Анна Петровна Иванова (урожд. Сидорова)\n"
                "family: Иванов\nsex: F\nborn: 1900\ndied: 1980\nlife_status: deceased\n---\n",
                encoding="utf-8",
            )
            (vault / "Latin_Sample.md").write_text(
                "---\ntype: person\nname: Jordan Example\nfamily: Example\n"
                "sex: M\nborn: 1890\ndied: 1960\nlife_status: deceased\n---\n",
                encoding="utf-8",
            )
            tree = model.load(vault)
            text, _ = export_gedcom(tree, GedcomOptions(living="include", transliterate=True))
            self.assertIn("1 NAME Анна Петровна /Сидорова/", text)
            self.assertIn("1 NAME Anna Petrovna /Sidorova/", text)
            self.assertIn("2 TYPE aka", text)
            self.assertIn("2 GIVN Anna Petrovna", text)
            self.assertIn("2 SURN Sidorova", text)
            self.assertIn("2 _MARNM Ivanova", text)
            # Latin-only names must not receive a duplicate alternate name.
            self.assertEqual(text.count("1 NAME Jordan /Example/"), 1)

    def test_living_names_fallback_does_not_leak_surname(self):
        with tempfile.TemporaryDirectory() as tmp:
            note_vault = Path(tmp) / "living_fallback_vault"
            note_vault.mkdir()
            (note_vault / "Unknown_Living.md").write_text(
                "---\ntype: person\nname: Placeholder\nfamily: SecretSurname\nlife_status: living\n---\n",
                encoding="utf-8",
            )
            tree = model.load(note_vault)
            tree.people["Unknown_Living"].name = ""
            text, _ = export_gedcom(tree, GedcomOptions(living="names"))
            self.assertIn("1 NAME Living", text)
            self.assertNotIn("SecretSurname", text)

    def test_alias_uses_person_surname(self):
        with tempfile.TemporaryDirectory() as tmp:
            note_vault = Path(tmp) / "alias_vault"
            note_vault.mkdir()
            (note_vault / "Alias_Sample.md").write_text(
                "---\ntype: person\nname: Анна Петровна Иванова\nfamily: Иванов\n"
                "sex: F\nborn: 1900\ndied: 1980\nlife_status: deceased\n"
                "aliases:\n  - Анна Иванова (урожд. Сидорова)\n---\n",
                encoding="utf-8",
            )
            tree = model.load(note_vault)
            text, _ = export_gedcom(tree, GedcomOptions(living="include"))
            self.assertIn("1 NAME Анна /Сидорова/", text)
            self.assertIn("2 TYPE aka", text)
            self.assertIn("2 _MARNM Иванова", text)

    def test_latin_alias_does_not_append_cyrillic_surname(self):
        with tempfile.TemporaryDirectory() as tmp:
            note_vault = Path(tmp) / "mixed_alias_vault"
            note_vault.mkdir()
            (note_vault / "Anna_Sample.md").write_text(
                "---\ntype: person\nname: Анна Петровна Иванова\nfamily: Иванов\n"
                "sex: F\nborn: 1900\ndied: 1980\nlife_status: deceased\n"
                "aliases:\n  - Anna Ivanova\n---\n",
                encoding="utf-8",
            )
            tree = model.load(note_vault)
            text, _ = export_gedcom(tree, GedcomOptions(living="include"))
            self.assertIn("1 NAME Anna Ivanova", text)
            self.assertNotIn("Anna Ivanova /Иванов/", text)

    def test_format_gedcom_date(self):
        self.assertEqual(format_gedcom_date(None), "")
        self.assertEqual(format_gedcom_date(parse_date("1892")), "1892")
        self.assertEqual(format_gedcom_date(parse_date("1904-05-12")), "12 MAY 1904")
        self.assertEqual(format_gedcom_date(parse_date("ABT 1850")), "ABT 1850")
        self.assertEqual(format_gedcom_date(parse_date("BEF 1920")), "BEF 1920")
        self.assertEqual(format_gedcom_date(parse_date("AFT 1880")), "AFT 1880")
        self.assertEqual(format_gedcom_date(parse_date("1910-03")), "MAR 1910")

    def test_writer_folds_long_utf8_and_multiline_text(self):
        writer = GedcomWriter(max_line_bytes=48)
        long_text = "Кириллица " * 12 + "\nВторая строка"
        writer.text(1, "NOTE", long_text)
        lines = writer.render().splitlines()
        self.assertTrue(lines[0].startswith("1 NOTE "))
        self.assertTrue(any(line.startswith("2 CONC ") for line in lines))
        self.assertTrue(any(line.startswith("2 CONT Вторая строка") for line in lines))
        for line in lines:
            self.assertLessEqual(len(line.encode("utf-8")), 48)

    def test_writer_escapes_leading_at_sign(self):
        writer = GedcomWriter()
        writer.text(1, "NOTE", "@handle example\n@second line")
        self.assertEqual(
            writer.render().splitlines(),
            ["1 NOTE @@handle example", "2 CONT @@second line"],
        )

    def test_options_validation(self):
        with self.assertRaises(ValueError):
            GedcomOptions(living="invalid")
        with self.assertRaises(ValueError):
            GedcomOptions(min_tier="bogus")


class ExporterTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def _roundtrip(self, text: str) -> model.Tree:
        out = self.folder / "exported.ged"
        out.write_text(text, encoding="utf-8")
        return model.load(out)

    def test_export_vault_and_roundtrip_load(self):
        tree = model.load(VAULT)
        text, stats = export_gedcom(tree, GedcomOptions(living="include"))
        self.assertIn("2 VERS 5.5.1", text)
        self.assertIn("1 CHAR UTF-8", text)
        self.assertTrue(text.strip().endswith("0 TRLR"))
        self.assertEqual(stats.people_exported, len(tree.people))
        self.assertEqual(stats.people_excluded, 0)
        self.assertGreater(stats.families_exported, 0)

        reloaded = self._roundtrip(text)
        self.assertEqual(len(reloaded.people), len(tree.people))
        self.assertFalse(reloaded.warnings)
        original_names = {p.name for p in tree.people.values()}
        reloaded_names = {p.name for p in reloaded.people.values()}
        self.assertEqual(original_names, reloaded_names)

    def test_living_hide_masks_names_dates_and_notes(self):
        tree = model.load(GED)
        text, stats = export_gedcom(tree, GedcomOptions(living="hide", include_notes=True))
        self.assertGreater(stats.living_masked, 0)
        for person in tree.people.values():
            if person.living:
                self.assertNotIn(person.name, text)
        self.assertIn("1 NAME Living", text)
        reloaded = self._roundtrip(text)
        self.assertEqual(len(reloaded.people), len(tree.people))

    def test_living_names_keeps_name_without_dates(self):
        note_vault = self.folder / "living_vault"
        note_vault.mkdir()
        (note_vault / "Robin_Example.md").write_text(
            "---\ntype: person\nname: Robin Example\nborn: 1990-04-12\nlife_status: living\n---\n",
            encoding="utf-8",
        )
        tree = model.load(note_vault)
        tree.people["Robin_Example"].notes.append("Private note about Robin")
        target = tree.people["Robin_Example"]
        text, stats = export_gedcom(tree, GedcomOptions(living="names", include_notes=True))
        self.assertEqual(stats.living_masked, 1)
        self.assertIn(format_gedcom_name(target.name, target.surname), text)
        # Birth date and notes of the masked living person must not appear in its INDI block.
        blocks = text.split("\n0 @")
        target_block = next(b for b in blocks if format_gedcom_name(target.name, target.surname) in b)
        self.assertNotIn("1 BIRT", target_block)
        self.assertNotIn("1990", target_block)
        self.assertNotIn("1 NOTE", target_block)
        self.assertNotIn("Private note", target_block)

    def test_living_include_keeps_birth_and_other_events(self):
        note_vault = self.folder / "living_include_vault"
        note_vault.mkdir()
        (note_vault / "Robin_Example.md").write_text(
            "---\ntype: person\nname: Robin Example\nborn: 1990-04-12\n"
            "life_status: living\n---\n",
            encoding="utf-8",
        )
        tree = model.load(note_vault)
        person = tree.people["Robin_Example"]
        person.events.append(model.Event("occupation", detail="Engineer"))
        person.notes.append("Private family note")

        exporter = GedcomExporter(tree, GedcomOptions(living="include", include_notes=True))
        text, stats = exporter.export()
        xref = exporter._person_xref["Robin_Example"]
        block = text.split(f"0 @{xref}@ INDI", 1)[1].split("\n0 ", 1)[0]
        self.assertIn("1 BIRT", block)
        self.assertIn("2 DATE 12 APR 1990", block)
        self.assertIn("1 OCCU Engineer", block)
        self.assertIn("1 NOTE Private family note", block)
        self.assertEqual(stats.living_masked, 0)

        private_text, _ = export_gedcom(tree, GedcomOptions(living="hide", include_notes=True))
        self.assertNotIn("12 APR 1990", private_text)
        self.assertNotIn("1 OCCU Engineer", private_text)

    def test_shared_family_data_is_hidden_from_private_exports(self):
        living = model.Person("L", "Robin Example", living=True)
        dead = model.Person("D", "Pat Example", living=False)
        living.spouses = ["D"]
        dead.spouses = ["L"]
        dead.events = [
            model.Event(
                "marriage",
                place="Robin's home, 1 Elm Street",
                sources=["Letter from Robin Example"],
                note="Private call for Robin Example",
                people=["D", "L"],
            )
        ]
        dead.parents = [
            model.ParentLink("D", "L", sources=["Birth record naming Robin Example"])
        ]
        tree = model.Tree({"L": living, "D": dead}, root="D")

        for mode in ("hide", "names"):
            text, _ = export_gedcom(tree, GedcomOptions(
                living=mode,
                include_notes=True,
                include_details=True,
            ))
            self.assertNotIn("Robin's home", text)
            self.assertNotIn("1 Elm Street", text)
            self.assertNotIn("Letter from Robin Example", text)
            self.assertNotIn("Birth record naming Robin Example", text)
            self.assertNotIn("Private call for Robin Example", text)
            self.assertNotIn("1 MARR", text)

    def test_living_exclude_omits_living_people(self):
        tree = model.load(VAULT)
        living_count = sum(1 for p in tree.people.values() if p.living)
        text, stats = export_gedcom(tree, GedcomOptions(living="exclude"))
        self.assertEqual(stats.people_excluded, living_count)
        self.assertEqual(stats.people_exported, len(tree.people) - living_count)
        reloaded = self._roundtrip(text)
        self.assertEqual(len(reloaded.people), len(tree.people) - living_count)

    def _family(self, ann: str, more: str = "", body: str = "") -> model.Tree:
        """Ann has died. Fay Sample is alive."""
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "Ann.md").write_text(
                f'---\ntype: person\nname: "{ann}"\nfamily: Example\n{more}'
                f"life_status: deceased\nborn: 1900\ndied: 1970\n---\n{body}", encoding="utf-8")
            (Path(tmp) / "Fay.md").write_text(
                "---\ntype: person\nname: Fay Sample\nfamily: Sample\nborn: 1980\nlife_status: living\n---\n",
                encoding="utf-8")
            return model.load(tmp, "Ann")

    def test_names_of_the_dead_do_not_tell_about_the_living(self):
        cases = (
            ("Ann Example (see Fay Sample)", "Ann /Example/"),
            ("Ann Example, mother of Fay Sample", "Ann /Example/"),
            ("Ann Example (Fay cell 202-555-0143)", "Ann /Example/"),
            ("Mother of Fay Sample", "/Example/"),
        )
        for mode in ("hide", "names", "exclude"):
            for name, shown in cases:
                with self.subTest(mode=mode, name=name):
                    text, _ = export_gedcom(self._family(name), GedcomOptions(living=mode))
                    self.assertIn(f"1 NAME {shown}\n", text.replace("\r\n", "\n"))
                    self.assertEqual("Fay" in text, mode == "names")
                    self.assertNotIn("Fay Sample", text)
                    self.assertNotIn("0143", text)
            tree = self._family("Ann Example", 'aliases: ["Annie Example (aunt of Fay Sample)", "Granny of Fay Sample"]\n')
            text, _ = export_gedcom(tree, GedcomOptions(living=mode))
            self.assertIn("1 NAME Annie /Example/", text)
            self.assertNotIn("Fay Sample", text)
            self.assertNotIn("Granny", text)
        text, _ = export_gedcom(self._family(cases[0][0]), GedcomOptions(living="include"))
        self.assertIn("see Fay Sample", text)

    def test_exclude_checks_the_words_about_other_people_too(self):
        tree = self._family("Ann Example", body=(
            "## Vital Information\n| Field | Value | Source |\n|---|---|---|\n"
            "| Born | 1900 in Town | Letter from Fay Sample |\n| Occupation | Nurse to Fay Sample | Register |\n"
            "\n## Biography\nFay Sample remembers her.\n"))
        text, _ = export_gedcom(tree, GedcomOptions(living="exclude", include_notes=True, include_details=True))
        self.assertIn("2 DATE 1900", text)
        self.assertNotIn("Fay", text)
        self.assertNotIn("1 OCCU", text)

    def _ged(self, *lines: str) -> model.Tree:
        """D has died. L is alive."""
        return self._roundtrip("\n".join(["0 HEAD", *lines, "0 TRLR", ""]))

    def test_free_text_and_shared_facts_stay_out_of_private_exports(self):
        tree = self._ged(
            "0 @D@ INDI", "1 NAME Ada /Vale/ (mother of Mira Quill)", "1 NAME Contact mira@@example.invalid 212-555-0119",
            "1 NAME Granny /Vale/", "1 DEAT Y", "2 PLAC Quill, Mira", "1 OCCU Daughter at 42 Fable St", "1 SOUR M. Quill",
            "1 FAMC @F@", "2 PEDI adopted", "2 STAT challenged", "2 SOUR Address 42 Fable St",
            "0 @L@ INDI", "1 NAME Mira /Quill/", "1 FAMS @F@", "0 @F@ FAM", "1 WIFE @L@", "1 CHIL @D@")
        for mode in ("hide", "names", "exclude"):
            with self.subTest(mode=mode):
                text, _ = export_gedcom(tree, GedcomOptions(living=mode))
                self.assertIn("1 NAME Ada /Vale/\n", text)
                self.assertIn("1 DEAT Y\n", text)
                for secret in ("mother", "Granny", "example.invalid", "0119", "Quill, Mira", "Fable", "M. Quill", "adopted", "SOUR @"):
                    self.assertNotIn(secret, text)
                # The grade says how sure the step is, not why.
                self.assertEqual("2 STAT challenged" in text, mode != "exclude")

    def test_names_are_checked_in_both_alphabets(self):
        for alive, name, plain in (("Мира /Тумова/", "Ада /Валь/ [Мира Тумова]", "Ада /Валь/"),
                                   ("Мира /Тумова/", "Ада /Валь/ [Mira Tumova]", "Ада /Валь/"),
                                   ("Mira /Tumova/", "Ада /Валь/ [Мира Тумова]", "Ада /Валь/"),
                                   ("Мира /Тумова/", "Ада /Валь/ (мать Миры Тумовой)", "Ада /Валь/"),
                                   ("Мира /Тумова/", "Ада /Валь/, мать Миры", "Ада /Валь/")):
            tree = self._ged("0 @D@ INDI", f"1 NAME {name}", "1 DEAT Y", "0 @L@ INDI", f"1 NAME {alive}")
            for mode in ("hide", "names", "exclude"):
                with self.subTest(mode=mode, name=name, alive=alive):
                    text, _ = export_gedcom(tree, GedcomOptions(living=mode, transliterate=True))
                    self.assertIn(f"1 NAME {plain}\n", text)
                    block = text.split("0 @I1@ INDI", 1)[1].split("\n0 ", 1)[0]
                    self.assertNotRegex(block, "Мир|Mir|Тум|Tum|мать|mat")

    def test_relatives_who_share_a_name_keep_theirs(self):
        for alive, name, line in (("Анна /Иванова/", "Анна Петровна /Иванова/", "1 NAME Анна Петровна /Иванова/"),
                                  ("John /Example/", "John /Example/ Jr.", "1 NAME John /Example/ Jr.")):
            tree = self._ged("0 @D@ INDI", f"1 NAME {name}", "1 DEAT Y", "0 @L@ INDI", f"1 NAME {alive}")
            self.assertIn(line, export_gedcom(tree)[0])
        tree = self._ged("0 @D@ INDI", "1 NAME Ольга Ивановна Соколова (урожд. Иванова)", "1 DEAT Y",
                         "0 @L@ INDI", "1 NAME Вера Ивановна /Иванова/")
        self.assertIn("1 NAME Ольга Ивановна /Иванова/", export_gedcom(tree, GedcomOptions(transliterate=True))[0])
        tree = self._family("Иван Соколов")
        tree.people["Ann"].surname = "Соколов / Ковалёв"
        tree.people["Fay"].name, tree.people["Fay"].surname = "Иван Соколов", "Соколов"
        self.assertIn("1 NAME Иван /Соколов/", export_gedcom(tree)[0])

    def test_phone_number_does_not_come_back_as_a_surname(self):
        tree = self._ged("0 @L@ INDI", "1 NAME Bea Lore 212-555-0101")
        text, _ = export_gedcom(tree, GedcomOptions(living="names"))
        self.assertIn("1 NAME Bea Lore\n", text)
        self.assertNotIn("0101", text)

    def test_marriage_to_somebody_missing_is_not_given_to_another_couple(self):
        tree = self._ged(
            "0 @A@ INDI", "1 NAME Al /Example/", "1 DEAT Y", "1 FAMS @F@", "1 FAMS @G@", "0 @B@ INDI", "1 NAME Bo /Example/",
            "1 DEAT Y", "1 FAMS @F@", "0 @F@ FAM", "1 HUSB @A@", "1 WIFE @B@", "0 @G@ FAM", "1 HUSB @A@",
            "1 MARR", "2 DATE 1923", "2 PLAC Hiddentown")
        # The full export keeps it with the one person it names. Nobody knows whether the other one lives.
        text = export_gedcom(tree, GedcomOptions(living="include"))[0]
        self.assertIn("1 EVEN\n2 TYPE marriage\n2 DATE 1923\n2 PLAC Hiddentown\n", text.split("0 @I2@")[0])
        self.assertEqual(text.count("Hiddentown"), 1)
        for mode in ("hide", "names", "exclude"):
            self.assertNotIn("Hiddentown", export_gedcom(tree, GedcomOptions(living=mode))[0])

    def test_wedding_in_a_note_belongs_to_the_partner_in_that_note(self):
        for spouse, married in (("[[Cat]]", False), ("[[Bob]]", True)):
            with self.subTest(spouse=spouse), tempfile.TemporaryDirectory() as tmp:
                for name, more in (("Ada", f'died: 2021\nspouse: "{spouse}"\nmarried: 2009\n'),
                                   ("Bob", 'died: 2020\nspouse: "[[Ada]]"\n')):
                    (Path(tmp) / f"{name}.md").write_text(f"---\ntype: person\nname: {name} Vale\n{more}---\n", encoding="utf-8")
                text = export_gedcom(model.load(tmp, "Ada"), GedcomOptions(living="include"))[0]
                self.assertEqual("1 MARR\n2 DATE 2009" in text, married)
                self.assertEqual("1 EVEN\n2 TYPE marriage\n2 DATE 2009" in text, not married)

    def test_a_guess_never_comes_back_as_proven(self):
        tree = self._ged(
            "0 @C@ INDI", "1 NAME Cy /Example/", "1 FAMC @P@", "2 STAT proven", "1 FAMC @Q@", "2 STAT challenged",
            "0 @A@ INDI", "1 NAME Al /Example/", "1 DEAT Y", "0 @B@ INDI", "1 NAME Bo /Example/", "1 DEAT Y",
            "0 @P@ FAM", "1 WIFE @A@", "1 CHIL @C@", "0 @Q@ FAM", "1 HUSB @B@", "1 CHIL @C@")
        for mode in ("hide", "names", "include"):
            with self.subTest(mode=mode):
                again = self._roundtrip(export_gedcom(tree, GedcomOptions(living=mode))[0])
                text, _ = export_gedcom(again, GedcomOptions(living="include"))
                self.assertEqual((text.count("2 STAT proven"), text.count("2 STAT challenged")), (1, 1))
        # A step that is only taken as known has no proof either.
        tree = self._ged("0 @C@ INDI", "1 NAME Cy /Example/", "1 FAMC @P@", "0 @A@ INDI", "1 NAME Al /Example/", "1 DEAT Y",
                         "0 @P@ FAM", "1 HUSB @A@", "1 CHIL @C@")
        self.assertTrue(tree.people["C"].parents[0].known)
        self.assertNotIn("STAT", export_gedcom(tree, GedcomOptions(living="include"))[0])

    def test_another_name_cannot_carry_a_living_person_or_an_address(self):
        for alias in ("Contact Mira Vale at 42 Fable Lane", "Mira Vale", "Мира Вале", "Ada Vale 212-555-0119"):
            tree = self._ged("0 @D@ INDI", "1 NAME Ada /Vale/", f"1 NAME {alias}", "1 DEAT Y",
                             "0 @L@ INDI", "1 NAME Mira /Vale/")
            for mode in ("hide", "exclude"):
                with self.subTest(alias=alias, mode=mode):
                    text = export_gedcom(tree, GedcomOptions(living=mode, transliterate=True))[0]
                    self.assertNotRegex(text, "Mira|Мира|Fable|0119|aka")
        tree = self._ged("0 @D@ INDI", "1 NAME Ada /Vale/", "1 NAME Adele /Vale/", "1 DEAT Y", "0 @L@ INDI", "1 NAME Mira /Vale/")
        self.assertIn("1 NAME Adele /Vale/", export_gedcom(tree)[0])

    def test_surname_from_a_remark_goes_with_the_remark(self):
        tree = self._ged("0 @D@ INDI", "1 NAME Ada Vale, mother of Mira Quill", "1 DEAT Y", "0 @L@ INDI", "1 NAME Mira /Quill/")
        text = export_gedcom(tree)[0]
        self.assertIn("1 NAME Ada Vale\n", text)
        self.assertNotIn("Quill", text)

    def test_places_that_are_names_are_checked_in_both_alphabets(self):
        for alive, place, shown in (("Mira /Tumova/", "Мира Тумова", False), ("Мира /Тумова/", "Mira Tumova", False),
                                    ("Mira Lynn /Quill/", "Quill, Mira Lynn", False), ("Georgia /Macon/", "Macon, Georgia", True)):
            with self.subTest(place=place):
                tree = self._ged("0 @D@ INDI", "1 NAME Ada /Vale/", "1 DEAT Y", f"2 PLAC {place}", "0 @L@ INDI", f"1 NAME {alive}")
                self.assertEqual(f"2 PLAC {place}" in export_gedcom(tree)[0], shown)

    def test_dates_say_exactly_as_much_as_the_original(self):
        for text, shown in (
                ("about 1850", "ABT 1850"), ("c. 1850", "ABT 1850"), ("1850?", "ABT 1850"), ("estimated 1850", "EST 1850"),
                ("before 12 March 1900", "BEF 12 MAR 1900"), ("before March 1850", "BEF MAR 1850"), ("about March 1850", "ABT MAR 1850"),
                ("between 1850 and 1860", "BET 1850 AND 1860"), ("1850-1860", "BET 1850 AND 1860"), ("1850s", "BET 1850 AND 1859"),
                ("from 1850 to 1860", "FROM 1850 TO 1860"), ("1850 or 1860", "BET 1850 AND 1860"), ("11 FEB 1731/32", "11 FEB 1731/32"),
                ("03/05/1901", "BET 5 MAR 1901 AND 3 MAY 1901"), ("13/05/1901", "13 MAY 1901"),
                ("JAN-FEB-MAR 1850", "BET 1 JAN 1850 AND 31 MAR 1850"), ("@#DJULIAN@ 12 MAR 1850", "@#DJULIAN@ 12 MAR 1850"),
                ("@#DFRENCH R@ 12 VEND 3", "@#DFRENCH R@ 12 VEND 3"), ("INT 1850 (from the stone)", "1850"),
                ("12 марта 1850 г.", "12 MAR 1850"), ("между 1850 и 1860", "BET 1850 AND 1860"), ("1850-е", "BET 1850 AND 1859"),
                ("ок. 1850", "ABT 1850"), ("расчётный 1850", "CAL 1850"), ("Мария 1850", ""), ("unknown", "")):
            with self.subTest(text=text):
                value = parse_date(text)
                written = format_gedcom_date(value)
                self.assertEqual(written, shown)
                if value.earliest or value.latest:
                    again = parse_date(written)
                    self.assertEqual((again.earliest, again.latest), (value.earliest, value.latest))
        tree = self._ged("0 @D@ INDI", "1 NAME Ada /Vale/", "1 DEAT Y", "2 DATE the winter Mira was born, 1901",
                         "0 @L@ INDI", "1 NAME Mira /Quill/")
        self.assertIn("2 DATE (the winter Mira was born, 1901)\n", export_gedcom(tree, GedcomOptions(living="include"))[0])
        self.assertNotIn("Mira", export_gedcom(tree)[0])

    def test_a_remark_behind_a_date_is_not_a_date(self):
        remarks = ("1970, Mira Quill born 2001-06-26", "see Mira, born 2001", "1970 per gravestone", "2 FEB 1901, or so they say", "1942 or later",
                   "1942 (or later)", "1941-05-13 (or 1941-05-14)", "1850 (maybe)", "1850 (est.)", "1850 (1851)", "1850+", "1850-", "1850 BC",
                   "1850 onwards", "1850 или позже", "MAY 185?", "@#DJULIAN@ 6 MIR 1850", "@#DFRENCH R@ 6 MIRA 3", "HEBREW 6 MIR 5784")
        dates = (("около 1850", "ABT 1850"), ("до 1900 г.", "BEF 1900"), ("1850 или 1851", "BET 1850 AND 1851"), ("1960 to 1970", "FROM 1960 TO 1970"),
                 ("1942 г. или 1943 г.", "BET 1942 AND 1943"), ("1850?", "ABT 1850"), ("185?", "BET 1850 AND 1859"), ("about 850?", "ABT 850"))
        for text, shown in (*((text, "") for text in remarks), *dates):
            with self.subTest(text=text):
                self.assertEqual(format_gedcom_date(parse_date(text)), shown)

    def test_a_nickname_does_not_become_the_name_of_a_living_relative(self):
        for nickname in ("Nika", "(Nika)", "[Nika]", "Nika (Nik)", "Nika (as a girl)", "Nika, as a young girl", "Nika (as a girl) Vale", "Vale (as a girl) Nika"):
            lines = ("0 @D@ INDI", "1 NAME Ada /Vale/", f"1 NAME {nickname}", "1 NAME Addie", "1 DEAT Y", "0 @L@ INDI", "1 NAME Nika /Vale/")
            for mode in ("hide", "exclude"):
                with self.subTest(nickname=nickname, mode=mode):
                    text = export_gedcom(self._ged(*lines), GedcomOptions(living=mode))[0]
                    self.assertNotIn("Nika", text)
                    self.assertIn("1 NAME Addie /Vale/\n", text)

    def test_a_first_name_that_is_also_a_region_still_counts_in_a_place(self):
        tree = self._ged("0 @D@ INDI", "1 NAME Ada /Vale/", "1 BIRT", "2 PLAC Quill, Jordan Luma", "1 DEAT Y", "2 PLAC Quill, Jordan",
                         "0 @L@ INDI", "1 NAME Jordan Luma /Quill/")
        text = export_gedcom(tree)[0]
        self.assertNotIn("Luma", text)
        self.assertIn("2 PLAC Quill, Jordan\n", text)  # That is how a town in Jordan is written.

    def test_a_name_somebody_alive_also_goes_by_counts_in_a_place(self):
        tree = self._ged("0 @D@ INDI", "1 NAME Ada /Vale/", "1 DEAT Y", "2 PLAC Nika L., Quill", "0 @L@ INDI", "1 NAME Nika /Fenn/", "1 NAME Nika L. /Quill/")
        self.assertNotIn("PLAC", export_gedcom(tree)[0])

    def test_the_dead_keep_their_name_when_somebody_alive_has_it_the_other_way_round(self):
        tree = self._ged("0 @D@ INDI", "1 NAME Rowan Ellis /Reed/", "1 DEAT Y", "0 @L@ INDI", "1 NAME Reed /Rowan/")
        self.assertIn("1 NAME Rowan Ellis /Reed/\n", export_gedcom(tree)[0])

    def test_a_name_in_two_parts_of_a_place_is_found_as_it_is_written(self):
        for place in ("Quill, Jordan Luma", "Quill,, Jordan Luma", "Quill, 12 Mill Street, Jordan Luma", "van Quill, Jordan Luma",
                      "Quill, Mrs Jordan Luma", "Quill, (, Jordan Luma", "Jordan Luma, Quill", "Jordan Luma, Mrs Quill", "Jordan L., Quill"):
            with self.subTest(place=place):
                tree = self._ged("0 @D@ INDI", "1 NAME Ada /Vale/", "1 DEAT Y", f"2 PLAC {place}", "0 @L@ INDI", "1 NAME Jordan Luma /Quill/")
                self.assertNotIn("PLAC", export_gedcom(tree)[0])

    def test_a_year_with_an_unknown_last_digit_is_not_long_ago(self):
        for when in ("199?", "ABT 199?", "199 ?", "(199?)", "199. ?", "BET 199? AND 200?"):
            tree = self._ged("0 @B@ INDI", "1 NAME Ira /Fen/", "1 BIRT", f"2 DATE {when}", "2 PLAC Windmill",
                             "0 @D@ INDI", "1 NAME Ada /Vale/", "1 DEAT Y", "1 EVEN", "2 TYPE marriage", f"2 DATE {when}", "2 PLAC Seavale")
            for mode in ("hide", "exclude"):
                with self.subTest(when=when, mode=mode):
                    text = export_gedcom(tree, GedcomOptions(living=mode))[0]
                    for word in ("Ira", "Windmill", "Seavale"):
                        self.assertNotIn(word, text)

    def test_a_word_in_another_calendar_must_be_one_of_its_months(self):
        tree = self._ged("0 @D@ INDI", "1 NAME Ada /Vale/", "1 DEAT Y", "2 DATE @#DHEBREW@ 6 LUMA 5784", "1 BURI", "2 DATE @#DHEBREW@ 6 ADR 5784")
        text = export_gedcom(tree)[0]
        self.assertEqual(text.count("2 DATE"), 1)
        self.assertIn("2 DATE @#DHEBREW@ 6 ADR 5784\n", text)
        self.assertIn("2 DATE (@#DHEBREW@ 6 LUMA 5784)\n", export_gedcom(tree, GedcomOptions(living="include"))[0])

    def test_a_wedding_outside_a_family_stays_private_when_read_again(self):
        tree = self._ged("0 @A@ INDI", "1 NAME Kera /Tirn/", "1 DEAT Y", "1 FAMS @F@", "0 @B@ INDI", "1 NAME Pilo /Tirn/", "1 DEAT Y",
                         "1 FAMS @F@", "0 @F@ FAM", "1 WIFE @A@", "1 HUSB @B@", "0 @G@ FAM", "1 WIFE @A@", "1 MARR", "2 DATE 2008", "2 PLAC Weddle")
        first = export_gedcom(tree, GedcomOptions(living="include"))[0]
        self.assertIn("1 EVEN\n2 TYPE marriage\n2 DATE 2008\n2 PLAC Weddle\n", first)
        again = self._ged(*first.splitlines()[1:-1])
        self.assertIn("1 EVEN\n2 TYPE marriage\n2 DATE 2008\n2 PLAC Weddle\n", export_gedcom(again, GedcomOptions(living="include"))[0])
        for mode in ("hide", "names", "exclude"):
            text = export_gedcom(again, GedcomOptions(living=mode, include_details=True))[0]
            self.assertNotIn("Weddle", text)
            self.assertNotIn("2008", text)

    def test_with_two_partners_and_one_unknown_nobody_knows_whose_wedding_it_was(self):
        with tempfile.TemporaryDirectory() as folder:
            for key, extra in (("A", 'spouse: ["[[B]]", "[[Z]]"]\nmarried: 2008\nmarriage_place: Weddle\n'), ("B", "")):
                Path(folder, f"{key}.md").write_text(f"---\ntype: person\nname: {key} Tirn\ndied: 2020\n{extra}---\n", encoding="utf-8")
            tree = model.load(folder)
        self.assertNotIn("1 MARR", export_gedcom(tree, GedcomOptions(living="include"))[0])
        self.assertIn("2 TYPE marriage\n2 DATE 2008\n", export_gedcom(tree, GedcomOptions(living="include"))[0])
        self.assertNotIn("Weddle", export_gedcom(tree)[0])

    def test_a_remark_with_its_own_brackets_does_not_name_the_mother(self):
        for cell, mother in (("Ora Fen (daughter of Pela ([[Pela]]))", "Ora Fen"), ("Ora Fen ([[Ora]])", "Ora Fen"), ("[[Pela]] (née Fen)", "Pela Fen"),
                             ("Ora Fen (see [[Pela]]", "Ora Fen"), ("Ora Fen [daughter of [[Pela]]]", "Ora Fen"), ("Ora Fen [[[Ora]]]", "Ora Fen")):
            with self.subTest(cell=cell), tempfile.TemporaryDirectory() as folder:
                for key, body in (("Ora", ""), ("Pela", ""), ("Tina", f"## Vitals\n| Mother | {cell} |\n")):
                    Path(folder, f"{key}.md").write_text(f"---\ntype: person\nname: {key} Fen\ndied: 2020\n---\n{body}", encoding="utf-8")
                tree = model.load(folder)
                self.assertEqual([tree.people[link.parent].name for link in tree.people["Tina"].parents], [mother])

    def test_a_remark_beside_a_partner_does_not_name_the_partner(self):
        for field, found in (('spouse: "Ora Fen (sister of [[Pela]])"', "Ora"), ('spouse: "P (senior)"', "P (senior)"), ('spouse: "[[P (senior)]]"', "P (senior)"),
                             ('spouse: "P (senior) (sister of [[Ora]])"', "P (senior)"), ('spouse: "P (senior) [sister of [[Ora]]]"', "P (senior)"),
                             ('parents: ["Ora Fen (daughter of [[Pela]])"]', "Ora")):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as folder:
                for key, name, extra in (("Ora", "Ora Fen", ""), ("Pela", "Pela Fen", ""), ("P (senior)", "Old Pim", ""), ("P", "Young Pim", ""), ("Tina", "Tina Fen", field + "\n")):
                    Path(folder, f"{key}.md").write_text(f"---\ntype: person\nname: {name}\ndied: 2020\n{extra}---\n", encoding="utf-8")
                tina = model.load(folder).people["Tina"]
                self.assertEqual([*tina.spouses, *(link.parent for link in tina.parents)], [found])

    def test_a_cell_names_only_what_it_says_in_full(self):
        # Two people have nearly the same name. Leaving words out of a cell could pick the wrong one.
        for cell, found in (("Ora Fen", ["B"]), ("Ora [May] Fen", ["C"]), ("Ora (May) Fen (sister of [[B]])", ["C"]), ("Ora [May] Fen (divorced)", []),
                            ("Ora Fen (divorced)", []), ("(May) Ora Fen", []), ("(Tavi) Ora Fen", []), ("Ora May Fen (\u26ad [[B]])", ["C"]),
                            ("[Ora Fen](C.md)", []), ("[Ora Fen](B.md) or [Ora May Fen](C.md)", []), ("[Ora [May] Fen](C.md)", []),
                            ("Ora Fen [[Ora](C.md)]", []), ("[Ora May Fen](people/Ora_Fen.md)", []), ("Ora Fen (sister of [Ora May Fen](C.md))", [])):
            for kind in ("spouse", "Mother"):
                with self.subTest(cell=cell, kind=kind), tempfile.TemporaryDirectory() as folder:
                    row, cell_row = (f'spouse: "{cell}"\n', "") if kind == "spouse" else ("", f"## Vitals\n| Mother | {cell} |\n")
                    for key, name, extra, body in (("A", "Tavi Kell", row, cell_row), ("B", "Ora Fen", "", ""), ("C", "Ora May Fen", "", "")):
                        Path(folder, f"{key}.md").write_text(f"---\ntype: person\nname: {name}\ndied: 2020\n{extra}---\n{body}", encoding="utf-8")
                    tavi = model.load(folder).people["A"]
                    self.assertEqual([*tavi.spouses, *(link.parent for link in tavi.parents)], found)

    def test_a_very_long_cell_is_read_quickly(self):
        for cell in ("(x)" * 400 + " Ora Fen " + "(y)" * 400, "(" * 60000, "[[" * 1000, "(" + " " * 60000 + "[[Pela]] x)", "[Ora](C.md" + " " * 60000 + "x)"):
            with self.subTest(cell=cell[:12]), tempfile.TemporaryDirectory() as folder:
                Path(folder, "Tina.md").write_text(f"---\ntype: person\nname: Tina Fen\n---\n## Vitals\n| Mother | {cell} |\n", encoding="utf-8")
                start = time.perf_counter()
                model.load(folder)
                self.assertLess(time.perf_counter() - start, 2)

    def test_what_is_left_beside_a_remark_must_be_a_full_name(self):
        for cell, partner in (("Mira ([[Mira_Tev]]?), daughter of [[Neri_Mall]]", "Mira_Tev"), ("Mira (**[[Mira_Tev]]**)", "Mira_Tev"),
                              ("Mira (likely [[Mira_Tev]]), daughter of [[Neri_Mall]]", None), ("(with [[Neri_Mall]]) [[Mira_Tev]]", None),
                              ("Neri (likely [[Mira_Tev]])", None), ("(likely [[Mira_Tev]])", None), ("(likely [[Mira_Tev]]) people/Neri", None),
                              ("(daughter of [[Nobody]])", None), ("?", None), ("Neri Mall (daughter of [[Mira_Tev]])", "Neri"),
                              ("Neri Mall (see [[Neri_Mall_Jr]])", None), ("Neri Mall Jr (son of [[Neri]])", "Neri_Mall_Jr"),
                              ("[[Mira_Tev]] (daughter of [[Neri]])", "Mira_Tev")):
            with self.subTest(cell=cell), tempfile.TemporaryDirectory() as folder:
                for key, name, life, extra, body in (("Tavo", "Tavo Dell", "deceased", "married: 1997\nmarriage_place: Plovermere\n", f"## Vitals\n| Spouse | {cell} |\n"),
                                                     ("Mira_Tev", "Mira Tev", "living", "", ""), ("Neri", "Neri Mall", "deceased", "", ""),
                                                     ("Neri_Mall_Jr", "Neri Mall Jr", "living", "", ""),
                                                     ("Nameless", "???", "deceased", "", "")):
                    Path(folder, f"{key}.md").write_text(f'---\ntype: person\nname: "{name}"\nlife_status: {life}\n{extra}---\n{body}', encoding="utf-8")
                tree = model.load(folder, "Tavo")
                self.assertEqual(tree.people["Tavo"].spouses, [partner] if partner else [])
                self.assertFalse(tree.people["Tavo"].parents)
                for living in ("hide", "exclude"):
                    text = export_gedcom(tree, GedcomOptions(living=living))[0]
                    self.assertEqual("1997" in text or "Plovermere" in text, partner == "Neri")

    def test_a_long_text_never_continues_with_a_link(self):
        for length in range(200, 260):
            tree = self._ged("0 @A@ INDI", "1 NAME Eda /Tirn/", "1 DEAT Y", f"2 DATE winter {'x' * length}@I2@")
            text = export_gedcom(tree, GedcomOptions(living="include"))[0]
            self.assertNotRegex(text, r"CONC @")
            self.assertIn(f"(winter {'x' * length}@I2@)", text.replace("\n3 CONC ", ""))
            tree = self._ged("0 @A@ INDI", "1 NAME Eda /Tirn/", "1 DEAT Y", f"2 DATE winter {'@@' * length}x")
            self.assertNotRegex(export_gedcom(tree, GedcomOptions(living="include"))[0], r"CONC @")

    def test_a_christening_that_never_was_gets_no_yes(self):
        tree = self._ged("0 @D@ INDI", "1 NAME Ada /Vale/", "1 DEAT Y", "1 CHR", "2 NOTE Never christened")
        self.assertIn("1 CHR\n", export_gedcom(tree, GedcomOptions(living="include"))[0])

    def test_long_jobs_stay_within_the_line_limit(self):
        tree = self._ged("0 @D@ INDI", "1 NAME Ada /Vale/", "1 DEAT Y", "1 OCCU " + "x" * 260)
        text, _ = export_gedcom(tree, GedcomOptions(living="include"))
        self.assertLessEqual(max(map(len, text.splitlines())), 255)

    def test_private_exports_keep_maiden_names(self):
        for name, line in (("Ann Example (née Reed)", "1 NAME Ann /Reed/"),
                           ("Анна Петровна Иванова (урожд. Сидорова)", "1 NAME Анна Петровна /Сидорова/")):
            for mode in ("hide", "names", "exclude"):
                with self.subTest(mode=mode, name=name):
                    text, _ = export_gedcom(self._family(name), GedcomOptions(living=mode))
                    self.assertIn(line, text)

    def test_wedding_with_a_living_spouse_is_not_given_to_the_first_marriage(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, more, status in (("Ann", "died: 1970\n", "deceased"), ("Fay", "", "living"),
                                       ("Bob", 'died: 2010\nspouse: ["[[Ann]]", "[[Fay]]"]\nmarried: 1985\n', "deceased")):
                (Path(tmp) / f"{name}.md").write_text(
                    f"---\ntype: person\nname: {name} Example\n{more}life_status: {status}\n---\n", encoding="utf-8")
            tree = model.load(tmp, "Bob")
        self.assertEqual(sorted(tree.people["Bob"].spouses), ["Ann", "Fay"])
        self.assertIn("1985", export_gedcom(tree, GedcomOptions(living="include"))[0])
        for mode in ("hide", "names", "exclude"):
            with self.subTest(mode=mode):
                self.assertNotIn("1985", export_gedcom(tree, GedcomOptions(living=mode))[0])

    def test_parent_cell_ignores_other_people_in_brackets(self):
        for cell, parents in (("Ann Example (daughter of [[Pat]])", ["Ann"]), ("Someone (daughter of [[Pat]])", []),
                              ("([[Ann]])", ["Ann"]), ("[[Ann]] (birth record)", ["Ann"]), ("(aunt of [[Pat]])", []),
                              ("[[Ann (senior)]]", ["Ann (senior)"]), ("[[Ann (senior)]] (see [[Pat]])", ["Ann (senior)"]),
                              ("Ann (senior)", ["Ann (senior)"]), ("Ann Example (daughter of [[Pat]] (b. 1890))", ["Ann"]),
                              ("Ann Example (daughter of [[Pat]]", ["Ann"]), ("Annie ([[Ann]])", ["Ann"])):
            with self.subTest(cell=cell), tempfile.TemporaryDirectory() as tmp:
                for name in ("Ann", "Ann (senior)", "Pat"):
                    (Path(tmp) / f"{name}.md").write_text(
                        f"---\ntype: person\nname: {name} Example\nlife_status: deceased\n---\n", encoding="utf-8")
                (Path(tmp) / "Kid.md").write_text(
                    "---\ntype: person\nname: Kid Example\nlife_status: deceased\n---\n## Vital Information\n"
                    f"| Field | Value | Source |\n|---|---|---|\n| Mother | {cell} | Register |\n", encoding="utf-8")
                tree = model.load(tmp, "Kid")
                self.assertEqual([link.parent for link in tree.people["Kid"].parents], parents)

    def test_min_tier_filters_weak_parent_links(self):
        tree = model.load(VAULT)
        all_text, all_stats = export_gedcom(tree, GedcomOptions(living="include", min_tier="unsourced"))
        strict_text, strict_stats = export_gedcom(tree, GedcomOptions(living="include", min_tier="strong_signal"))
        self.assertEqual(all_stats.links_filtered, 0)
        self.assertGreater(strict_stats.links_filtered, 0)
        self.assertLessEqual(strict_stats.families_exported, all_stats.families_exported)
        self.assertIn("1 CHAR UTF-8", strict_text)

    def test_mixed_parent_tiers_keep_individual_statuses(self):
        strong = model.Person("Strong", "Strong Parent", life_status="deceased")
        weak = model.Person("Weak", "Weak Parent", life_status="deceased")
        child = model.Person("Child", "Child Example", life_status="deceased")
        child.parents = [
            model.ParentLink("Child", "Strong", role="father", tier="strong_signal"),
            model.ParentLink("Child", "Weak", role="mother", tier="speculative"),
        ]
        strong.children = ["Child"]
        weak.children = ["Child"]
        tree = model.Tree(
            {"Strong": strong, "Weak": weak, "Child": child},
            root="Child",
        )

        text, _ = export_gedcom(tree, GedcomOptions(living="include"))
        child_block = text.split("1 NAME Child Example", 1)[1].split("\n0 @", 1)[0]
        self.assertEqual(child_block.count("1 FAMC "), 2)
        self.assertEqual(child_block.count("2 STAT proven"), 1)
        self.assertEqual(child_block.count("Evidence tier: speculative."), 1)

    def test_adoptive_family_stays_separate_with_pedi_adopted(self):
        tree = model.load(GED, "I47")
        text = gedcom.render(tree, GedcomOptions(living="include"))
        self.assertIn("2 PEDI adopted", text)
        reloaded = self._roundtrip(text)
        adopted = [
            link
            for person in reloaded.people.values()
            for link in person.parents
            if link.kind == "adopted"
        ]
        self.assertTrue(adopted)

    def test_sources_can_be_disabled_and_notes_are_opt_in(self):
        note_vault = self.folder / "note_vault"
        note_vault.mkdir()
        (note_vault / "Ada_Example.md").write_text(
            "---\ntype: person\nname: Ada Example\nborn: 1850\ndied: 1920\n"
            "life_status: deceased\nsources:\n  - Parish Register 1850\n---\n"
            "## Vital Information\n| Born | 1850 | Parish Register 1850 |\n",
            encoding="utf-8",
        )
        tree = model.load(note_vault)
        tree.people["Ada_Example"].notes.append("Private research remark")

        # Like the family page, a file without the living holds no titles until somebody has read them.
        default_text, default_stats = export_gedcom(tree, GedcomOptions())
        self.assertEqual(default_stats.sources_exported, 0)
        self.assertNotIn("Parish Register", default_text)
        for options in (GedcomOptions(include_details=True), GedcomOptions(living="include")):
            text, stats = export_gedcom(tree, options)
            self.assertEqual(stats.sources_exported, 1)
            self.assertIn("0 @S1@ SOUR", text)
            self.assertNotIn("Private research remark", text)

        no_src_text, no_src_stats = export_gedcom(
            tree, GedcomOptions(include_sources=False, include_notes=True, include_details=True)
        )
        self.assertEqual(no_src_stats.sources_exported, 0)
        self.assertNotIn("0 @S1@ SOUR", no_src_text)
        self.assertIn("Private research remark", no_src_text)

    def test_exporter_is_deterministic(self):
        tree = model.load(VAULT)
        first = GedcomExporter(tree, GedcomOptions(living="hide")).export()
        second = GedcomExporter(tree, GedcomOptions(living="hide")).export()
        self.assertEqual(first, second)

    def test_explicit_parent_roles_assign_unknown_sex_parents(self):
        with tempfile.TemporaryDirectory() as tmp:
            note_vault = Path(tmp) / "roles_vault"
            note_vault.mkdir()
            (note_vault / "A_Mother.md").write_text(
                "---\ntype: person\nname: Alex Parent\nlife_status: deceased\ndied: 1980\n---\n",
                encoding="utf-8",
            )
            (note_vault / "Z_Father.md").write_text(
                "---\ntype: person\nname: Sam Parent\nlife_status: deceased\ndied: 1980\n---\n",
                encoding="utf-8",
            )
            (note_vault / "Child_One.md").write_text(
                "---\ntype: person\nname: Kid One\nlife_status: deceased\ndied: 2020\n---\n"
                "## Parent Links\n"
                "| Parent | Role | Tier | Record that names the parent | What would settle it |\n"
                "|---|---|---|---|---|\n"
                "| [[Z_Father]] | father | strong_signal | Birth cert | |\n"
                "| [[A_Mother]] | mother | strong_signal | Birth cert | |\n",
                encoding="utf-8",
            )
            tree = model.load(note_vault)
            text, _ = export_gedcom(tree, GedcomOptions(living="include"))
            # Determine xrefs for Sam (father) and Alex (mother)
            lines = text.splitlines()
            xref = {}
            cur = ""
            for line in lines:
                if line.startswith("0 @I") and line.endswith("@ INDI"):
                    cur = line.split()[1]
                elif line.startswith("1 NAME Sam"):
                    xref["father"] = cur
                elif line.startswith("1 NAME Alex"):
                    xref["mother"] = cur
            self.assertIn(f"1 HUSB {xref['father']}", text)
            self.assertIn(f"1 WIFE {xref['mother']}", text)

    def test_extra_female_parent_emits_wife_tag(self):
        with tempfile.TemporaryDirectory() as tmp:
            note_vault = Path(tmp) / "extra_parents"
            note_vault.mkdir()
            (note_vault / "P1.md").write_text(
                "---\ntype: person\nname: One\nsex: F\nlife_status: deceased\ndied: 1990\n---\n",
                encoding="utf-8",
            )
            (note_vault / "P2.md").write_text(
                "---\ntype: person\nname: Two\nsex: F\nlife_status: deceased\ndied: 1990\n---\n",
                encoding="utf-8",
            )
            (note_vault / "P3.md").write_text(
                "---\ntype: person\nname: Three\nsex: F\nlife_status: deceased\ndied: 1990\n---\n",
                encoding="utf-8",
            )
            (note_vault / "Child.md").write_text(
                "---\ntype: person\nname: Child\nlife_status: deceased\ndied: 2020\n---\n"
                "## Parent Links\n"
                "| Parent | Role | Tier | Record that names the parent | What would settle it |\n"
                "|---|---|---|---|---|\n"
                "| [[P1]] | parent | strong_signal | r | |\n"
                "| [[P2]] | parent | strong_signal | r | |\n"
                "| [[P3]] | parent | strong_signal | r | |\n",
                encoding="utf-8",
            )
            tree = model.load(note_vault)
            text, _ = export_gedcom(tree, GedcomOptions(living="include"))
            fam_block = text.split("0 @F1@ FAM", 1)[1].split("\n0 ", 1)[0]
            self.assertEqual(fam_block.count("1 WIFE "), 2)
            self.assertEqual(fam_block.count("1 HUSB "), 1)


class CliTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def test_cli_gedcom_writes_file_and_reports_stats(self):
        out = self.folder / "tree.ged"
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "gedcom", str(VAULT), "--out", str(out)],
            cwd=self.folder,
            capture_output=True,
            encoding="utf-8",
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("Exported 7 people", result.stderr)
        content = out.read_text(encoding="utf-8")
        self.assertIn("2 VERS 5.5.1", content)
        self.assertIn("1 CHAR UTF-8", content)
        self.assertIn("0 TRLR", content)

    def test_cli_gedcom_refuses_to_overwrite_existing_file(self):
        out = self.folder / "existing.ged"
        out.write_text("my notes\n", encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "gedcom", str(VAULT), "--out", str(out)],
            cwd=self.folder,
            capture_output=True,
            encoding="utf-8",
            timeout=15,
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(out.read_text(encoding="utf-8"), "my notes\n")

    def test_cli_gedcom_stdout_mode(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "gedcom", str(VAULT), "--living", "exclude", "--no-sources"],
            cwd=self.folder,
            capture_output=True,
            encoding="utf-8",
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0 HEAD", result.stdout)
        self.assertIn("0 TRLR", result.stdout)
        self.assertIn("0 sources", result.stderr)


if __name__ == "__main__":
    unittest.main()
