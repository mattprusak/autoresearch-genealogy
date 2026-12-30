"""Find the file that holds a person when a tree has outgrown one file."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "tree_locator.py"


class LocatorTests(unittest.TestCase):
    def locate(self, region, body, *args):
        """Run it as a person does, because what goes wrong depends on the encoding of the computer."""
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "Family_Tree.md").write_text(
                f"# Tree\n\n| File | Region |\n|---|---|\n| [[Family_Tree_North]] | {region} |\n", encoding="utf-8")
            Path(folder, "Family_Tree_North.md").write_text(f"### Generation 5\n\n{body}\n", encoding="utf-8")
            result = subprocess.run([sys.executable, "-B", str(SCRIPT), "--vault", folder, "--csv", *args],
                                    capture_output=True, encoding="utf-8", timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        return [line for line in result.stdout.splitlines() if line][1:]

    def test_a_region_in_any_language(self):
        for region in ("Highland", "Møre og Romsdal", "Иваново", "Łódź"):
            with self.subTest(region=region):
                self.assertEqual(self.locate(region, "**Ada Vale** (b. 1850)"), [f"Ada Vale,Family_Tree_North.md,5,{region}"])

    def test_russian_names(self):
        for name, remark in (("Мира Тумова", "1850 – 1910"), ("Пётр Иванович Валь", "род. в Твери"), ("Ёлка Фон Валь", "ум. 1910"),
                             ("Иван фон Валь", "крещён в Твери")):
            with self.subTest(name=name):
                self.assertEqual(self.locate("North", f"**{name}** ({remark})"), [f"{name},Family_Tree_North.md,5,North"])
        for label in ("**Открытые вопросы** (обновлено в 2026)", "**ВТОРОЙ БРАК** (1850)", "**Мира Тумова** (см. ниже)"):
            with self.subTest(label=label):
                self.assertEqual(self.locate("North", label), [])


if __name__ == "__main__":
    unittest.main()
