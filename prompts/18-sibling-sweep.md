# Sibling Sweep

Break a dead end by researching the brothers and sisters.

Your ancestor's own papers may be silent about the parents. A younger brother's death certificate, a sister's obituary or a bachelor uncle's estate file may name them. Brothers and sisters had the same parents and left other records.

> **Sharded trees (optional):** if your `Family_Tree.md` has been split into shard files (listed in its File Index), read every reference to `Family_Tree.md` here as covering those files too. Un-sharded vaults can ignore this note.

## Inputs To Replace

- `[VAULT_PATH]`: path to your genealogy vault folder
- `[ANCESTOR]`: the ancestor whose parents are unknown or uncertain
- `[LOCATION]`: where the family lived
- `[YEAR RANGE]`: when the children of this family were born, usually a span of 25 years

## Autoresearch Configuration

**Goal**: Find the brothers and sisters of `[ANCESTOR]` and search their records for the names, origin and movements of the parents.

**Metric**: Number of likely siblings whose main records (birth, marriage, death, obituary, estate) were each searched and logged

**Direction**: Maximize searched and logged siblings

**Verify**: In `[VAULT_PATH]/Siblings_of_[ANCESTOR].md`, count the siblings and, for each, the record types with a result or a logged negative search.

**Guard**:
- **Living people stay out.** Before you choose anybody, leave out everybody who is living or possibly living. Somebody without a recorded death counts as living, unless they were born at least 110 years ago. Never search for them, and never put their names into a search.
- A shared surname in one place is a reason to look, not proof of a brother or sister.
- Every sibling link needs its own evidence and its own tier. If the sibling link is a guess, the parents it leads to are a guess too.
- Half brothers and sisters may share only one parent. Check the marriages.
- Follow siblings only as far as they help with the parents. Do not trace their living descendants.
- Copying the parents from an online tree of a sibling's descendants is a clue, not a source.

**Iterations**: 8

**Protocol**:

1. **Collect candidates who have died** from what you already have: households in every census, witnesses and godparents, neighbours with the same surname, people buried in the same plot, heirs in one estate, travel companions, "brother of" in a newspaper.

2. **Rate each candidate**: what connects this person to `[ANCESTOR]`? Write the record and the tier.

3. **Pick the best ones to search.** Prefer:
   - the one who died last (later certificates and obituaries give more detail)
   - the one who died without children (the estate names brothers, sisters, nieces and nephews)
   - the one who stayed at home (local church books and histories)
   - the one who became known (biographies in county histories)

4. **Search each one** for the birth or baptism, marriage, death certificate, obituary, estate file, pension and naturalization. Write down the exact words about parents and birthplace.

5. **Compare the answers** in one table: sibling, record, father, mother, mother's name before marriage, birthplace, who gave the information.

6. **Weigh it.** Two siblings whose records name the same couple, given by different informants, are strong evidence. One informant repeated in three obituaries is one source.

7. **Go back to `[ANCESTOR]`** and connect: what proves that this person belongs to this family of brothers and sisters? Record the step in the `Parent Links` table with its tier.

8. **Log** all searches in `Research_Log.md`, including those that found nothing.

## Tips

- Order the known children by birth year. A gap of four or more years is often a missing child, and a missing record to look for.
- Children were often named for grandparents. This can suggest where to look. It proves nothing.
- Families moved together. When your ancestor appears from nowhere, look for a brother who arrived in the same year.
