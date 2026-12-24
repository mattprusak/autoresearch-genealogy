# Lessons From The Field

What went wrong, what worked, and what we do now. These come from long research runs on one real family, first by hand with one AI session and later with several AI helpers at once. Names, places and records are left out on purpose.

## One Run In Numbers

In December 2026 the tree behind this toolkit grew from 64 direct ancestors to more than 400 in three days. The growth was not the useful part. The useful part was the check that came after it:

- About five out of six ancestors were connected by steps that were all marked strong. The others stood behind at least one weaker step.
- The proof stopped in 38 places. One of them alone had 13 people behind it. Most had one or two. That is the order in which to work.
- 84 strong steps were drawn by lot and read again by readers who did not know the expected answer. No reader found a different parent. One step was marked lower, and several names and dates were corrected.

A sample without a wrong parent does not prove the rest. It does show that a check by lot is possible, and that it finds mistakes in the steps nobody doubted.

## About Proof

**The step matters, not the person.** For a long time each person had one grade. That hid the real question: how do we know that this child belongs to this parent? Now each step has its own grade. See [Confidence Tiers](confidence-tiers.md).

**Sort the doubts by size.** A list of forty open questions does not say where to start. Counting the people behind each weak step does. Use `python3 scripts/family_tree.py check TREE` and [15 Weakest Link Audit](../prompts/15-weakest-link-audit.md).

**The nearest mistake is the most expensive one.** Before going back another century, check the last four generations again. That includes the facts the family gave you.

**A well documented stranger is still a stranger.** The better the papers of a possible ancestor, the easier it is to forget that nothing connects them to you.

**No kind of record wins automatically.** A certificate can be wrong about something the informant did not know. A newspaper can be right about it. Ask who gave the information, and how they knew.

**Making two files agree can spread the mistake.** When two notes differ, do not copy one over the other. Go back to the record.

**A citation is a claim too.** One old county history was cited in more than a dozen files. The book never mentions the family. Open the page and find the sentence.

**Check the mother against the wedding.** In two families the children had been given to a wife whom the father married years after they were born. One of these mistakes replaced a whole branch.

## About Reading Records

**An index is a signpost.** It says where to look. It misreads names, swaps the informant with the dead person, and turns the date of publication into the date of death. Open the image.

**A link that opens can show the wrong page.** Check that the name, the place and the year are on the image itself.

**Read names one line at a time, enlarged.** When an AI reads a whole page at once, it can invent people who are not there. Read the page, then read each name again on its own.

**Test one reading against the rest of the entry.** Age, birth date, weekday, order on the page and the names of witnesses must fit together.

**Look at what you saved.** Some scans were blurred, cut off at the last line or one page away from the right one. The files opened without an error.

**Ask what a date marks.** More than twelve dates in the tree were real dates of something else: a burial, a baptism, a day of publication, an entry number.

**A place on a record may be only the place of the office.** The county of registration is not always the county of birth.

**Read both people before you accept a match.** Two people with the same name, one missing detail, and a hopeful researcher make one false ancestor. See [16 Same Name Separation](../prompts/16-same-name-separation.md).

## About Working With AI

**A fresh reader finds what the author cannot.** The session that built the tree will defend it. Give the picture to a new session with a neutral question. See [17 Blind Record Check](../prompts/17-blind-record-check.md).

**Many may read, one may write.** Several helpers can search at the same time. If several of them edit the tree, you get two versions of the same person. See [Research Waves](../workflows/research-waves.md).

**Save after every record.** Long sessions are cut off without warning. A helper that keeps its results in its head loses them.

**A rule in a document is not a check.** "Never use an online tree as proof" helps only if something looks at every step. A small program does not forget to look.

**Say what was not found.** Write down the exact words, the years and the gaps in the collection. "Nothing found" without them means that somebody will do the search again.

**An empty list may only be a short list.** No open questions can mean that the work is finished. More often it means that nobody wrote down the next question.

**Make a copy before a large change.** Renaming, merging and "cleaning up" break links in places you do not look at.

**A blocked page is not a negative result.** "Not searched" and "not found" are different answers. Mixing them up closes a door that was never tried.

**Give the person one list.** Everything that needs an account, a visit or money goes into `Lookup_Queue.md`, with the exact reference and what it would prove. One evening with that list settled dozens of questions.

**End each round with a story.** After a long search nobody wants to read a table. Say what was the best thing you found, and then what comes next: free, ten minutes of your time, or paid.

**Respect the archives.** Some of them do not allow AI tools. The AI makes the list, and the person opens the pages. See [Archive Manners](archive-manners.md).

## About Dead Ends

**Look at home first.** Hundreds of family papers and photographs lay unread in local folders while the AI searched the internet for facts that were already there. Reading the originals again also corrected mistakes in the family's typed notes.

**Go sideways.** The parents of your ancestor are often named in the papers of a brother or a sister. See [18 Sibling Sweep](../prompts/18-sibling-sweep.md).

**Look across the border.** Families seemed to vanish because a border had moved, a chapel had become a parish, or the register used another language. A marriage was found on the other side of a border after six parishes on this side had nothing.

**When births and marriages stop, read about money.** Estates, land sales by heirs, court books and pension files carried three lines back by three to four generations.

**Some doors open only with a letter.** Many registers are not online. When two rounds of searching bring nothing new, write a short letter that asks for one record. Use `templates/draft-letter.md`.

**The origin of a surname does not say where your family is from.** It says where the name is found. The same is true for a coat of arms.

**Famous ancestors need more proof, not less.** Everybody wants that step to be true, so copied trees repeat it.

## About People

**Relatives first, archives second.** A register will wait. See the [Family Gathering Pack](../guides/bundles/family-gathering-pack.md).

**Ask how they know.** "I saw it" and "my aunt always said so" are different kinds of evidence. Write down which one it was.

**Do not lead the witness.** If you say what you expect, you will hear it back.

**Some findings hurt.** An unknown child, another father, a crime, a family that owned people or was owned. Keep the full story in the private archive. An AI must not leave it out in silence. Tell the people concerned in private, and decide together what the shared copy says.

**Protect the living.** Leave them out of searches and out of everything you share. The `page` command does this by itself. Check anyway.
