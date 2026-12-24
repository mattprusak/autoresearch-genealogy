# Research Waves

How to let several AI helpers search at the same time without ruining your tree.

Use this for a big job: five dead ends on different lines, one archive for every line, or a check of a hundred records. For one question, use one prompt. It is cheaper and easier to review.

## The Rule That Makes It Safe

**Many may read. One may write.**

Helpers search and hand in proposals. They never change the tree. One session collects the proposals, checks them, and writes. When two helpers edit the same family at the same time, you get two versions of one person, and no error message.

## Before The First Wave

1. **Make a backup.** Copy the vault, or commit it if you use Git.
2. **Measure.** Run `python3 scripts/family_tree.py check TREE` and save the result.
3. **Choose the questions.** Take them from "Where the proof stops" and from `Open_Questions.md`. One question for each helper, written so that you can tell when it is answered.
4. **Say what is already known.** Give each helper the facts, the records already read and the searches that found nothing. Otherwise it will repeat them.
5. **Set the limits.** Start with two to four helpers. More of them get in each other's way at the same website, and you cannot review what they bring. Download or convert at most four images at the same time, or the computer slows down.
6. **Expect to be cut off.** Long runs meet usage limits, and an old newspaper or a medical detail can stop an AI session by mistake. Results that are saved after each record survive this.

## The Brief For Each Helper

Copy this and fill it in. A helper knows only what you write here.

```
You are researching one question for a family tree.

QUESTION: [one question]
KNOWN FACTS: [names, dates, places, each with its source and tier]
ALREADY READ: [records]
SEARCHED WITHOUT RESULT: [exact words, places, years]
READ FIRST: [archive guide from archives/]

Rules:
- Do not change any file except your own proposal file: [path]
- Do not search for living people.
- Look at the image of a record before you quote it. Copy the exact words.
- An online tree is a clue, not a source.
- Name the other candidates and say why each fits or does not fit.
- Read reference/archive-manners.md. Respect sites that do not allow AI tools.
- Stop at sign in pages, fees, terms of use and human checks. Put what is behind them into your list of lookups. That is "not searched", never "not found".
- Save your proposal file after every record you read, so that nothing is lost if you are cut off.
- Stop when the question is answered, when the listed places are searched, or after [number] searches.
```

## The Proposal File

One file for each helper. The same six lists every time, so that proposals can be compared:

```json
{
  "question": "Who were the parents of Nora Whitfield?",
  "changes": [
    {
      "person": "Nora Whitfield",
      "field": "father",
      "old": "unknown",
      "new": "Amos Whitfield",
      "tier": "moderate_signal",
      "record": "Example County marriage register, 1889, page 14, entry 3",
      "exact_words": "daughter of Amos Whitfield, carter",
      "image_seen": true,
      "against": "A second Amos Whitfield lived in the next parish. Not ruled out."
    }
  ],
  "new_people": [],
  "corrections": [],
  "leads": [],
  "lookups_for_the_person": [],
  "negative_searches": [
    {
      "place": "Example County baptisms",
      "words": "Whitfield, Whitfeld, Witfield",
      "years": "1860 to 1872",
      "limits": "1866 is missing from the film"
    }
  ]
}
```

## Between The Waves

One session, and only one, does this:

1. **Read every proposal.** Compare them. Two helpers who used the same record are one source, not two.
2. **Open the records behind the important changes.** For a new parent, look at the image yourself or give it to a fresh reader with a neutral question. See [17 Blind Record Check](../prompts/17-blind-record-check.md).
3. **Look for the same person under two names**, and for two people under one name.
4. **Ask the person first** about every change that adds, replaces or removes a parent, a child or a marriage, or touches a sensitive subject. Show the evidence for and against. Until there is a clear yes, the change stays a proposal.
5. **Write the accepted changes.** One family at a time. Keep the old value and the reason.
6. **Measure again.** Run the check. If the number of proved ancestors went down, that may be right. Say why.
7. **Log it** in `Research_Log.md`: accepted, refused, and searches without a result.
8. **Tell the person in plain words.** First the best story that this wave brought up. Then three short lists: what the AI can do next for free, what the person can open in ten minutes, and what costs money, with the price.
9. **Choose the next questions** from the new list. The best question often changes after a wave.

## When To Stop

- Two waves in a row settled nothing. The missing record is probably not online. Write a letter with `templates/draft-letter.md`.
- The remaining questions all need money, an account or a visit. List them with the price and let the person choose.
- You have more proposals than you can check. Unchecked findings are not progress.

An empty list of questions does not prove that the tree is finished. It may only mean that nobody wrote down the next ones. Run the check once more before you stop.
