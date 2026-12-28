---
type: archive-guide
title: "USA: Newspapers, Directories and Fire Insurance Maps"
last_verified: 2026-12-28
access_checked: manual
tags: [genealogy, archives]
---

# USA: Newspapers, Directories and Fire Insurance Maps

Newspapers report what registers leave out: where someone moved from, who visited, how they died, what they did for a living. Directories place a household at an address in the years between censuses. Fire insurance maps show the building at that address.

The labels **Checked** and **Unchecked** are explained in the [archive guide index](README.md#checked-and-unchecked-tips).

## Newspapers

### Chronicling America (Library of Congress)
- **URL**: https://www.loc.gov/collections/chronicling-america/
- **Coverage**: Selected newspaper pages published through 1963, from all 50 states, the District of Columbia, Puerto Rico and the US Virgin Islands (Checked 2026-12-28: https://guides.loc.gov/chronicling-america/about-the-collection)
- **It is a selection.** Each state partner picks about 100,000 pages for an award. Many towns and years have no paper here, so an empty result usually says nothing about the person. (Checked 2026-12-28, same page)
- **Cost**: Free (Checked 2026-12-28: https://guides.loc.gov/chronicling-america/)
- **Searchable**: Yes, by word. Advanced search can narrow to a state, county or city, or to one newspaper. The normal search looks for issues, so set "Display Level" to Pages to search the text of each page. (Checked 2026-12-28: https://guides.loc.gov/chronicling-america/search-tips)
- **The text was read by machine and is not corrected.** (Checked 2026-12-28, same page) A surname in small or broken type may not be found at all.
- **AI accessibility**: AI-searchable. See "Using the Library of Congress site politely" below.

### Directory of US Newspapers in American Libraries
- **URL**: https://www.loc.gov/collections/directory-of-us-newspapers-in-american-libraries/
- **Coverage**: An index of newspapers published in the United States since 1690. It tells you which papers existed for a place and time. (Checked 2026-12-28: https://guides.loc.gov/chronicling-america/)
- **Cost**: Free
- **Use**: Start here. It lists titles, including papers that were never digitized. It does not search their pages.
- **AI accessibility**: AI-searchable

### American Stories (Harvard)
- **URL**: https://huggingface.co/datasets/dell-research-harvard/AmericanStories
- **Coverage**: Article text taken from nearly 20 million Chronicling America scans, 1774 to 1963, in one file per year (Checked 2026-12-28)
- **Cost**: Free, CC BY 4.0 licence (Checked 2026-12-28)
- **Size**: 340 GB in all (Checked 2026-12-28). Check the size of a single year before you download it.
- **Use**: A second machine reading of the same scans, split into articles. A name the Library's text missed may be readable here. It is the same newspaper, so a match in both is **one record**, not two.
- **AI accessibility**: AI-readable after download

### State newspaper sites
- **URL**: https://www.loc.gov/ndnp/awards/index.html
- **Use**: The page names the partner institution in each state (Checked 2026-12-28).
- **Unchecked**: Many partners run their own newspaper site, often with titles that are not in Chronicling America. Look for it from the partner's page.

### Subscription newspaper sites
Newspapers.com, GenealogyBank and NewspaperArchive hold different titles. Look at each site's title list for the town before paying. A public library card may give free access.

Newspapers.com asks AI tools to stay out, including assistants that act for a person (`robots.txt`, checked 2026-12-28). Let the AI prepare the list, and open the pages yourself. See [Archive Manners](../reference/archive-manners.md).

## Directories

### Telephone directories (Library of Congress)
- **URL**: https://www.loc.gov/collections/united-states-telephone-directory-collection/
- **Bulk copy**: https://data.labs.loc.gov/telephone/
- **Coverage**: 1891 to 1988, for **these places only**: Alabama, Alaska, Arizona, Arkansas, California, Colorado, Connecticut, Delaware, the District of Columbia, Florida, Georgia, Hawaii, Iowa, Maryland, Pennsylvania and the city of Chicago. Some pages are missing. (Checked 2026-12-28, bulk copy page)
- **Cost**: Free to view online
- **Searchable**: Mostly by browsing. The bulk copy has machine text for only 486 files out of about 3,500 reels. (Checked 2026-12-28)
- **Privacy**: The later volumes list people who may be living. Do not copy their numbers or addresses into notes.
- **AI accessibility**: Browser-only for page images

### City directories
- **The Library of Congress has scanned some city directories.** Look for the place in https://www.loc.gov/collections/united-states-local-history-collection/ first. The file at https://data.labs.loc.gov/directories/ is a list of the volumes it holds, not the pages. (Checked 2026-12-28: https://guides.loc.gov/united-states-city-telephone-directories/city-directories)
- **Where to look**: the city's public library or historical society, the Internet Archive (https://archive.org/), then the collections on Ancestry, MyHeritage and FamilySearch.
- **Read forward and back**: note the first and last year a name appears. **Unchecked**: many directories mark a widow with her late husband's name, and some report a death or a move in the next year's volume.

## Maps

### Sanborn fire insurance maps (Library of Congress)
- **URL**: https://www.loc.gov/collections/sanborn-maps/
- **Coverage**: Most sheets date from 1880 to 1960. All those in the public domain are online, except some sheets from 1923 to 1930. (Checked 2026-12-28: https://guides.loc.gov/fire-insurance-maps/sanborn-searching)
- **Cost**: Free
- **What they show**: Street names and widths, property lines, what each building was used for, and **house and block numbers** (Checked 2026-12-28: https://guides.loc.gov/fire-insurance-maps/sanborn)
- **Use**: Take an address from a census, directory or certificate and find the building. The guide does not say that residents are named, so do not expect to search for a person.
- **AI accessibility**: Browser-only for the maps. The scans are also open files: https://loc-sanborn-maps.s3.us-west-2.amazonaws.com/ (Checked 2026-12-28, listing opened)

## Using the Library of Congress Site Politely

- **No key or account is needed** for its data service. (Checked 2026-12-28: https://www.loc.gov/apis/json-and-yaml/)
- **Wait 5 seconds between pages.** The site's `robots.txt` asks for it. (Checked 2026-12-28)
- **Limit**: 20 requests a minute. Going over it blocks you for an hour. (Checked 2026-12-28: https://www.loc.gov/apis/json-and-yaml/working-within-limits/)
- **Go slower than the limit.** When the site is busy it lowers the limits and may show a human check. (Checked 2026-12-28, same page)
- **Some pages refuse automated readers.** On 2026-12-28 one plain data request worked, while three "About this collection" pages refused an automated reader. If a page refuses, stop. Do not work around it. Open it in an ordinary browser.
- **A refused page is never a negative.**

## Search Strategy

1. Fix the place and the years from a census, certificate or directory.
2. List the papers published there, using the Directory of US Newspapers.
3. Find out which of those papers are digitized, and on which site.
4. Search the surname alone within the place and years. Then try the address, the spouse, the employer and the church.
5. Try spellings a machine might produce: `rn` for `m`, `c` for `e`, `li` for `h`, and a word split across two lines.
6. For a death, browse the issues for the week after it. Small type is where machine reading fails most.
7. Open the page image and read the article. Record the paper, date, page and column.

## What Counts as Evidence

- **A search snippet is a lead.** Cite the article only after reading the page image.
- **Run a control search before logging a negative.** Find a name you know is in that paper and year with the same form. If you cannot, log the search as untested.
- **Reprints are one source.** The same notice in three papers is one report.
- **An obituary is close to the death, not the birth.** Treat its ages, birthplaces and parents as the family's account.
- **Survivors may be living.** Do not copy their details into anything you share.
