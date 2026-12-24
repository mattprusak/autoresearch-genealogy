# Review Card: Blind Record Check

Prompt: [17 Blind Record Check](../prompts/17-blind-record-check.md)

## Good Output

- The sample was drawn by lot, and the draw can be repeated.
- The readers did not see the tree or the expected answer.
- The report gives numbers: tested, confirmed, corrected, lowered and unreadable.
- Words the reader was not sure of are marked.
- Changes in the tree keep the old value.

## Red Flags

- Everything was confirmed and nothing was corrected in a large sample.
- The question contained the expected name.
- The image file name contained the names of the people.
- Hard images were replaced with easier ones.

## Verify Manually

- Read two of the confirmed records yourself without looking at the tree first.
- Read every record on which the readers disagreed.
- Check that the lowered steps are also lowered in the tree.

## Reject The Result When

- The same session that built the tree did the reading.
- The sample was chosen by hand.
- Readings were changed after the comparison.

## Next Prompt

Run [15 Weakest Link Audit](../prompts/15-weakest-link-audit.md) for every step that was lowered.
