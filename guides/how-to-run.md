# How To Run This

This is a toolkit, not an app and not a research service. It is a folder of instructions and small tools. You bring your family facts, and an AI helper on your own computer follows the instructions.

По-русски: [Как это запустить](../START_HERE.ru.md)

Pick one of the three ways.

**What leaves your computer:** nothing in Way 3. In Ways 1 and 2 the files stay with you, but everything the AI reads goes to the company that runs it. Before you start, export your tree without living people, or follow [Privacy Mode](privacy-mode.md).

## Way 1: Claude Code (easiest)

You need a Claude plan that includes Claude Code. The desktop app needs no terminal.

1. Download this toolkit: on the GitHub page select **Code**, then **Download ZIP**, and unzip it.
2. Open the Claude desktop app and select the **Code** tab.
3. Choose **Open folder** and pick the unzipped folder. It is called `autoresearch-genealogy-main`.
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

These offline tools work without AI and without the internet. They read your tree and never change it.

1. Download and unzip the toolkit as in Way 1.
2. Install [Python](https://www.python.org/downloads/) 3.9 or newer, if you do not have it.
3. Export your tree as a GEDCOM file. Ancestry, MyHeritage, Gramps, RootsMagic and most other programs can do this. The name of the file ends in `.ged`. Put a copy into the toolkit folder and name it `my-tree.ged`.
4. Open a terminal in the toolkit folder.
   - On a Mac: press Command and Space, type `Terminal` and press Enter. In the window that opens, type `cd` and a space, drag the toolkit folder onto the window, and press Enter.
   - On Windows: open the toolkit folder, type `cmd` into the address bar at the top, and press Enter.
5. Type one of these lines and press Enter. On Windows, type `py` instead of `python3`.

```
python3 scripts/family_tree.py check my-tree.ged
python3 scripts/family_tree.py questions my-tree.ged --out questions.md
python3 scripts/family_tree.py page my-tree.ged --out family-page.html
python3 scripts/family_tree.py sample fixtures/example-family.ged --seed 42 --size 20 --out organizer.txt --blind-out reader.md
```

`check` prints its answer in the terminal. `questions` and `page` save a file in the toolkit folder. `sample` scans the whole tree for non-living `strong_signal` parent links with a non-placeholder citation attached, records the seed, pool counts and full candidate list, and never edits your tree. Without `--available` it makes a preliminary draw only, because a citation does not prove that a document image exists. Do not drop missing images after drawing: confirm which candidates have readable scans first, save them as a JSON list of `child_id` and `parent_id` pairs (or edit `candidates` in a saved organizer JSON), and re-draw with `--available confirmed.json`. With `--blind-out` it also saves a neutral reader packet containing only test IDs (`test-01`, `test-02`, and so on) with no expected names, dates, relationships or source titles. Do not share the organizer output with the blind reader. Drawing a sample prepares a Blind Record Check rather than performing an audit. Open `questions.md` with TextEdit or Notepad, and `family-page.html` with a double click. To see how the tools work before you use your own tree, type `fixtures/example-family.ged` instead of `my-tree.ged`. That family is invented.

If the name of your file has spaces, put quotes around it: `"My Family Tree.ged"`. The tools never write over a file that may hold your notes. If `questions.md` is already there, choose another name after `--out`.

How `check` grades each step from a child to a parent:

- **Strong**: a source with the top quality rating (3 of 3) on the child's birth or on the link to the parents, or a link that your program marks as proven.
- **Moderate**: a source with no rating or a rating of 2, or a source for the family as a whole. A marriage entry may not name the child.
- **Speculative**: a source rated 0 or 1, or a source that is only another family tree.
- **Unsourced**: no source at all. A birth record counts only for the birth parents. For adoptive, foster and step parents, attach the source to that family link.
- **Known**: a step from you or your parents while they may be living, when the file does not prove it. Most programs leave out the records of living people. `check` counts these apart and does not call them proved.

Many programs, Ancestry among them, never rate a source. In such a file `check` cannot say what is proved. It counts the steps that have a source, and says so. Then open the sources one by one and check that each one names both the child and the parent.

If nearly everything comes out as unsourced, look at the export settings. Many programs leave the sources out unless you ask for them. In a vault, the grades come from the `Parent Links` table in each person's note.

Who counts as living: anybody whose death or age the file does not show. A person born at least 110 years ago has died. For people without dates the tools use the dates of their relatives. Everybody else is treated as living and left out of the page and the questions. If somebody on your page is called "Living" but has died, add the death in your family tree program, even without a date, and export again.

What the page shows about people who have died: names, dates, places, relatives and the grade of each step. House numbers are left out. Everything they share with a living person stays off, such as a marriage, an adoption or a census of the whole family.

Free text stays off too: notes, jobs, and the titles of sources. A title like "Letter from my son, 12 Mill Lane" gives away a living person, and no program can recognize every case. The page only says how many sources there are. If you have read all of it and it is fine to share, add `--details`. The tool then still leaves out texts that name a living person from your file. Read the page yourself before you send it to anybody.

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
