# Review Card: Weakest Link Audit

Prompt: [15 Weakest Link Audit](../prompts/15-weakest-link-audit.md)

## Good Output

- The step with the most people behind it was worked on first.
- Every verdict names a record, or names the record that would settle it.
- Other candidates for the parent are listed with the reason they were kept or ruled out.
- Some steps were marked lower or removed. That is normal.
- The number of ancestors connected by strong steps is given before and after.

## Red Flags

- Every step was raised and none was lowered.
- A step was raised because the parent is well documented, not because the parent is connected to the child.
- New ancestors appeared during the audit.
- Two copies of one record are counted as two sources.
- The case against the step is missing.

## Verify Manually

- Open the record for each step that was raised. Does it name the parent?
- Check that the child in the record is your person, not another one with the same name.
- Run `python3 scripts/family_tree.py check my-tree.ged` yourself, with your own file or vault folder, and compare the numbers.

## Reject The Result When

- The record does not name the parent and no reasoning is written down.
- The verdict rests on an online tree.
- The losing candidate was deleted.
- A parent was removed or replaced before you said yes.

## Next Prompt

If a verdict rests on one record image, run [17 Blind Record Check](../prompts/17-blind-record-check.md).
