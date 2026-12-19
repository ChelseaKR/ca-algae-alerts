# Changelog

All notable changes to this project are recorded here. The format follows
Keep a Changelog, and versions follow Semantic Versioning.

## [Unreleased]

### Changed

- Every water page says when it was last updated and from what (docs/DECISIONS.md
  0048): "Last updated <date>, the date of the newest record on file for
  <water>. Source: <agency>, data dated <date>." The same date goes into the
  page's JSON-LD as `dateModified`, matching its sitemap lastmod. A water
  whose records list no advisory adds "No current advisory listed as of
  <state's file date>." A shared name whose county left no room for a date
  in its title takes the dated title without the county when that title is
  unique (Big Bear Lake, Salton Sea, Lake Tulloch and 14 others on the
  2026-12-18 data). A tripwire test no longer depends on the day's data.

- Oregon is link-only, at the Oregon Health Authority's request of
  2026-12-08 (docs/DECISIONS.md 0047). The about page has an Oregon section
  (`about/#oregon`) that says Lake Notice does not list Oregon's advisories,
  links to OHA's current advisories page, and carries
  OHA's points in plain words; the home page and llms.txt each get one line.
  No Oregon water's name, status or date is shown. No page, title, H1 or
  description changes.

- The home and /advisories/ titles and descriptions lead with what each
  page answers, while two or more states are listed (docs/DECISIONS.md
  0032, 2026-11-25 read). /advisories/: "Algae advisories by lake: <n>
  <states> waters" and "Level and date by lake: ... in state data dated
  <date>." Home: "Newest toxic algae advisories: <states> lakes" and
  "Advisories posted in the last 30 days at <states> lakes and rivers,
  from the states' data dated <date>, with each lake's history." The date
  is the oldest listed state's file date. California alone, a missing file
  date or a form too long keeps the earlier wording. No other page changes.
- The website no longer describes an iPhone app; the app was dropped on
  2026-11-17 (docs/DECISIONS.md 0046). The about and support pages answer
  "Is there an app?": no, Lake Notice is a website, and a lake is followed
  by bookmarking its page. The privacy page's app section and app sentences
  are gone, it covers the website only, and its date is 2026-11-21. The
  privacy and support page descriptions drop the app. The unused App Store
  switch (`--app-store-url`, `APP_STORE_URL`) and its water-page and
  llms.txt lines are removed.

### Removed

- The Oregon reader, its flag (`LN_ENABLE_OREGON`), its source entry and its
  invented fixture (docs/DECISIONS.md 0047, amending 0037). A site build now
  refuses a snapshot that carries an Oregon water or source.

### Added

- Lake Notice has its own look (docs/DECISIONS.md 0035, docs/DESIGN.md): a
  sign-board mark and favicon, paper and deep-lake indigo, a signage face for
  headings, and depth contours in the header. On water pages the status box
  is drawn as a posted notice, with the level's words on a Caution yellow,
  Warning orange or Danger red band and one to three filled marks; records
  that are not advisories get a neutral dashed box. Table rows show a level
  swatch next to the words. No text, URL or title changed.
- The sign-board mark also ships as PNG icon files (48, 96 and 192 px) and
  as `/favicon.ico`, so search engines that do not read SVG icons can show
  it beside a result (DECISIONS 0035, addendum 2026-11-17).
- One share image for link previews: the mark and the name "Lake Notice",
  and nothing about any water. Every page names it, with alt text that is
  the site's name only (DECISIONS 0035, second addendum 2026-11-17).
- Winter records on each indexed water page (DECISIONS 0028): the state's
  advisory records posted there in November through February, dated, by
  winter; a water with none gets the not-a-finding sentence with the
  state's own month counts, never a level or "no advisory". The dogs
  section adds a winter line from November through February, and /dogs/
  gains an "In winter" item. Spanish strings added as drafts. Ships
  2026-12-01, after the ~11-25 dated-titles read.
- A "Swimming at <water>" section on every indexed water page (merge on
  2026-11-26). It says the records cannot say if it is safe to swim there
  today, then gives the posted advisory and what that level's sign asks of
  people in the water, or the not-a-finding sentence when there is no
  advisory. Lake Elsinore and Clear Lake also link their local pages.
  Spanish strings are drafts (docs/DECISIONS.md 0033).
- "Also listed under <county>" links between the state's entries for what
  may be one water listed once per county, such as Lake Tahoe (El Dorado
  and Placer) and the South Fork Eel River (Humboldt and Mendocino). Pairs
  are found from matching names, touching counties (U.S. Census county
  adjacency) and distance, never from a list of names. 74 pages on the
  2026-11-05 snapshot. Merge on or after 2026-11-26 (docs/DECISIONS.md 0034).
- An Accessibility Conformance Report for the website against WCAG 2.2 A
  and AA, based on the VPAT 2.5 Rev WCAG edition
  (docs/accessibility/ACR.md). It is provisional: its screen-reader rows rest
  on axe, pa11y, Lighthouse, scripted browser checks and code reading, and
  its Appendix B lists the human walkthrough still to do.
- A daily check of the live site, separate from the publish run. At 19:23
  UTC `publish-health.yml` reads lakenotice.com/snapshot/v1.json and opens
  one issue when the snapshot is more than 24 hours old, a state's data is
  unavailable or was last read more than 2 days before the build, or
  California's newest file is more than 7 days old. It comments only when
  what it finds changes, and closes the issue itself on the first healthy
  check. The publish job's own failure alert ran inside the failing run and
  was blocked with it on 3 of 5 failures (docs/DECISIONS.md 0045).
- A Ko-fi tip link in the footer of every page, and nowhere else (DECISIONS
  0043): "Lake Notice is made by one person. You can leave a tip on Ko-fi.",
  the second sentence a plain link that opens in a new tab. No Ko-fi script,
  image or widget, no click tracking, and nothing in the snapshot the app
  reads. The Spanish footer strings are drafts and stay unpublished.
- A file that changes too many statuses in one run is not published. After
  each source's file is merged, the pipeline compares every water's status
  before and after. If more than 5% of the waters under an advisory (never
  fewer than 5) would leave it or go to a lower level, or the number under
  an advisory would move by more than 10% (never fewer than 25), the run is
  refused with a message that says what was measured, the last good data
  stays live, and the publish-failure issue quotes the reason. A Missouri
  answer past the limit is not merged and Missouri reads "data unavailable"
  while California publishes. The publish workflow's `accept_status_change`
  input lets a checked file through. The limits come from this repository's
  25 committed runs and the records back to 2016 (docs/DECISIONS.md 0044).
- The iPhone app takes the website's look: paper and indigo colors with
  light and dark variants, each lake's status drawn as its posted sign with
  the level's words and rank marks, signage-style headings and the sign-board
  mark. It also gets worded empty, offline and no-match screens, sharing a
  lake's web page, a support row and a review ask that follows Apple's rules
  (docs/DECISIONS.md 0036).
- An Iowa DNR beach reader behind its own flag (`LN_ENABLE_IOWA`) that is
  off. It counts a "Swimming is Not Recommended" sign as an algae advisory
  only with a microcystin result over 8 µg/L, since the sign is shared with
  bacteria. Off, a build is byte-identical; on, it writes a review file only.
  No reuse terms were found, so nothing goes live (docs/DECISIONS.md 0038).
- Oregon (OHA) and Kansas (KDHE) readers, each behind its own flag
  (`LN_ENABLE_OREGON`, `LN_ENABLE_KANSAS`) that is off. Off, a build is
  byte-identical to one without them; on, a state is read for review only
  and never published. Neither agency has granted reuse yet, so nothing
  goes live (docs/DECISIONS.md 0037).
- The app never delivers the same alert twice, across a relaunch or a new
  snapshot; "the last 30 days" and the "All lakes" footer count from the
  data's run date; About and the introduction name only the states the data
  carries; the unused `processing` background mode is gone; and the support
  page says the iPhone app is not released yet (docs/DECISIONS.md 0031).
- The app's purchase is named "Lake Alerts & Widget" (product id
  unchanged), and the App Store listing and Review Notes are rewritten around
  algae advisories, with none of Trout Truck's headings or captions and a
  copy test that keeps it so. A snapshot state the app does not know is left
  out instead of stopping updates, and a changed CyAN answer keeps the cache
  instead of stopping the run (docs/DECISIONS.md 0030).
- The home and /advisories/ titles name Missouri while Missouri's data is
  in the build: "California and Missouri toxic algae advisories by date" and
  "All California and Missouri toxic algae advisories on file". The states
  come from the data, so a California-only build keeps the old titles. Water
  page titles are unchanged (docs/DECISIONS.md 0032).
- Spanish groundwork, switched off (DECISIONS 0025): a Spanish catalog with a
  status per string, a review gate in `make verify`, a rendered-page check
  for English left on /es/ pages, and a levels page in English (/levels/) and
  Spanish (/es/niveles/). Neither page is built while `LEVELS_ENABLED` and
  `ES_ENABLED` are off, and every Spanish safety string is still a draft.
- A water page that matches a Trout Truck water links that page, labeled as
  Chelsea Kelly-Reif's other free site, with no planting data copied. 66
  committed pairs in `pipeline/data/trout_truck_pairs.json`; a pair drops when
  either page is gone. DECISIONS 0026.
- A short or reshaped California file can no longer flip a live advisory to
  "recommends no advisory". A run that would withdraw more than 25 records,
  withdraw any report's current advisory, or grow the quarantine by more than
  25 rows is refused, and yesterday's site stays up. The publish workflow's
  `accept_ca_edits` input lets a checked file through. A level the pipeline
  does not recognize now reads as undetermined, quoting the state's words,
  instead of letting an older "None" show through (docs/DECISIONS.md 0027).
- When a state's data stops (Missouri's layer gone, changed, partial,
  frozen in season for 30 days, or dropped by the department's own viewer),
  its pages stay up with a dated "data unavailable since <date>" notice, no
  status headline, the history labeled "Records read before <date>", and a
  link to the department's map. They stay indexed for 30 days, then carry
  noindex. The app shows the same notice and sends no alert for that state.
  A new publish guard fails the deploy, keeping yesterday's site, when a
  state's sitemap URLs vanish or drop by more than 20% without the state
  being switched off or named in the `allow_page_drop` input
  (docs/DECISIONS.md 0024).
- A plain-language terms of use page at /terms/, linked from every page's
  footer next to privacy and listed in the sitemap. It names who runs the
  site, says in bold that the site is not a safety determination, tells
  readers to follow posted signs and the managing agency, says the records
  can be wrong or late, and sets California law. It never calls a water safe
  (DECISIONS 0002); its affiliate paragraph renders only once the Associates
  tag is set (0013). Not reviewed by an attorney.
- After each deploy, new and changed pages are announced to IndexNow
  (https://www.indexnow.org/documentation), which Bing and the other
  participating engines share, so they are crawled sooner. The list comes from
  comparing the new `sitemap.xml` with the live one; a day with no change
  sends nothing. A failed or refused announcement logs a notice and never
  fails the deploy. The key file at the site root is public by design
  (docs/DECISIONS.md 0015).
- What a person should do after contact with water that may have toxic algae
  (shower or rinse off with tap water; call a doctor or Poison Control at
  1-800-222-1222 if sick), paraphrased from the CDC and the California Water
  Boards' advisory signs, on every lake page, the dogs page, About and the
  app's lake screen.
- A "not medical advice" line in every page's footer, on About and in the app.
- New York bloom history (docs/DECISIONS.md 0020), **off by default**
  (`site.NY_HISTORY_ENABLED`). When on: a `/state/ny/` page and one page per
  named water from New York DEC's yearly summary of confirmed blooms, 2019 to
  2025 (477 waters), as history only, never an advisory, a status or an end,
  with no alerts and nothing in the app's snapshot. Only waters with 2 or more
  bloom years or 5 or more reports may be indexed (284), and while
  `NY_INDEX_LIMIT` is 50 only the 50 with the most reports. Built from a
  pinned cache in `pipeline/data/ny/`; `python -m caalgae.newyork` refreshes
  it about once a year. While the section is on, a missing or altered cache
  fails the run instead of publishing without New York.

### Changed

- Site: Google Analytics loads only on lakenotice.com and never in an
  automated browser (`navigator.webdriver`, as Playwright, Puppeteer and
  headless Chrome set it), so local builds and scripted checks are no longer
  counted as visits. One local headless run had been (2026-11-05). Nothing
  on the page, the opt-out or the privacy policy changed.
- Site: every table sits in a scroll region that a keyboard can focus,
  named by the table's caption, and keeps its table display on a phone.
  Below 40rem tables had been set to `display: block`, which can drop row and
  column semantics in VoiceOver, and a wide table with no link in it (a
  water's history or spots) could not be scrolled from a keyboard in Safari.
  No wording changed.
- Site: the footer's Ko-fi tip link opens in the same tab (DECISIONS 0043,
  addendum 2026-11-17). It was the only link on the site that opened a new
  tab, and it did not say so. `target="_blank"` and the `rel="noopener"`
  that went with it are gone; the sentence is unchanged.
- The /advisories/ title counts the waters it lists and its description
  dates the states' data, filled from each build: "Toxic algae advisories:
  524 California and Missouri waters" and "477 California and 47 Missouri
  lakes and rivers whose latest state record is a toxic algae advisory, from
  the states' data dated Nov 13, 2026." on the 2026-11-15 data. The date is
  the oldest listed state's file date. With one state listed, or a file date
  missing, the earlier wording stays (docs/DECISIONS.md 0032, 2026-11-15).
- The Missouri page (/state/mo/) counts its advisories in its search title,
  its description and its first line: "Missouri lake algae advisories: 47 of
  225 waters" and "47 of the 225 waters in Missouri have a toxic algae
  (harmful algal bloom) advisory as their latest state record, in the state's
  data dated Nov 13, 2026." The count comes from the data. With no advisory
  on record, or while Missouri's data is unavailable, the page states no
  count. /state/ca/ is unchanged (docs/DECISIONS.md 0041).
- In the app, a saved lake the data on the phone does not have no longer
  says "No longer in the state's current file." It names what is missing
  (no data on this iPhone yet, a state with no lakes in the data, or the lake
  not in the data dated <run date>) and says that is not a finding of no
  advisory (docs/DECISIONS.md 0039).

- New York bloom history is on (docs/DECISIONS.md 0021): a `/state/ny/` page
  and 477 water pages, with the New York page and the 50 waters with the most
  reports in the sitemap (546 URLs instead of 495) and the rest `noindex`.
  Water pages open with a line dated by DEC's yearly summary, and titles lead
  with the bloom years ("Seneca Lake, NY: confirmed blooms in 7 years, 2019 to
  2025"), never with advisory or status words. The New York copy test now runs
  on every real page and splits sentences after a closing quotation mark.
  To undo, set `site.NY_HISTORY_ENABLED` to False.
- A California spot the state renames a few meters away is now the same
  spot. When two reports share a landmark once a trailing station code such
  as "(714SKIERS)" and case are set aside, and their points are within 25 m,
  a later "None" at one ends the older advisory at the other. Four Island
  Lake no longer leads with a 2022 Caution, and 8 other waters count one
  fewer spot under an advisory. Two different station codes, such as
  "(714NVWVVI-01)" and "(714NVWVVI-02)", are never joined this way, and
  different names are never matched by distance (docs/DECISIONS.md 0022).
- The dog-gear Amazon links are on the Dogs and algae page only, never on a
  lake page, with five searches tied to that page's advice, and they carry
  Lake Notice's own Associates id, lakenotice-20 (docs/DECISIONS.md 0029).
- Advisory guidance follows the state's posted signs more closely, on the
  site and in the app alike. Every California level now says not to let pets
  or other animals go into the water, not only not to drink it, and that
  boiling or filtering does not make the water safe; Caution and Warning add
  the state's fish-cleaning line and Danger its "do not eat fish or
  shellfish." Toxic algal mat signs get the mat sign's own guidance for dogs
  and children, and Missouri gets a summary of the DNR's own guidance. A new
  test checks that the app's guidance strings match the site's word for word.
- The home page, /dogs/ and /where-to-check/ no longer say a water that is
  not listed has no advisory. They say the site lists only waters in the
  state's data and a water not listed may still have one.
- County and state lists put the newest records first within advisories and
  non-advisories, say how old any record more than a year old is, and end
  with a line that older records are not current conditions.

- County page titles say how many of the county's waters have an advisory as
  their latest state record ("Riverside County lake algae advisories: 25 of
  40 waters"), and the description and first line open with the same count,
  dated by the state's file. A county with none keeps the plain title. The
  advisory list's description now counts the California and Missouri waters
  it lists (docs/DECISIONS.md 0018).
- The iPhone app now shows the same lines under a water's headline as the
  website (docs/DECISIONS.md 0017): "An older, higher advisory is also on
  file", "The newest advisory posting here is lower", and the age sentence
  for an advisory last posted more than 90 days before the state's file.
  The advisory lists carry the first two, and order and file waters under
  "Posted in the last 30 days" by the newest posting at any level. The
  snapshot that ships in the app is rebuilt from the state's file dated
  2026-11-03. The copy it replaced, from Oct 9, still read "Danger advisory,
  last posted Sep 24, 2026" for Lake Elsinore; it now reads "Caution
  advisory, last posted Sep 24, 2026" with its older Danger named on the next
  line. The app's tests check its sentences against the website's for Lake
  Elsinore's real records, from a fixture the pipeline tests rebuild and
  compare.
- A water page with an advisory now has a search title that leads with the
  level and date from its headline, for example "Castaic Lake algae: Danger
  advisory, last posted Nov 3, 2026". Before, every title read "<water> toxic
  algae advisories | Lake Notice". Descriptions add the date of the state's
  file. A description whose status is not an advisory now carries the same
  not-a-finding sentence as the page's first line. Before, 603 descriptions
  left it out (docs/DECISIONS.md 0018).
- A water's headline now leads with the highest advisory level posted in
  the 12 months before the state's file date, dated by that posting. If
  nothing was posted in those 12 months, it leads with the newest posting.
  Before, a water could read "Danger advisory, last posted Sep 24, 2026" when
  the Danger came from an older report and Sep 24's posting was a Caution
  (Lake Elsinore; 81 waters on 2026-11-03). Lake Elsinore now reads "Caution
  advisory, last posted Sep 24, 2026". Older, higher advisories with no
  all-clear, and newer, lower postings, are named on the next line. Reports
  the state filed at the same coordinates are now one reported spot, so a
  later "None" there ends an older advisory at that spot. An advisory last
  posted more than 90 days before the state's file says how old it is and
  when the state last wrote anything for that water. Nothing is ever ended
  by silence (docs/DECISIONS.md 0017).

- Every water page now opens with one dated sentence: the state's data date,
  the water and its county, and the status headline, so the page answers "is
  there an algae advisory at this lake?" in its first line. A water outside
  the 24-month index window is indexable again when the state has published
  five or more records for it, which lists 118 more water pages on the
  2026-11-03 snapshot (docs/DECISIONS.md 0016).
- Google Analytics 4 is on for the website: Lake Notice's own property
  (measurement id `G-75YLGQKDHG`, docs/DECISIONS.md 0014). The tag is the one
  already built in (not loaded under Global Privacy Control, Do Not Track or the
  footer opt-out; ad signals denied; EEA, UK and Switzerland cookieless). The
  privacy page's GA4 text is now live, dated 2026-10-31, and says the data file
  the app downloads carries no analytics. The iPhone app is unchanged.
- A water page whose name matches another entry in the state's file within 6
  miles (another county, a stray "CA", swapped words) lists those entries with
  their own status, as "may be the same water". 56 pages on the 2026-10-29
  snapshot, for example Big Bear Lake, Lake Tulloch and Crowley Lake.
- The advisories page title and description name "toxic algae" and the level
  and date that each row shows.
- Missouri fails closed (DECISIONS 0019). If the department's layer is gone
  or changed (HTTP 404 or 410, an error answer, missing fields, too few or no
  usable rows), the run leaves Missouri off the site entirely and still
  publishes California. After a passing failure, Missouri is shown with its
  read date for at most 2 days after the last good read, then hidden. A
  malformed Missouri answer no longer stops the whole run.
- Missouri pages, the Missouri state page and About quote the Missouri
  Department of Natural Resources' "general purposes only" map disclaimer
  verbatim, with a link to it.
- Each sitemap URL's `lastmod` is the newest record date the page shows, not
  the build date: a water's newest record, a county's or state's newest water,
  and the newest record overall for the home, advisories, county index and dogs
  pages. About, privacy and support carry no `lastmod`. A date after the
  snapshot's `run_date` is dropped. Two builds of one snapshot give the same
  sitemap bytes.
- A water page's breadcrumb (visible trail and BreadcrumbList) is now Home,
  the water's first county, the water, linking to the county page. Waters with
  no county keep Home, the water.
- The sitemap lists only waters with a state advisory in the last 24 months of
  the build's data date (`INDEX_WINDOW_MONTHS` in `site.py`). Every other water
  page is still built and linked, with `noindex,follow` and no canonical, and
  an identical body. Home, advisories, county and dogs pages are unchanged.
- Every page title is at most 60 characters and every description at most 155,
  so search results no longer cut them off. A water's title is now its name and
  "toxic algae advisories"; two waters in one state with the same name carry
  their county in the title. Descriptions drop "County not recorded".
- The product is named Lake Notice and the domain is lakenotice.com
  (docs/DECISIONS.md 0012). The site name, both iOS display names, the
  default base URL and the listing draft change; bundle ids, the App Group
  and the product id do not (docs/DOMAIN.md).
- The app's snapshot and site URLs are https://lakenotice.com/snapshot/v1.json
  and https://lakenotice.com/ (docs/DECISIONS.md 0013); the site is served from
  this repository. The publish workflow has its daily schedule, skipped until
  the PAGES_ENABLED variable is set.
- Missouri stays in 1.0 pending the owner's confirmation of its status-code
  readings (docs/MISSOURI-READINGS.md).
- Water pages show a cleaned display name and place instead of the state's
  typed spelling: "Big Bear Lake", not "Big bear lake ca"; "Briars Pond",
  not "Briars pond"; "Nevada", not "Nevada State", where a county would be.
  The snapshot, the app and page addresses keep the source spelling
  (docs/DECISIONS.md 0009, "Display names").

### Added

- Website: a dog-gear block of Amazon search links on lake pages and a
  privacy-page section, both off until `AMAZON_ASSOCIATE_TAG` in `site.py` is
  set (docs/DECISIONS.md 0013). Never a home toxin test kit.
- Pipeline: discovers the dated FHAB Responses CSV from the data.ca.gov
  dataset page, normalizes it with the state's own advisory levels and a
  mapped tier, keeps an append-only history seeded from the 2026-10-09 file,
  and builds a schema-validated snapshot whose statuses come only from
  explicit records.
- Free static site: latest advisories with dates, every open advisory, one
  page per waterbody with its history, county pages, a dogs page, about,
  privacy and support pages, sitemap and structured data.
- iPhone app: browse and search, lake screens with history, favorites, local
  alerts and a widget behind a one-time unlock, an introduction.
- Multi-state model: per-source license, attribution, required disclaimer,
  revocation and lift semantics, and a record kind that separates official
  advisories from satellite estimates. Missouri DNR cases (since 2017) and
  EPA CyAN weekly satellite estimates for matched California and Missouri
  lakes.
- CI: `make verify`, Swift package tests, site accessibility and performance
  gates, workflow SAST, a scheduled secret scan, and a manual publish
  workflow (Pages off).
