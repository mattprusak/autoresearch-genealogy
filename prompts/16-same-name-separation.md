# Same Name Separation

Decide whether the records under one name belong to one person or to two.

Fathers, sons, cousins and strangers shared names, often in one village in the same years. Mixing two of them gives you a person who never lived, with somebody else's parents. This is one of the most common serious mistakes that people and AI make.

> **Sharded trees (optional):** if your `Family_Tree.md` has been split into shard files (listed in its File Index), read every reference to `Family_Tree.md` here as covering those files too. Un-sharded vaults can ignore this note.

## Inputs To Replace

- `[VAULT_PATH]`: path to your genealogy vault folder
- `[ANCESTOR NAME]`: the name to test
- `[LOCATION]`: the parish, town or county, and its neighbours
- `[YEAR RANGE]`: the years to cover

## Autoresearch Configuration

**Goal**: Assign every record for `[ANCESTOR NAME]` in `[LOCATION]` during `[YEAR RANGE]` to a clearly separate person, or mark it as undecided.

**Metric**: Number of records in the comparison table that have an owner and a reason

**Direction**: Maximize, without forcing a record onto a person

**Verify**: In `[VAULT_PATH]/Same_Name_[ANCESTOR NAME].md`, count the rows with an owner and the rows marked `undecided`. Report both.

**Guard**:
- Start by assuming that there may be two people. One person has to be shown, not assumed.
- Do not use an online tree to decide. Many trees repeat the same mix-up.
- Do not assign a record because it is convenient for your line.
- `Senior` and `Junior` often meant older and younger, not father and son, and the words moved to the next man when one died.
- Leave a record `undecided` when the reasons are weak.
- Do not search for living people.

**Iterations**: 6

**Protocol**:

1. **Collect**: List every record for the name in the area, including the ones that do not fit your line. Include spelling variants and the neighbouring parishes or counties.

2. **Make one table**: date, place, record, exact name and title as written, age, husband or wife, children, occupation, land or address, neighbours and witnesses, signature or mark, owner, reason.

3. **Look for things that one person cannot do**: being in two places on one day, acting after a burial, two wives alive at the same time, two ages that differ by more than a few years, signing in one record and making a mark in a later one.

4. **Find anchors.** An anchor is a detail that follows one person through several records: a piece of land, a wife's first name, a trade, a farm name, a neighbour who appears again and again, a signature. Build each person outward from an anchor.

5. **Assign the rest** by the anchors. Write the reason in each row.

6. **Check your own tree against the result.** For each fact in the ancestor's file, ask which person's record it came from. Move the facts that belong to the other person.

7. **Leave a warning for the next researcher.** Put a note at the top of the ancestor's file: "Not the same person as ... who ...". Log the result in `Research_Log.md`.

8. **Follow the damage.** If a parent, a wife or a story came from the other person's records, correct that step and run `family_tree.py check` again.

## Tips

- Titles matter. "Mr." or "Esquire" in an old court book marked rank. A planter and a judge were not the same man.
- Tax lists and church lists show two men side by side in the same year. They are the fastest proof that there were two.
- When no anchor exists, say so. "Two men, not separated yet" is a correct answer.
