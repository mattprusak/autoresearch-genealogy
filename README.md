# autoresearch-genealogy

A free toolkit for finding your ancestors with AI, and for knowing which of them you can trust.

You open this folder in an AI tool such as Claude Code and say "Help me start my family tree". It contains the research instructions, the checks, the archive guides and the templates.

The three offline tools below keep your data on your computer. An AI helper sends what it reads to the company that runs it, so take out living people first. [Privacy Mode](guides/privacy-mode.md) shows how.

This is a toolkit, not a research service. Nobody here builds family trees on request.

По-русски: [Как это запустить](START_HERE.ru.md)

![A family page made from the invented example family: ancestors from left to right, with solid lines where a step is proved and dashed lines where it is not](assets/family-page.png)

## Start

| You use | Do this |
|---|---|
| Claude desktop app | [Download the ZIP](https://github.com/mattprusak/autoresearch-genealogy/archive/refs/heads/main.zip) and unzip it. Open the folder on the **Code** tab and type "Help me start my family tree" |
| Claude Code in a terminal | `/plugin marketplace add mattprusak/autoresearch-genealogy`, then `/plugin install genealogy@autoresearch-genealogy`, then `/genealogy:family-history` |
| Codex, Gemini, Cursor or another AI | Open the folder and type "Read .claude/skills/family-history/SKILL.md and follow it. Help me start my family tree." |
| No AI | [Download the ZIP](https://github.com/mattprusak/autoresearch-genealogy/archive/refs/heads/main.zip) and run the three tools below on a GEDCOM file from Ancestry, MyHeritage, Gramps or another program. [Every step](guides/how-to-run.md#way-3-no-ai-at-all) |

[How To Run This](guides/how-to-run.md) explains each way step by step. [START_HERE.md](START_HERE.md) shows where to begin with names, documents, DNA results, or a tree you already have.

## Where Does The Proof Stop?

An ancestor can have perfect papers and still not be yours. What connects you is each step from a child to a parent, and one weak step makes everybody behind it uncertain.

So the toolkit grades every step, counts how many people stand behind each weak one, and tells you which to fix first. Three small tools do this without AI and without the internet. They read your tree and never change it. You need [Python](https://www.python.org/downloads/) 3.9 or newer.

```
python3 scripts/family_tree.py check     my-tree.ged
python3 scripts/family_tree.py questions my-tree.ged --out questions.md
python3 scripts/family_tree.py page      my-tree.ged --out family-page.html
```

- **check** shows how much of the tree is proved, the weak step that matters most, impossible dates, possible mix-ups, and what to remove before you share the file.
- **questions** makes a page of questions for your relatives from the gaps in your tree.
- **page** makes one web page for the whole family. It works offline. It shows names, dates, places and how sure each step is. Living people are left out. Notes, jobs and the titles of sources stay off unless you ask for them. Read it yourself before you share it.

Try them on the invented family in `fixtures/example-family.ged`, or on the notes in `fixtures/example-vault/`.

## Seeing Your Family Soon?

Do that first. Archives will still be there next year. The [Family Gathering Pack](guides/bundles/family-gathering-pack.md) has a 15 minute version: one relative, one old photograph, one question.

## What's Included

### Guides (`guides/`)

- [How To Run This](guides/how-to-run.md), [Download And Start](guides/download-and-start.md) and [No-Obsidian Setup](guides/no-obsidian-setup.md)
- [Prompt Picker](guides/prompt-picker.md), when you do not know what to run
- [Privacy Mode](guides/privacy-mode.md), before you use a public AI tool or share an export
- Packs that put prompts into a safe order: [Beginner](guides/bundles/beginner-pack.md), [Family Gathering](guides/bundles/family-gathering-pack.md), [Document](guides/bundles/document-pack.md), [DNA](guides/bundles/dna-pack.md), [Verification](guides/bundles/verification-pack.md), [Advanced](guides/bundles/advanced-pack.md)
- Plain language pages about [source grades](guides/plain-language/source-grades.md), [evidence versus clues](guides/plain-language/evidence-vs-clues.md), [why AI can be wrong](guides/plain-language/why-ai-can-be-wrong.md) and [what counts as proof](guides/plain-language/what-counts-as-proof.md)
- Printable checklists for the [first week](checklists/first-week-checklist.md), [scanning documents](checklists/scan-your-documents.md), [interviewing relatives](checklists/interview-a-relative.md), [verifying AI findings](checklists/verify-an-ai-finding.md), [adding ancestors](checklists/before-you-add-an-ancestor.md) and [sharing safely](checklists/share-safely.md)
- A [First Run Walkthrough](walkthroughs/first-run.md) with invented data

### Prompts (`prompts/`)

20 autoresearch prompts. Each one has a goal, something to measure, a check, limits and a protocol. The AI does one round, checks its own work, writes down what changed and starts the next round. Every prompt has a [review card](prompts/README.md#human-review-cards) for you.

| Prompt | Purpose |
|---|---|
| 01-tree-expansion | Review source-backed candidate relationships for deceased ancestors |
| 02-cross-reference-audit | Find and fix discrepancies between your tree and source documents |
| 03-findagrave-sweep | Locate Find a Grave memorials for every deceased ancestor |
| 04-gedcom-completeness | Ensure your GEDCOM file matches your vault data |
| 05-source-citation-audit | Verify every person file cites at least two independent sources |
| 06-unresolved-persons | Identify and resolve unnamed people mentioned in your documents |
| 07-timeline-gap-analysis | Find life events where records should exist but have not been found |
| 08-open-question-resolution | Systematically attack every open research question |
| 09-bygdebok-extraction | Extract data from digitized local history books (any country) |
| 10-colonial-records-search | Search for colonial American ancestors in pre-1800 records |
| 11-immigration-search | Locate passenger manifests and naturalization records |
| 12-dna-chromosome-analysis | Analyze per-chromosome ancestry data to map genetic segments |
| 13-image-archive-deep-dive | Browse image-only archives, read entries, and save cropped evidence images |
| 14-military-records-sweep | Add service citations from the US National Archives for American ancestors |
| 15-weakest-link-audit | Settle the uncertain step that the most ancestors depend on |
| 16-same-name-separation | Decide whether one name is one person or two |
| 17-blind-record-check | Let a fresh reader test your best records without knowing the answer |
| 18-sibling-sweep | Break a dead end with the records of brothers and sisters |
| 19-family-stories-intake | Turn a family conversation into clues that can be checked |
| 20-life-story | Write two pages about one ancestor that the family will want to read, with a record behind every fact |

### Archive Guides (`archives/`)

30 country and region-specific guides covering where to find records, what is free vs paid, and what AI tools can access directly vs what requires a browser.

**Europe**: Ireland, England/Wales, Scotland, France, Italy, Spain/Portugal, Germany, Netherlands, Austria, Switzerland, Hungary, Romania, Norway, Sweden, Poland, Belarus, Russia/Ukraine

**Americas**: USA (colonial, immigration, census, vital records, newspapers, military), African American, Canada, Brazil, Mexico/Latin America

**Oceania**: Australia/New Zealand

**Cross-national**: Jewish genealogy

### Vault Template (`vault-template/`)

20 files: a folder of plain markdown notes for your research. It works in Obsidian and in any text editor.

- **Core files**: Family tree, research log, open questions, data inventory, timeline, genetic profile, chromosome painting, witness network, unresolved persons, research strategy, lookup queue
- **Templates**: Person, transcription, certificate, postcard, region, surname, hypothesis, draft letter

### Workflows (`workflows/`)

11 step-by-step guides: getting started, OCR pipeline, image archive navigation, new ancestor intake, document triage, oral history protocol, discrepancy resolution, phase planning, [source citation trace](workflows/source-citation-trace.md), [onomastic origins](workflows/onomastic-origins.md), and [research waves](workflows/research-waves.md) for several AI helpers at once.

### Reference Guides (`reference/`)

14 methodology documents: [lessons from the field](reference/lessons-from-the-field.md), [archive manners](reference/archive-manners.md), confidence tiers, source hierarchy, vault file manifest, DNA interpretation guardrails, naming conventions (patronymics, farm names, przydomki), GEDCOM format guide, common pitfalls, glossary, AI capabilities assessment, GitHub triage lane, [research techniques](reference/research-techniques.md) and tool pipelines, and the case for autoresearch in genealogy.

### Examples (`examples/`)

5 anonymized worked examples: tree expansion session, cross-reference audit, DNA-to-genealogy mapping, name resolution, colonial deep dive.

## Where This Comes From

These methods come from real research on one family. In December 2026 that tree grew from 64 direct ancestors to more than 400 in three days, with several AI helpers working at once. The check that came afterwards was worth more than the growth. [Lessons From The Field](reference/lessons-from-the-field.md) says what went wrong, what worked and what changed here because of it.

The method follows Andrej Karpathy's autoresearch idea: a loop with a goal, in which the AI changes something, checks it, keeps or discards it, and repeats. Genealogy has no compiler, so the checks are other records, a fresh reader, and the tools above.

- **Clues are not proof.** Online trees, hints and family stories tell you where to look.
- **Say how sure you are.** Every step is `strong_signal`, `moderate_signal`, `speculative` or `unsourced`.
- **Write down what you did not find.** It saves the next search.
- **Protect the living.** They stay out of searches and out of what you share.
- **You decide.** The AI does not sign in, pay, send or publish for you.

## Thanks

- [Dominic Delmolino](https://github.com/ddelmoli) wrote the military sweep, the citation tracing and name origin workflows, the research techniques, and better versions of several prompts. [His fork](https://github.com/ddelmoli/autoresearch-genealogy) goes much further and is the place to go for large trees.
- [Omar Sarhan](https://github.com/OmarSarhan) corrected the UK and Ireland guides and made the prompt checks more reliable.
- [Tim Rüdiger](https://github.com/ruedtim) wrote the Switzerland guide.
- [Anton](https://github.com/R-Zer0) made the GEDCOM export and the Russian version of the family page and the interview questions.
- [Christian Schwendemann](https://github.com/JustSchwendi) rewrote the Austria guide and wrote the one for the Upper Rhine.
- [Eyal Itskovits](https://github.com/itskov) wrote the Romania guide.
- [Fred Estante](https://github.com/fredestante) wrote the Brazil guide.
- [Steve Ruiz](https://gist.github.com/steveruizok/9741dbc3726334adbc037f7316aa1914) shared a genealogy skill that the December research used. It is separate from this toolkit and worth reading.

## Contributing

Contributions are welcome: prompts, workflows, and archive guides that worked for you. Use invented names in every example, and never real family data. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. See `LICENSE`.
