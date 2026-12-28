---
name: gedcom-export
description: Export a genealogy vault or existing GEDCOM file to GEDCOM 5.5.1 (UTF-8) using scripts/family_tree.py gedcom for import into MyHeritage, Ancestry, FamilySearch, Geni, or offline genealogy programs. Use when someone asks to export, generate, regenerate, or share a .ged file.
---

# GEDCOM Export

Export a family tree offline with `scripts/family_tree.py gedcom` (implemented in `scripts/treekit/gedcom.py`). It uses Python 3.9 or newer, standard library only, and no network access. On Windows, the command may be `py` or `python` instead of `python3`.

## Find the toolkit

The toolkit is the folder three levels above this file: `${CLAUDE_SKILL_DIR}/../../..`. If that text was not filled in, it is the repository that holds this file. Below it is called `TOOLKIT`. Read from it and never write real family data into it.

## Command and flags

```
python3 TOOLKIT/scripts/family_tree.py gedcom TREE --out FILE [options]
```

| Flag | Default | Effect |
|---|---|---|
| `--living hide` | default | Anonymizes living people as `Living` and omits their dates, places, sources, and notes. People who have died keep names, dates, places, and grades. |
| `--living names` | none | Keeps living people's names while omitting dates, places, sources, and notes. |
| `--living exclude` | none | Omits living people completely. The same checks as `hide` apply to everybody else. |
| `--living include` | none | Exports full records for living people (useful when importing into MyHeritage, Ancestry, FamilySearch, or Geni, where the platform applies its own privacy controls). |
| `--min-tier TIER` | `unsourced` | Drops parent-child links (`FAMC`) weaker than `TIER` (`strong_signal`, `moderate_signal`, `speculative`, `unsourced`). Does not remove `INDI` records or spouse links. |
| `--details` | off | Includes jobs and sources when living people are hidden, named, or excluded. Read them first, because they can tell about living people. `--living include` always has them. |
| `--notes` | off | Includes free-text notes. Read them first, because they can mention living people. |
| `--no-sources` | off | Omits `SOUR` records and citations. |
| `--no-status-notes` | off | Omits `2 STAT` (`proven` / `challenged`) and `2 NOTE Evidence tier: ...` annotations on `FAMC`. |
| `--transliterate` | off | Adds a Latin alternate `1 NAME` (`2 TYPE aka`, `2 GIVN`, `2 SURN`, and `2 _MARNM` when present) for Cyrillic names to improve matching across Cyrillic and Latin trees. With `--living names`, living people keep only the name as written. |
| `--root WHO` | auto | Starts ordering with the given person's name or ID. |

## Steps

1. **Confirm export options.** Ask whether the person wants:
   - privacy masking (`--living hide`, the safe default), living names only (`--living names`), living people removed (`--living exclude`), or full records (`--living include`);
   - jobs and sources (`--details`) and free-text notes (`--notes`), after somebody has read them;
   - all parent links (`--min-tier unsourced`) or only stronger links;
   - Latin alternate names for Cyrillic entries (`--transliterate`).
2. **Keep existing exports safe.** The tool refuses to overwrite an existing file. Choose a new `--out` name rather than replacing a backup.
3. **Run the exporter.**
   - Export to share, which a person still reads before sending:
     ```
     python3 TOOLKIT/scripts/family_tree.py gedcom TREE --living hide --out export-safe.ged
     ```
   - Full personal import with transliterated alternate names:
     ```
     python3 TOOLKIT/scripts/family_tree.py gedcom TREE --living include --notes --transliterate --out export.ged
     ```
4. **Verify the result.**
   - Check the summary printed to stderr (`Exported ... people, ... families, ... sources (masked: ..., excluded: ..., links filtered: ...)`).
   - Run a round-trip check on the generated file:
     ```
     python3 TOOLKIT/scripts/family_tree.py check export.ged
     ```
5. **Protect privacy.** Never commit exported `.ged` files with real family data (especially with `--living include` or `--notes`) into the toolkit repository.

## Notes on names and places

- Maiden names written in parentheses such as `(née ...)` or `(урожд. ...)` are exported as `SURN` inside `/.../`, and the married surname is emitted in `2 _MARNM`.
- When a note says `(maiden name unknown)` or `(девичья фамилия неизвестна)`, the family surname is exported only as `2 _MARNM` so importers do not confuse a married surname with a maiden name.
- Inline Markdown markers (`**...**`, `` `...` ``) are stripped from `PLAC` values.
