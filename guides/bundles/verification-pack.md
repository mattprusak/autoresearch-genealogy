# Verification Pack

Use this when you already have a family tree and want to make it more trustworthy.

## Who It Is For

- You have a GEDCOM, online tree, spreadsheet, or notes from another researcher.
- You suspect some names, dates, or relationships are copied from unsourced trees.
- You want to check before expanding.

## What To Prepare

- `Family_Tree.md` populated with the current tree.
- Any source files, citations, or transcriptions you already have.
- A list of known contradictions in `Open_Questions.md`.
- Living people marked and redacted before sharing.

## Order

1. Use [Privacy Mode](../privacy-mode.md).
2. Run `python3 scripts/family_tree.py check my-tree.ged`, with the name of your own file or vault folder. It finds impossible dates, possible mix-ups and the places where the proof stops.
3. Run [02 Cross-Reference Audit](../../prompts/02-cross-reference-audit.md).
4. Run [05 Source Citation Audit](../../prompts/05-source-citation-audit.md).
5. Run [15 Weakest Link Audit](../../prompts/15-weakest-link-audit.md) on the first steps in the list.
6. Run [17 Blind Record Check](../../prompts/17-blind-record-check.md) on the steps you are most sure of.
7. Run [04 GEDCOM Completeness](../../prompts/04-gedcom-completeness.md) if you use GEDCOM.
8. Run [07 Timeline Gap Analysis](../../prompts/07-timeline-gap-analysis.md) after contradictions are resolved.

## Stop And Review

Stop if:

- A parent-child link comes from only one user-contributed tree.
- A person has conflicting birthplaces or spouses.
- A GEDCOM export includes living-person details.
- The AI “fixes” a conflict without explaining which source wins.

## Human Review

Use these checks before accepting changes:

- `review-cards/02-cross-reference-audit.md`
- `review-cards/05-source-citation-audit.md`
- `review-cards/15-weakest-link-audit.md`
- `review-cards/17-blind-record-check.md`
- `review-cards/04-gedcom-completeness.md`
- `review-cards/07-timeline-gap-analysis.md`
- `checklists/before-you-add-an-ancestor.md`

## Expected Outputs

- A discrepancy list.
- Under-sourced people and relationships.
- GEDCOM issues to fix.
- A clearer list of safe expansion targets.
