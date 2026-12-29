# Changelog

## 2026-12-28

Four new guides, a file for other family tree programs, and the family page in Russian.

### Added
- `scripts/family_tree.py gedcom` and the `gedcom-export` skill from Anton (@R-Zer0): save your tree as a GEDCOM 5.5.1 file for MyHeritage, Ancestry, FamilySearch, Geni and other programs. By default living people appear only as "Living", and jobs, sources and notes stay out. `--transliterate` adds Latin spellings of Cyrillic names.
- `--lang ru` for the family page and the interview questions, also from Anton (@R-Zer0).
- `archives/romania.md` from Eyal Itskovits: which region a village belonged to, what is online by county, Jewish records, Bukovina and Bessarabia, and the calendar change.
- `archives/brazil.md` from Fred Estante: districts and registry offices, late birth registrations of the 1930s, marriage files, immigrant databases by state, records of enslaved people, and naming.
- `archives/upper-rhine.md` from Christian Schwendemann: how to follow a family across the borders between Basel, southern Baden and Alsace.
- `archives/usa-newspapers.md` from Dominic Delmolino: newspapers, city and telephone directories, and fire insurance maps.
- From Dominic Delmolino: more databases for Poland, Belarus and Ukraine, Italian draft lists, and why Jewish children in Galicia are often recorded under the mother's surname.

### Changed
- `archives/austria.md`, rewritten by Christian Schwendemann: choose the record first, then find out who kept the register. Burgenland is new, and there is more on Vienna and on newspapers. The guides for France, Germany and Switzerland have more on the Upper Rhine.
- `archives/italy.md`, corrected by Dominic Delmolino: civil registration began in 1809 on the southern mainland and in 1820 in Sicily, with separate dates for the northern states.
- `archives/usa-vital-records.md`, corrected by Dominic Delmolino: the years covered by New York City death certificates.
- `scripts/validate-repo` checks only files that belong to the repository, and `scripts/privacy-audit-repo` also finds text typed in during a merge. A fork can leave out the original project's branches with `--skip-remote upstream`. Both changes are from Dominic Delmolino.

### Fixed
- The family page could show a living person's name when a place held it as "Example, Robin" or "Robin Lee, Example". It now leaves such a place out.
- The family page took a birth year such as "199?" for the year 199 and showed that person as if they had died. It now treats them as living.
- An empty parent row could be linked to a note named "???". It now stays empty.

## 2026-12-25

### Added
- `archives/switzerland.md` from Tim Rüdiger: the place of citizenship, free church book scans by canton, Zurich marriages before 1800, emigrant lists, and calendar changes by region.

## 2026-12-24

The Christmas update: know which ancestors you can trust, and ask your family while you are together.

### Added
- `scripts/family_tree.py` with three offline tools for GEDCOM files and vaults. `check` shows where the proof stops and which step to fix first. `questions` makes questions for relatives. `page` makes a family page. Living people and everything they share with others stay off it, and so do notes, jobs and the titles of sources unless you ask for them.
- `family-history` skill, so that you can say what you want in normal words. Also available as a Claude Code plugin.
- `guides/how-to-run.md` and a Russian start page, `START_HERE.ru.md`.
- Family Gathering Pack with a 15 minute version.
- Prompts and review cards `15-weakest-link-audit`, `16-same-name-separation`, `17-blind-record-check`, `18-sibling-sweep`, `19-family-stories-intake` and `20-life-story`.
- Workflow `research-waves` for several AI helpers at once, and `reference/lessons-from-the-field.md`.
- `reference/archive-manners.md` with the rules that archives set for AI tools, and `Lookup_Queue.md` for everything a person has to open, visit or pay for.
- `Parent Links` table in the person template: a tier for each step instead of one for the whole person.
- `fixtures/example-family.ged`, an invented family, and tests for the tools.
- From Dominic Delmolino: prompt `14-military-records-sweep`, workflows `source-citation-trace` and `onomastic-origins`, `reference/research-techniques.md`, New York City vital records, optional identity fields in the person template, a validation step for OCR, and better versions of prompts 01 and 11.
- From Omar Sarhan: corrected UK and Ireland archive guides, more reliable prompt checks, and a shard list reader that skips example tables inside code blocks.

### Changed
- New README and shorter first steps.
- The pages no longer tell you to type `/autoresearch`, which is not a built in command.
- The Find a Grave prompt and the guides for Norway, Sweden and Poland follow what those sites ask of AI tools. The US census guide covers the free 1950 census site.
- Prices, dates and links in the newest archive pages were checked against the archives' own sites, and about 30 entries were corrected. Examples: castlegarden.org works again, the search for Buenos Aires arrivals has moved, and the casualty files at the US National Archives are not lists of everybody who served.
- Every link in the guides was tested, and the dead ones now point to the current pages.
- The letter template asks for the price first and names what was already checked.
- The open questions template has a status for each question, and the transcription template has a table for family stories.
- Automatic validation also runs the tests for the tools.

## 2026-06-18

Image-only archive support.

### Added
- Prompt `13-image-archive-deep-dive` for exhausting scanned, unindexed record collections by browsing page images, reading entries, and saving cropped evidence images.
- Review card `13-image-archive-deep-dive` covering image citations, crop discipline, and illegible-scan failure modes.
- Workflow `image-archive-navigation` documenting collection triage with contact sheets, image-ID range scanning, full-size reading, and the crop-and-check evidence step.
- `evidence_crop` field and an Evidence Image section in the transcription template for record row crops.

### Changed
- `scripts/validate-repo` now expects 13 numbered prompts and review cards.
- README and prompt picker route the new image-archive prompt; `register` added to the transcription `document_type` options.

## 2026-05-19

Initial sanitized public release.

### Added
- Explicit `Inputs To Replace` sections for all numbered prompts.
- Living-person privacy guardrails for first-run genealogy workflows.
- Canonical vault file manifest and prompt path consistency rules.
- Split evidence schema: `evidence_tier` for claim quality and `profile_status` for file completeness.
- `scripts/validate-repo` plus GitHub Actions validation.
- `scripts/privacy-audit-repo` for local denylist scans across current `HEAD` and reachable Git history.
- Contribution guidance, including an optional local anonymization denylist.
- Archive guide `last_verified` metadata.
- Synthetic `fixtures/minimal-vault/` and `fixtures/golden-runs/01-tree-expansion.md` for safe prompt behavior review.
- Build scope for a markdown-first nontechnical usability layer under `spec/normie-usability/`.
- `START_HERE.md` beginner router for names, documents, DNA results, existing trees, AI findings, and sharing.
- Prompt picker, five prompt bundles, six checklists, and twelve human review cards.
- First-run walkthrough using only synthetic fixture data.
- Plain-language evidence guides for source grades, clues, AI failure modes, and proof.
- No-Obsidian setup guide for normal folders and markdown editors.
- Privacy Mode guide for redaction, GEDCOM sharing, public repo safety, and local privacy audits.
- Download-first setup guide for users who do not use Git.
- Public privacy pattern checks in `scripts/validate-repo`.

### Changed
- Public examples now use fictional names, locations, and percentages.
- GEDCOM and naming examples now use generic sample places and surnames.
- `scripts/validate-repo` now checks review-card coverage and required beginner usability files.
- `scripts/privacy-audit-repo` now writes reports outside the repo by default and redacts matched denylist terms with fingerprints.
- First-run docs now route users through privacy, source inventory, and verification before source-backed tree expansion.
- Tree expansion now optimizes source-backed relationship classification instead of raw ancestor count.
- GEDCOM and DNA prompts now include stricter living-person, relationship-structure, raw DNA, and consent guardrails.

### Notes
- The fixture data is synthetic and should not be treated as genealogical evidence.
