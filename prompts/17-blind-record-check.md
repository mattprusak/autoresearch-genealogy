# Blind Record Check

Have a fresh reader look at your best records without knowing what you expect to find.

Whoever built a tree sees what the tree says. A reader who gets only the picture and a neutral question does not. Use this on the steps you are most sure of, because nobody questions those.

> **Sharded trees (optional):** if your `Family_Tree.md` has been split into shard files (listed in its File Index), read every reference to `Family_Tree.md` here as covering those files too. Un-sharded vaults can ignore this note.

## Inputs To Replace

- `[VAULT_PATH]`: path to your genealogy vault folder
- `[EVIDENCE_DIR]`: folder with your record images
- `[SAMPLE_SIZE]`: how many steps to test (20 is a good start)

## Autoresearch Configuration

**Goal**: Draw `[SAMPLE_SIZE]` steps marked `strong_signal` by lot, and find out whether a reader who does not know the expected answer reads the same child and parent in the record.

**Metric**: Number of sampled steps with a completed blind reading and a written comparison

**Direction**: Maximize completed readings. Do not aim for a high agreement rate. A mistake found is a success.

**Verify**: In `[VAULT_PATH]/Blind_Check.md`, every sampled step has a reading, a comparison and a verdict. Report how many were confirmed, corrected, marked lower and unreadable.

**Guard**:
- The reader must be a new session or another person. It must not see the tree, the file name if that contains names, or the expected answer.
- Ask neutral questions. "Who are the parents in this entry?" is neutral. "Is this Samuel, the son of John?" is not.
- Draw the sample by lot. Do not pick the easy ones, and do not replace a hard one.
- Keep living people out of the sample.
- Do not change the tree during the readings. Collect all of them first.

**Iterations**: 1 per 10 steps

**Protocol**:

1. **List** every step marked `strong_signal` that has a record image. Note how many have no image: they rest on somebody's word.

2. **Draw the sample** with a random number generator. Write down the full list and the seed, so that anybody can repeat the draw. You can prepare the draw offline across the whole tree:

```bash
python3 scripts/family_tree.py sample fixtures/example-family.ged --seed 42 --size 20 --json --out candidates.json
python3 scripts/family_tree.py sample fixtures/example-family.ged --seed 42 --size 20 --available confirmed.json --out organizer.txt --blind-out reader.md
```

The first command saves a preliminary list of non-living `strong_signal` steps with non-placeholder citations (including the full `candidates` list and counts), because this tool does not inspect image files on disk. Do not drop missing images after drawing; confirm which candidate steps actually have readable scans first, save those pairs in `confirmed.json`, and run the second command for the reproducible final draw with `--blind-out`. The tree is never modified, and the draw itself is not an audit.

3. **Prepare each test**: copy the image under a neutral name such as `test-07.jpg`. Write one question that says where to look, but not what is there: "Read the third entry on the right page. Who was born, when, and who are the parents? Write names as they are spelled. Mark every word you are not sure of."

4. **Read**: Give the image and the question to a fresh session. Ask for the exact words first and the meaning second. For old handwriting, use two readers who do not see each other's answers.

5. **Compare** with the tree, only after all readings are in:
   - Same people: confirmed
   - Small difference in spelling, date or place: correct the detail
   - The record does not name the parent: the step is not strong on this record alone. Look for the other records, or mark it lower
   - Another parent: stop, and run [15 Weakest Link Audit](15-weakest-link-audit.md) on this step
   - Readers disagree: look at the page yourself, enlarged

6. **Write the result** with the numbers: tested, confirmed, corrected, lowered, unreadable. Say how the sample was drawn.

7. **Fix the tree** and log every change with its old value.

8. **If more than one in ten steps failed**, your rule for `strong_signal` is too loose. Tighten it and test a new sample.

## Tips

- Most of what this finds is small: a wrong month, a farm name read as a surname, a publication date used as a death date.
- No contradiction in a sample is not a promise for the rest. Report the numbers, not a feeling.
