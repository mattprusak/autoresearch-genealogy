# Immigration Search

Search for immigration, naturalization, emigration, and passenger records for immigrant ancestors.

> **Sharded trees (optional):** if your `Family_Tree.md` has grown and been split into shard files (listed in its File Index — see `vault-template/Family_Tree.md`), treat every reference to `Family_Tree.md` in this prompt as also covering those shard files: read them all, and route new people to the shard whose Region matches their line. Un-sharded vaults can ignore this note.

## Inputs To Replace

- `[VAULT_PATH]`: path to the genealogy vault folder
- `[ANCESTOR NAME]`: immigrant ancestor's full name and known variants
- `[YEAR RANGE]`: approximate immigration or naturalization date range
- `[STATE]`: state where naturalization may have occurred
- `[CITY/COUNTY]`: city or county where naturalization may have occurred

## Autoresearch Configuration

**Goal**: For every immigrant ancestor in the regional family-tree files (`[VAULT_PATH]/Family_Tree.md` and the shard files in its File Index), locate their immigration record (passenger manifest), emigration record (departure-side index), and/or naturalization record.

**Metric**: Number of immigrant ancestors without an immigration, emigration, or naturalization record

**Direction**: Minimize (lower is better)

**Verify**: Count immigrant ancestors (born outside the US, with "emigrated"/"immigrated" notation) across the family-tree files who lack a citation to a passenger list, departure-side index, or naturalization document.

**Guard**:
- Name spelling on passenger manifests can be extremely different from what the family used in America. Search all plausible variants, including the **original-language / European spelling** (see techniques below).
- Not all immigrants were naturalized. Some remained resident aliens their entire lives.
- Pre-1820 US passenger lists are sparse to nonexistent. New York before Ellis Island: Castle Garden (3 August 1855 to 18 April 1890), then the Barge Office (April 1890 to 31 December 1891). Ellis Island opened on 1 January 1892.
- **A US arrival manifest line can be garbled or never-indexed** (no name/soundex/ship/first-name search reaches it). Confirm the identity from an independent source (departure-side index, naturalization, headstone) FIRST, then go to the manifest IMAGE knowing what to look for.
- **Spouses frequently emigrated separately.** A wife often arrived under her maiden name on a different voyage. Search both surnames and don't assume a couple travelled together.
- **Common immigrant names need disambiguation, not just a name match.** A common immigrant name returns many same-name men. Distinguish by birthplace, census ward / household composition, spouse + children's names, and age→birth-year BEFORE attaching a record, adopting a PID, or merging a profile. (a same-name man with a different birthplace, spouse, or census ward is NOT a merge — post an FS Alert Note instead of merging.)
- **Couples who married in Europe leave no US marriage record** naming their parents. If the index shows no shared certificate number between a groom's certs and a bride's certs, they married pre-immigration — the parents (Gen +1) are then only on European records or a US death/naturalization image.
- **Distinguish free (Claude-drivable) work from operator-gated work** and label each finding accordingly. Index/database SEARCHES are free; downloading record IMAGES, captcha-gated archive searches, and ordering certificates are operator steps. Do not re-propose an operator-gated item as a free next-action.
- **CREATE/edit actions on FamilySearch are operator-gated.** This prompt is discovery + writing findings back to your own tree; pushing anything up to FamilySearch is a separate, human-approved step.

**Iterations**: 10

**Protocol**:

1. **Identify immigrant ancestors**: From each family-tree file, list every person born outside the US (or with "emigrated"/"immigrated" notation). Before searching, **check your research logs and open-questions notes for the name** to see what has already been tried (do not repeat prior negative searches unless using a new source or strategy). For each immigrant, note:
   - Name (all known variants, including original-language and Hebrew/Yiddish spelling)
   - Approximate arrival year or range; approximate emigration year
   - Country/region of origin (as specific as possible: country, region, province, town/shtetl)
   - Port of departure and port of entry (if known); ship name (if known)
   - Final destination in the US; who they were joining

2. **Search arrival (US) passenger manifests** (NY = Ellis Island 1892+; Castle Garden / Barge Office pre-1892):
   a. **Steve Morse One-Step** (stevemorse.org) — the best free front-end. Start from the homepage, because direct form addresses change. The **Gold Form (1892 to 1924)** searches the JewishGen Ellis Island database with phonetic surname, arrival year range, age range, gender, town and companion filters (it uses your own JewishGen sign-in). The **White Form** covers 1892 to 1957. A separate form covers 1820 to 1891.
   b. **Castle Garden and FamilySearch**: https://castlegarden.org/search is online again as a free index (11 million records, 1820 to 1913, no images). Pair it with the FamilySearch collection **`1849782`** ("New York Passenger Lists, 1820-1891") for index entries and manifest images; Ellis Island arrivals from 1892 are a separate FamilySearch collection. Search by name variant, birth year and birthplace. FamilySearch Soundex over-matches (it pulls unrelated names that sound alike).
   c. **Internet Archive, free NARA microfilm page images** (Allen County Public Library upload, collection `vesselpassengercrewnewyork`): **M237 (New York 1820 to 1897)** and **T715 reels 1 to 6517 (New York 1897 to the end of 1940)**, one item per reel. Later T715 reels (1941 to 1957) are not in this collection. The Internet Archive reel number is the NARA roll number, and the item `description` gives the reel's date range. Fetch one page at a time: `curl ".../download/{id}/page/n{LEAF}.jpg?scale=4"`, then downsize or crop it (`sips`/`magick`). It is the same microfilm as FamilySearch, so it has the same folds, tears and cut-off edges.
   d. **NARA passenger data files** (Balch Institute, Center for Immigration Research): bulk text files of passenger records that you can download and search on your own computer. Find them in the National Archives Catalog (https://catalog.archives.gov) by searching for "passenger data files" with Russians, Germans, Italians or Irish Famine. Read the file layout and the code tables in the attached documentation before you parse a country or occupation code. This is a partial set, so an empty result means little.
   e. CEMLA (https://cemla.com/buscador/) for **Buenos Aires arrivals, 1882 to 1960**, for lines whose emigrants went to Argentina and not to the US (the person at the keyboard answers the captcha)
   f. Try name variants: original spelling, phonetic, abbreviated, **maiden name (for women)**, Hebrew/Yiddish given name. If name + phonetic + town searches all fail across BOTH the departure and arrival indexes, the line is genuinely **un-indexed** (a whole voyage / inspection-group can be) → escalate to the manifest IMAGE by ship + date (free on IA, above), not more index searches.

3. **Search departure (emigration) indexes** — these are often far cleaner than the garbled US arrival index:
   a. **Stadsarchief Rotterdam HAL passenger database** (https://stadsarchief.rotterdam.nl/passagierslijsten): the Rotterdam departure side for Holland America Line ships, May 1900 to 1969, free. It is indexed by the person who booked the ticket, not by each family member, and often gives an initial in place of a full given name. Open the scan: it can show the ship, departure date, party size and sometimes a residence or place of origin (*woonplaats*, *herkomst*).
   b. Other emigration records by origin: Hamburg (index and images at Ancestry and FamilySearch partners), Bremen, Antwerp (Red Star Line), Digitalarkivet (Norway, free, person only: see `reference/archive-manners.md`), Emihamn (Sweden, paid, through EmiWeb or ArkivDigital)
   c. Use the departure index to recover the **European given name**, then re-search the US arrival manifest with that spelling.

4. **Search naturalization records**:
   a. FamilySearch "[STATE] naturalization" collections; for New York City, the federal court petitions in RG 21: Southern District (NARA M1972, 1897 to 1944), Eastern District (NARA M1879, 1865 to 1937), and the Circuit Court series
   b. `"[ANCESTOR NAME]" naturalization [CITY/COUNTY] [YEAR RANGE]`
   c. Post-1906 naturalization records are richest (exact birthplace town, birth date, arrival date, ship, occupation, physical description, witnesses)
   d. **Caveat:** the FS naturalization INDEX often exposes only "Event Place: Manhattan / New York" — the birthplace TOWN and arrival fields are on the IMAGE only (operator-gated). Pre-1906 declarations frequently give only the country/province, not the town.
   e. USCIS Genealogy Program (https://www.uscis.gov/records/genealogy): naturalization certificate files (C-files, 27 September 1906 to 31 March 1956). An index search and a record request are separate orders, each $30 online or $80 by mail (checked December 2026). The person at the keyboard orders and pays.

5. **Jewish / Eastern-European line techniques**:
   - **Landsmanshaft burial = town of origin.** NYC Jewish cemetery plots are owned by hometown societies. Search the **Mount Hebron interment DB** (mounthebroncemetery.com/interments/) and read the **Society column** — a society named for a town (e.g. "1st [Townname]er") points to that town of origin in the old country. Plot adjacency reveals spouses + disambiguates same-name dead. Caution: a **married woman lies in her husband's** society plot, so it indicates the *household's* (his) town, not necessarily her own birthplace.
   - **Hebrew headstone = the father's name (a free generation).** "X bar/bat Y" gives the patronymic. e.g. "Eliezer bar Yosef" yields the father's name (a free generation), often corroborated by a firstborn-namesake.
   - **JewishGen** (free account): Unified Search → JRI-Poland (Galician/Polish vital records), Bessarabia/Romania DBs, JOWBR (burials w/ Hebrew names + parents), JGFF (researcher/cousin matches by surname+town), Communities/Gazetteer (town IDs). Search the **original European spelling** (US forms over-match on Soundex). Gesher Galicia's **All Galicia Database** (https://www.geshergalicia.org/all-galicia-database/) is separate and free to search: births, marriages, deaths, censuses, land and tax lists, school and voter lists, and Holocaust records.
   - **Yad Vashem Shoah Names DB** (collections.yadvashem.org/en/names) — Pages of Testimony name parents/spouse/birthplace; use the field-specific Place-of-Birth advanced URL. Only bridges a generation if a relative survived to submit; verify the record's actual town (synonyms mis-resolve).
   - **Check whether the European vital records even survive** before chasing them: some pre-1919 Galician Jewish registers are lost (check the Gesher Galicia district inventory) — a "town identified, records gone" result is a valid, loggable endpoint.

6. **NYC certificate images** (the source that breaks maiden-name + parents + birth-town walls): **NYC Historical Vital Records / DORIS** (a860-historicalvitalrecords.nyc.gov) — actual birth/death/marriage CERTIFICATE IMAGES, all five boroughs, births→~1909 / marriages→~1949 / deaths→~1948. A death cert names the deceased's PARENTS + often a **birth town** where the FS index of the same cert gives only the country; a birth cert names the MOTHER'S MAIDEN NAME. Look up the cert # from the FS index, then pull the image here. Browser-only; download the image, then read it with your AI tool.
   - **The FS-indexed version of a NYC death cert carries structured parent personas** (father/mother). Those personas let you CREATE both parents (Gen +1) on FamilySearch as a coupled, source-attached pair in one flow (an operator-gated CREATE step). Caution with the Source Linker: clicking "Add New Person" for a second parent can re-fire the first parent's still-active "Create New Person" form, producing a duplicate with the wrong name and sex. Confirm each created person's name and sex before the final Attach.

7. **Data extraction**: When a record is found:
   - Passenger manifest: full name, age, occupation, last residence (= origin town), destination, ship, departure/arrival port + date, traveling companions, who joining, literacy, physical description, money
   - Naturalization: full name, birth date, birthplace (town + country), arrival date/port/ship, occupation, address, witnesses
   - Departure index: European given name, ship, departure date, fare register reference
   - Cemetery/headstone: society (= town), plot, Hebrew patronymic, dates

8. **Cross-reference**: Compare against existing vault files. Does the birth date match? Does the birthplace narrow a region/town? Are traveling companions or witnesses family members? Does a society/headstone corroborate a manifest origin?

9. **Update your records**: Create transcription notes for found record IMAGES; update the person's entry in your tree with the new facts and citations. **Log negative results** ("searched X under spellings A/B/C, no clean match" is valuable). Label each finding **free** vs **operator-gated**. Record the session's searches and outcomes in your research log.

## Key Immigration / Emigration Databases

| Database | Coverage | Access |
|---|---|---|
| Steve Morse One-Step (stevemorse.org) | NY arrivals: Gold Form 1892 to 1924, White Form 1892 to 1957, a separate form for 1820 to 1891 | Free (browser) |
| Castle Garden (castlegarden.org/search) and FamilySearch collection **1849782** | NY arrivals: free index 1820 to 1913, and index with images 1820 to 1891 | Free |
| **Internet Archive NARA microfilm reels** (`vesselpassengercrewnewyork`) | M237 (1820 to 1897) and T715 reels 1 to 6517 (1897 to 1940), NY manifest images, one item per reel | Free (reel number = roll number) |
| **NARA passenger data files** (catalog.archives.gov) | Searchable text files of passenger records; partial coverage | Free (download) |
| **Stadsarchief Rotterdam HAL** (stadsarchief.rotterdam.nl/passagierslijsten) | Rotterdam departures, HAL ships May 1900 to 1969, indexed by ticket booker | Free |
| **CEMLA** (cemla.com/buscador) | Buenos Aires arrivals 1882 to 1960 | Free (a person answers the captcha) |
| FamilySearch | Multiple ports/countries; manifest + naturalization images | Free |
| **NYC DORIS Historical Vital Records** (a860-historicalvitalrecords.nyc.gov) | NYC birth/death/marriage CERTIFICATE IMAGES | Free (browser; operator downloads) |
| **Mount Hebron interment DB** (mounthebroncemetery.com/interments/) | NYC Jewish burials; Society = hometown | Free |
| **JewishGen** (jewishgen.org/databases/all/) | JRI-Poland, Bessarabia, JOWBR, JGFF, Gazetteer | Free account |
| **Gesher Galicia All Galicia Database** (geshergalicia.org) | Galician births, marriages, deaths, censuses, land and tax lists, Holocaust records | Free search; members see more |
| **Yad Vashem Shoah Names** (collections.yadvashem.org/en/names) | Holocaust victims; parents/spouse/birthplace | Free |
| Ancestry.com | Largest indexed manifest/naturalization collection | Subscription (operator) |
| USCIS Genealogy Program | Naturalization C-files, 1906 to 1956 | $30 online or $80 by mail for each request |

## Name Variation Strategies

When searching for an immigrant ancestor, try:
- Original-language spelling (search the European form, not the Americanized one)
- Phonetic variants (try every plausible transliteration of the surname)
- Hebrew/Yiddish given name (the secular name often differs from the religious given name)
- Shortened forms (Chas. for Charles, Wm. for William)
- Maiden name for married women (spouses often arrived separately under it)
- Patronymic / farm name (Scandinavian: Antonsen; Rasmusen)
- Both "old country" and Americanized versions

## Recording worked-line status

When a line has been worked end-to-end, record its post-work status in your research log — confirmed records, current walls, and untried free avenues — so future runs do not re-run exhausted negatives. Keep that per-line research status in your logs, not in this prompt.
