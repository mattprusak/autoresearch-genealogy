# Confidence Tiers

A framework for classifying genealogical claims by the strength of their evidence.

For a beginner-friendly translation, see [Source Grades In Plain Language](../guides/plain-language/source-grades.md).

## Grade The Step, Not Only The Person

An ancestor can be very well documented and still not be yours. What connects you is the step from each child to each parent, so give every step its own tier. Use the `Parent Links` table in `templates/person.md`.

| Tier for a step | What it means |
|---|---|
| `strong_signal` | A record made close to the event names this parent for this child, or several independent records together leave no other candidate |
| `moderate_signal` | The records fit and nothing speaks against it, but none of them names the parent |
| `speculative` | A clue: an online tree, a family story, a name, a place or DNA alone |
| `unsourced` | Nobody wrote down why |

A line is only as strong as its weakest step. If one step is `speculative`, everybody behind it is `speculative` for you, whatever records they have. `python3 scripts/family_tree.py check TREE` does this calculation and shows which step to work on first. Without changing any link or grade, it also warns on a deceased person's non-known links when a `Parent Links` row is marked `strong_signal` with no record attached, and uses a conservative title heuristic to warn when a `strong_signal` or `moderate_signal` link names only known online family trees. It does not judge whether a source is primary or independent, and it leaves ambiguous descriptions alone (such as a record hosted on a genealogy platform).

## The Three Tiers

### Strong Signal

Both independent data sources agree, and documented genealogy confirms the connection.

**Criteria**:
- At least two independent sources corroborate the claim
- Primary documents (vital records, church registers, military records) support it
- The claim is consistent with known historical and geographic context
- No contradicting evidence exists

**Examples** (anonymized):
- "~50% Northern European ancestry" when two DNA providers broadly agree, multiple documented ancestors are from that region, and haplogroup analysis is consistent
- A birth date confirmed by both a birth certificate and a baptism record
- An emigration confirmed by both a departure record and an arrival manifest

### Moderate Signal

Sources roughly agree, but with some ambiguity. Partial genealogical support.

**Criteria**:
- One primary source supports the claim, or
- Multiple secondary sources agree, or
- DNA and genealogy point in the same direction but with some imprecision
- Minor contradictions exist but can be explained

**Examples** (anonymized):
- "~12 to 28% French/German" when providers give different percentages due to different categorization systems
- A birthplace identified from a secondary source (newspaper obituary) but not yet confirmed by a vital record
- A parent-child relationship established through census records but not a birth certificate

### Speculative

Suggested by limited or ambiguous evidence. Needs further research before it can be relied upon.

**Criteria**:
- Single source only, or
- Source is tertiary (family tree, oral history, photo caption), or
- Contradicted by other evidence, or
- Based on inference rather than direct documentation

**Examples** (anonymized):
- A maiden name listed in a photo caption but contradicted by a vital record
- A trace ancestry percentage (<2%) that appears in one provider but not another
- A family relationship stated in oral history but not found in any records

## When to Assign Each Tier

| Situation | Tier |
|---|---|
| Two independent primary sources agree | Strong |
| One primary source, no contradictions | Strong |
| One primary source, minor contradictions | Moderate |
| Multiple secondary sources agree | Moderate |
| Single secondary source | Moderate (leaning Speculative) |
| Tertiary source only | Speculative |
| Inference from circumstantial evidence | Speculative |
| Contradicted by a primary source | Speculative (or reject) |

## The Assignment Rule

A genealogical claim should be elevated in confidence only when:

1. **The evidence independently predicts it.** The claim should follow from the sources, not be retrofitted to match a desired conclusion.
2. **The magnitude is plausible.** If a DNA percentage implies a fully Scandinavian great-grandparent, there should be a documented Scandinavian great-grandparent in the tree.
3. **No alternative explanation exists.** If two different ancestor lines could explain a genetic signal, you cannot confidently assign it to just one.
4. **Ideally, phased data confirms it.** For genetic claims, being able to trace a segment to a specific parent's contribution is the strongest form of assignment.

## Using Tiers in Practice

- **In person files**: Set `evidence_tier` to `strong_signal`, `moderate_signal`, or `speculative`
- **For completeness**: Set `profile_status` to `complete`, `partial`, or `stub`
- **In the family tree**: Mark unverified dates or relationships with `(unverified)` or `(speculative)`
- **In the genetic profile**: Group findings by Strong Signal / Moderate Signal / Speculative
- **In open questions**: Use tiers to prioritize which questions to research first (resolve Speculative claims before spending time on Strong ones)

## Frontmatter Mapping

| Evidence tier | Frontmatter value | Use when |
|---|---|---|
| Strong Signal | `strong_signal` | A primary source is decisive, or independent sources corroborate with no contradiction |
| Moderate Signal | `moderate_signal` | Evidence is credible but incomplete, indirect, or mildly conflicting |
| Speculative | `speculative` | Evidence is single-source, tertiary, inferred, or contradicted |

`profile_status` is separate from evidence quality. A well-sourced stub may have `evidence_tier: strong_signal` and `profile_status: stub` if only one fact is known.
