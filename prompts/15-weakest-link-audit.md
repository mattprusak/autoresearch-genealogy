# Weakest Link Audit

Find the one uncertain step that the most ancestors depend on, and settle it.

Trust belongs to the step from a child to a parent, not to a person. A great-great-grandfather can have a perfect baptism record and still not be yours, because the step below him was a guess. This audit adds nobody to the tree. It makes the tree you have more certain.

> **Sharded trees (optional):** if your `Family_Tree.md` has been split into shard files (listed in its File Index), read every reference to `Family_Tree.md` here as covering those files too. Un-sharded vaults can ignore this note.

## Inputs To Replace

- `[VAULT_PATH]`: path to your genealogy vault folder
- `[TREE]`: your GEDCOM file, or the vault folder if it has person files
- `[TOOLKIT_PATH]`: path to this toolkit

## Autoresearch Configuration

**Goal**: Settle the weak parent steps in `[TREE]`, starting with the step that has the most people behind it. Settled means proved, honestly marked lower, or shown to be wrong.

**Metric**: Number of weak steps that now have a written verdict and the record behind it, or the exact record that would settle them

**Direction**: Maximize settled steps. Proving a step and finding out that it was wrong count the same.

**Verify**: Run `python3 [TOOLKIT_PATH]/scripts/family_tree.py check [TREE]` before and after each iteration. Copy the line that says how many ancestors connect through proved steps into `[VAULT_PATH]/Research_Log.md`.

**Guard**:
- Do not add new ancestors during this audit.
- Do not remove or replace a parent on your own. Propose it, show the evidence, and wait for a clear yes.
- Do not raise a step to `strong_signal` unless a record names the parent, or several records together leave no other candidate. Write down which of the two it is.
- A record that proves the parent existed does not prove the step. The record has to connect the child you have with the parent you have.
- Do not count two copies of one record, or two online trees, as two sources.
- Do not delete the losing candidate. Move them to `Open_Questions.md` with the reason.
- Do not search for living people. Steps among the living rest on what the family knows.
- Stop at sign in pages, fees and human checks, and list them for the person.

**Iterations**: 8, or until the first three weak steps are settled

**Protocol**:

1. **Measure**: Run the check. Read "Where the proof stops". Take the first step in the list that is not in the `Settled Steps` table yet (see 7).

2. **Write the case down before searching**. In the child's file, or in `Open_Questions.md`:
   - What does each record on this step say, word for word?
   - What was added by reasoning?
   - Who else could be the parent? Name every candidate of the right age in the right place.

3. **List the records that could name the parent**, best first:
   a. The child's own birth or baptism entry
   b. The child's marriage entry, licence or application
   c. The child's death certificate or burial entry (the informant may be wrong)
   d. A will, estate file or deed in which the child appears as an heir
   e. The same records for brothers and sisters. Use [18 Sibling Sweep](18-sibling-sweep.md)
   f. Pension, military, naturalization and church membership papers
   g. An obituary or a biography published while the family was alive

4. **Search for the best one that may survive.** Read the country guide in the toolkit's `archives/` folder first. Look at the image, not only the index.

5. **Test the match.** Do the age, place, husband or wife, occupation, neighbours and witnesses fit? Can you rule out the other candidates? If two people share the name, run [16 Same Name Separation](16-same-name-separation.md) before going on.

6. **Give a verdict** in the `Parent Links` table of the child's file:
   - Proved: `strong_signal`, and name the record that states it
   - Likely: `moderate_signal`, and name the record that would settle it
   - A guess: `speculative`
   - Wrong: mark it `speculative`, write down the reason, and ask the person before the link is removed. After a yes, move the old parent to `Open_Questions.md` and check everybody behind the step

7. **Log it** in `Research_Log.md`: the step, the records read, the searches that found nothing with their exact words and years, and the verdict. Add a row to a table with the heading `Settled Steps` (child, parent, verdict, record, date). If `[TREE]` is a GEDCOM file, the check cannot see verdicts in your notes and will show the same step again. Correct the rating of the source in the family tree program and export again, or go by the table.

8. **Measure again** and take the next step from the new list. The order changes after every verdict.

## Tips

- If the record that would settle a step costs money or needs a letter, that is a good result. Write the request with `templates/draft-letter.md` and move on.
- A step can be sure for the father and unsure for the mother. Judge them one by one.
- A weak step near the start of the tree matters more than ten new names at the far end.
