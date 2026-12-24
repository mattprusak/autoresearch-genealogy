# Family Stories Intake

Turn a recorded or written family conversation into clues that can be checked, without losing the voice of the person who told it.

> **Sharded trees (optional):** if your `Family_Tree.md` has been split into shard files (listed in its File Index), read every reference to `Family_Tree.md` here as covering those files too. Un-sharded vaults can ignore this note.

## Inputs To Replace

- `[VAULT_PATH]`: path to your genealogy vault folder
- `[SOURCE_PATH]`: the transcript, notes or letter
- `[SPEAKER]`: who told the stories, and how they are related to the family
- `[DATE]`: the day of the conversation

## Autoresearch Configuration

**Goal**: Extract every claim about dead relatives from `[SOURCE_PATH]`, note how `[SPEAKER]` knows it, and connect each claim with a record that could confirm it.

**Metric**: Number of claims with a speaker, a way of knowing, a tier and a next record to check

**Direction**: Maximize complete claims, not the number of claims

**Verify**: In the transcription note, count the rows of the Extracted Facts table that have all four fields filled in.

**Guard**:
- Confirm that the speaker agreed to the recording and to how you will use it. If you do not know, ask before going on.
- Keep the original recording and transcript unchanged. Work in a copy.
- Family memory starts as `speculative`. One conversation never adds an ancestor.
- Do not correct the speaker in the transcript. Write what they said, and put the difference in a separate note.
- Keep private what was told in confidence, and everything about living people. Do not use it in a web search.
- Do not quote one relative's answers to another without permission.
- Do not smooth over a contradiction between two relatives. Both versions are data.

**Iterations**: 4

**Protocol**:

1. **Save the source**: file the recording and the transcript, and create a note from `templates/transcription.md` with `document_type: oral-history`, the speaker, the interviewer and the date.

2. **Mark names first.** Automatic transcripts garble names and places. List every one, compare it with the tree, and make a short list of questions for the speaker: "Did you say Lena or Lina?"

3. **Extract claims** into the Extracted Facts table. Use the version for spoken sources, with a speaker, a way of knowing, a tier and a next record for each claim. These are the ways of knowing:
   - saw or lived it
   - heard it from a named person
   - family tradition, source forgotten
   - read it somewhere

4. **Pull out the clues that are easy to miss**: nicknames, farm and street names, employers, churches, ships, neighbours, who was not spoken to, who kept the photographs, who else may remember.

5. **Match each claim with a record**: "He came over when he was twelve" becomes a range of years for passenger lists. "She is buried next to her sister" becomes a cemetery search.

6. **Compare with the tree.** List what agrees, what is new and what contradicts. A story that is wrong in the details is often right about something: keep it.

7. **Update the vault**: leads go to `Open_Questions.md`, new names to `Unresolved_Persons.md`, objects and albums to `Data_Inventory.md`, and the story itself, in the speaker's words, to the person's file.

8. **Prepare the follow-up**: the three best questions for a second conversation, and one thing you can give back, such as a record or photograph you found because of what they said.

## Tips

- The most useful sentence is often a side remark. Read the whole transcript, not only the answers.
- Do this in the same week. You still remember the tone of voice, and the speaker still remembers what else they wanted to say.
