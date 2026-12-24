# How To Run This

This is a toolkit, not an app and not a research service. It is a folder of instructions and small tools. You bring your family facts, and an AI helper on your own computer follows the instructions.

По-русски: [Как это запустить](../START_HERE.ru.md)

Pick one of the three ways.

## Way 1: Claude Code (easiest)

You need a Claude plan that includes Claude Code. The desktop app needs no terminal.

1. Download this toolkit: on the GitHub page select **Code**, then **Download ZIP**, and unzip it.
2. Open the Claude desktop app and select the **Code** tab.
3. Choose **Open folder** and pick the unzipped `autoresearch-genealogy` folder.
4. Type what you want in normal words. For example:

```
Help me start my family tree. I have a GEDCOM file in my Downloads folder.
```

```
Help me start my family tree. I only know my grandparents' names.
```

Claude finds the instructions by itself. You do not need to choose or paste a prompt.

If you use Claude Code in a terminal, you can install the toolkit once and use it from any folder:

```
/plugin marketplace add mattprusak/autoresearch-genealogy
/plugin install genealogy@autoresearch-genealogy
```

Then type `/genealogy:family-history` and say what you want.

## Way 2: Another AI helper

Codex, Gemini, Cursor and similar tools can read the same files.

1. Download and unzip the toolkit as above, and open the folder in your tool.
2. Type:

```
Read .claude/skills/family-history/SKILL.md and follow it. Help me start my family tree.
```

If your AI is only a chat page and cannot open files, open one file from [prompts](../prompts/README.md), replace the words in `[BRACKETS]`, and paste the whole text into the chat. Remove living people first. You then copy the results back into your notes yourself.

## Way 3: No AI at all

Three tools work without AI and without the internet. They read your tree and never change it. You need [Python](https://www.python.org/downloads/) 3.9 or newer.

1. Export your tree as a GEDCOM file. Ancestry, MyHeritage, Gramps, RootsMagic and most other programs can do this.
2. Open a terminal in the toolkit folder. On Windows, type `py` instead of `python3`.

```
python3 scripts/family_tree.py check my-tree.ged
python3 scripts/family_tree.py questions my-tree.ged --out questions.md
python3 scripts/family_tree.py page my-tree.ged --out family-page.html
```

Try them on the invented family first: use `fixtures/example-family.ged`.

How `check` grades each step from a child to a parent:

- **Strong**: a source with the top quality rating (3 of 3), or a link that your program marks as proven.
- **Moderate**: a source with no rating or a rating of 2.
- **Speculative**: a source rated 0 or 1, or a source that is only another family tree.
- **Unsourced**: no source at all.
- **Known**: you and your parents, when the file has no source for you. Most programs leave out the records of living people.

If nearly everything comes out as unsourced, look at the export settings. Many programs leave the sources out unless you ask for them. In a vault, the grades come from the `Parent Links` table in each person's note.

## What About `/autoresearch`?

Older versions of these pages told you to type `/autoresearch`. That is not a built in command. It comes from an add on that some people install. You do not need it. "Autoresearch" is the name of the method: the AI does one round, checks its own work, writes down what changed, and starts the next round.

To let Claude Code work for longer without you, use its built in `/goal` with a finish line that can be checked:

```
/goal Follow prompts/15-weakest-link-audit.md on my Genealogy folder until the first weak step is settled or eight rounds are done
```

## Which Files Do I Fill In?

Only two at first, in your own copy of the `vault-template` folder:

- `Family_Tree.md`: what you already know, starting with yourself.
- `Data_Inventory.md`: which papers, photographs and files you have, and where they are.

The AI fills in the rest, and you review it.

## What It Costs And What It Cannot Do

- The toolkit is free. Your AI plan is not part of it. Long searches use a lot of it.
- Some archives charge money or need an account. The AI must stop there and tell you. You decide.
- The AI can be wrong. Open the records yourself before you believe a new ancestor. Use the [review cards](../review-cards/01-tree-expansion.md).

## Need Help?

Open a [question on GitHub](https://github.com/mattprusak/autoresearch-genealogy/issues/new/choose). Never put names, dates or documents of your family into a public issue. Nobody here researches families on request.
