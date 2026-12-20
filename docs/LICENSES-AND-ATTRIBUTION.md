# Sources, terms, attribution

Read before the first pipeline fetch, 2026-10-12. **Unknown = not used**
(docs/DECISIONS.md 0004). Nobody was contacted.

| Source | What we take | Terms (verbatim, where, date read) | Commercial reuse | Attribution | Cadence |
|---|---|---|---|---|---|
| State Water Resources Control Board, "Surface Water – Freshwater Harmful Algal Blooms" on data.ca.gov | The Responses table (`hab-responses_<date>.csv`): one row per advisory action on one bloom report | Dataset page <https://data.ca.gov/dataset/surface-water-freshwater-harmful-algal-blooms>, read 2026-10-12: "License: Other (Public Domain)"; "Rights: No Restrictions on Public Use". Program contact: CyanoHAB.Reports@waterboards.ca.gov (recorded, not contacted). | Permitted (public domain, no restriction stated) | Not required by the terms. We credit the source on every page and screen anyway (below). | The files are republished about daily; advisory updates arrive 20 to 30 a week in season |
| The same dataset's disclaimer PDF (`habs-disclaimer-for-data-dictionary.pdf`) | How to read the data, not data we republish | Quoted where it decides behavior: "A blank field should be interpreted as 'unknown' and not 'none.'"; "Advisory 'End Date' can be blank for a long time"; "a recommended advisory may or may not result in a posting of the advisory on the ground"; "If a report represents a confirmed bloom, an advisory is recommended with a value other than 'none,' which corresponds with no recommended advisory based on the available information." | n/a | n/a | n/a |
| My Water Quality HAB map, <https://mywaterquality.ca.gov/habs/> | **Nothing.** Linked for readers only. | `https://mywaterquality.ca.gov/robots.txt` allows only Googlebot and sets `Disallow: /` for everyone else. The pipeline refuses this host (`fetch.guard_url`). | Not used | Linked as the official source | n/a |

## Second state and the satellite layer (added 2026-10-12)

| Source | What we take | Terms (verbatim, where, date read) | Commercial reuse | Attribution or condition | Cadence |
|---|---|---|---|---|---|
| Missouri DNR, Harmful Algal Blooms (public water bodies), `https://gis.dnr.mo.gov/host/rest/services/wqm/HAB_SUBMIT_POINTS/MapServer/6` | Only `objectid`, `WBName`, `HABODat`, `BloomStat`, `CaseStatus`, `DissDat`, `WBType` and the point. Never the agency, owner, reporter or free-text fields. | `https://mo.gov/data-policy`, read 2026-10-12: "Applications using data supplied by this site must include the following disclaimers on their sites: “The data made available here has been modified for use from its original source, which is the State of Missouri. THE STATE OF MISSOURI MAKES NO REPRESENTATIONS OR WARRANTY AS TO THE COMPLETENESS, ACCURACY, TIMELINESS, OR CONTENT OF ANY DATA MADE AVAILABLE THROUGH THIS SITE. THE STATE OF MISSOURI EXPRESSLY DISCLAIMS ALL WARRANTIES, WHETHER EXPRESS OR IMPLIED, INCLUDING ANY IMPLIED WARRANTIES OF MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE. The data is subject to change as modifications and updates are complete. It is understood that the information contained in the Web feed is being used at one’s own risk.”" And: "The State of Missouri reserves the right to modify and/or discontinue providing any or all of the data feeds at any time and to require the termination of any and all displaying, distributing or otherwise using any or all of the data for any reason including, without limitation, your violation of any provision of these Terms of Use." | Not prohibited; no commercial carve-out either way | The disclaimer, verbatim, on every Missouri page, the Missouri state page and the about page, linked from every page's footer; and the app's Missouri lake screens and About. Revocable: `sources.MO_DNR_HAB.enabled` turns Missouri off in one place. Whether mo.gov's policy covers gis.dnr.mo.gov is an owner judgment (the research lane's note). Re-read 2026-10-30: the policy text is unchanged, and dnr.mo.gov's footer links it. The department's map disclaimer ("general purposes only") is quoted beside the data. If the layer is gone or changed, Missouri is hidden (DECISIONS 0019). | One request per daily run; 278 cases since 2017 |
| U.S. EPA CyAN (CyANWeb backend), `https://qed.epa.gov/cyanweb/` | Waterbody list (name, id, state, area, centroid) and, for matched California and Missouri lakes, the weekly cells/mL series at CyAN's centroid. Nothing personal exists in either. | No license is stated on the API. `https://www.epa.gov/web-policies-and-procedures/epa-disclaimers` (via the research lane, read 2026-10-12): "geospatial data produced by the EPA is by default in the public domain … under 17 U.S.C. § 105". EPA calls CyANWeb "an experimental application … provisional … a research level tool". The research rated the API formally Unclear and the federal default Clear; the owner approved adding it on 2026-10-12. | Public domain by federal default | Credited on every lake page with an estimate and in About; "EPA does not endorse this site." | List once, then one request per matched lake, 2 s apart, at most weekly (85 lakes on 2026-10-12) |
| U.S. Census Bureau, county adjacency file, 2024 edition, `https://www2.census.gov/geo/docs/reference/county_adjacency/county_adjacency2024.txt` | Only which California counties share a border, 144 pairs, copied into `pipeline/src/caalgae/county_adjacency.py` by hand once (DECISIONS 0034). Nothing is fetched at build time. | A U.S. government work, public domain under 17 U.S.C. § 105. `https://www2.census.gov/robots.txt`, read 2026-11-05, has rules only for named crawlers and none for others. File SHA-256 at download: `912ca408163016864fe64aaf667b53ad03a19ce4acbc586d3ac508395bdac980`. | Public domain | Not required. Cited in the module's header. | Once; county lines change rarely |

## New York yearly bloom history (added 2026-11-02; turned on by DECISIONS 0021)

| Source | What we take | Terms (verbatim, where, date read) | Commercial reuse | Attribution or condition | Cadence |
|---|---|---|---|---|---|
| NYS Department of Environmental Conservation, "Harmful Algal Blooms by Waterbody Summary: Beginning 2019", data.ny.gov `95my-wijm` (<https://data.ny.gov/Energy-Environment/Harmful-Algal-Blooms-by-Waterbody-Summary-Beginnin/95my-wijm>) | Only `waterbody_name`, `county`, `year`, `bloom_type`, `date_first_report`, `date_last_report`, `number_of_reports`, `latitude`, `longitude`. Nothing personal exists in the dataset. Shown as history only (docs/DECISIONS.md 0020). | OPEN-NY Terms of Use (<https://data.ny.gov/dataset/OPEN-NY-Terms-Of-Use/77gx-ii52>, "LAST MODIFIED: March 8, 2013"), read 2026-11-02: "You are welcome to freely download and use this Content as long as you abide by these Terms of Use"; "The State grants you a non-exclusive, revocable license to use the Content contained on this website in a manner consistent with the Terms of Use."; "So long as you are not doing anything malicious with NYS data, you may use it as you wish, subject to no other requirements." The dataset's own metadata states no license. The revocation and indemnity clauses are quoted in full in DECISIONS 0020. | Permitted; revocable; the terms carry an indemnity clause (flagged for the owner) | Not required. We credit DEC on every page while the section is on, link the dataset and the terms, and quote the terms' no-vouch sentence on every New York page. | Yearly; read by a person-run refresh, never by the daily publish |

robots.txt: `https://data.ny.gov/robots.txt`, read 2026-11-02: 200,
`Crawl-delay: 1`; `/resource/` and `/api/views/` allowed; `/OData.svc/`,
`/api/odata/`, `/tiles/` and `/api/collocate*` disallowed and refused by
`fetch.guard_url`. Not used: New York's live NYHABS map and DEC's pages,
which are linked for readers only.

## Oregon: link only (answered 2026-12-08; DECISIONS 0047)

**Not used, and not pending.** Lake Notice asked the Oregon Health Authority
(OHA) on 2026-11-02 whether it may republish Oregon's recreational
cyanobacteria advisories. OHA's Recreational Waters Specialist answered by
email on 2026-12-08. The answer, in summary:

- OHA asks for a hyperlink to the information on its page, to keep outdated
  or wrong information from spreading, because the material changes from
  time to time. Lake Notice had written that it would not use the data if
  OHA preferred that, so it does not.
- OHA recommends no checking frequency. People should check as close as
  they can to the time of their activity.
- Points for a disclaimer: not all waterbodies in Oregon are monitored for
  blooms or cyanotoxins; conditions can change quickly; know the signs of a
  bloom before going into a waterbody; and OHA's phrase, "when in doubt,
  stay out".
- OHA's list carries no coordinates.
- Errors on OHA's page are reported to its harmful algae bloom program by
  email. The address is in the owner's correspondence and is not kept here.

What Lake Notice does with it:

| What | Where | Rule |
|---|---|---|
| One link to OHA's page, <https://www.oregon.gov/oha/PH/HEALTHYENVIRONMENTS/RECREATION/HARMFULALGAEBLOOMS/Pages/Blue-GreenAlgaeAdvisories.aspx> (read once on 2026-12-08: 200, "Current Cyanobacteria Advisories") | The about page's Oregon section, one line on the home page, one line in llms.txt | No Oregon water's name, status, date, county or toxin note is copied, shown or stored. No reader, flag, source entry or fixture exists (`pipeline/src/caalgae/oregon.py`; `pipeline/tests/test_oregon_link_only.py`) |
| No alert sign-up link | Nowhere | Not shown: none was verified on OHA's own page (owner, 2026-12-08). One is added only after it is read there |
| OHA's points, in plain words, with "when in doubt, stay out" quoted as OHA's phrase | The about page's Oregon section | The section says OHA has not reviewed or approved the page |

The earlier terms reading still stands for the record:
<https://www.oregon.gov/pages/terms-and-conditions.aspx>, read 2026-11-02,
grants no reuse right. `https://www.oregon.gov/robots.txt`, read 2026-11-06
and again 2026-12-08: 200, disallows `/_layouts`, `/_vti_bin` and search
pages, nothing under `/oha/`.

## Pending, not used: Kansas (added 2026-11-06; DECISIONS 0037)

A reader is built behind a flag that is off. **Unknown = not used.**

| Source | What the reader would take | Terms found (verbatim, where, date read) | Commercial reuse | Status |
|---|---|---|---|---|
| Kansas Department of Health and Environment, HAB status (`https://maps.kdhe.ks.gov/kdhe_doe/rest/services/HAB/HAB_Manager_Status_Map/MapServer/6`) | `waterbody_id`, `waterbody_name`, `status`, `Status_Set_Date`, `LATITUDE`, `LONGITUDE` | The layer states no license (`copyrightText` blank, read 2026-11-06). kdhe.ks.gov's own pages sit behind a bot wall (robots.txt 403), so its copyright page was not read. | Unknown | Permission asked 2026-11-02 (KDHE HAB program coordinator). Not used |

robots.txt, read 2026-11-06: `https://maps.kdhe.ks.gov/robots.txt` 404 (no
rules under 0011).

## Pending, not used: Iowa (added 2026-11-06; DECISIONS 0038)

A reader is built behind a flag that is off. **Unknown = not used.**

| Source | What the reader would take | Terms found (verbatim, where, date read) | Commercial reuse | Status |
|---|---|---|---|---|
| Iowa Department of Natural Resources, Beach Monitoring results (AQuIA CSV downloads `https://programs.iowadnr.gov/aquia/Programs/DownloadBeachResults/State` and `.../CountyCity`) | `siteID`, `name`, `sampleDate`, `microcystin`, `status`, `comments` | None found. AQuIA's "Site Policies" link, <https://www.iowa.gov/pages/policies>, answered 404 on 2026-11-06; the API guide (<https://programs.iowadnr.gov/aquia/Docs/API>) states no license. | Unknown | Permission not yet asked (AQuIA contact form, topic "Beaches"). Not used |

robots.txt, read 2026-11-06: `https://programs.iowadnr.gov/robots.txt` 404
(no rules under 0011).

## Pending, not used: North Dakota (added 2026-12-19; docs/NORTH-DAKOTA-READER.md)

A reader is built behind a flag that is off. The license is open, but its
share-alike term is the owner's decision, so the data is not used.

| Source | What the reader would take | Terms found (verbatim, where, date read) | Commercial reuse | Status |
|---|---|---|---|---|
| North Dakota Department of Environmental Quality, "Harmful Algal Blooms (HABs)" StoryMap (item `c875847d52864881a96cc591421cd1bc`: `https://www.arcgis.com/sharing/rest/content/items/c875847d52864881a96cc591421cd1bc` and its `/data`), shown at <https://storymaps.arcgis.com/stories/c875847d52864881a96cc591421cd1bc> | Each visible list entry's water and county, and each dated line's date, its "WATCH / ADVISORY / WARNING in effect" word and its text | The item's `licenseInfo`, read 2026-12-19: "CC BY-SA. Creative commons ShareAlike. You can remix, share and build upon this work for new purposes, as long as you credit the NDDEQ and create a product under identical terms." The same field disclaims errors and liability. Access information: "North Dakota Department of Environmental Quality, Water Quality Division". | Allowed by CC BY-SA, with credit and share-alike | Held for the owner's share-alike decision. Not used |

robots.txt, read 2026-12-19: `https://www.arcgis.com/robots.txt` is 200 with
`User-agent: *` and no disallow (only a sitemap line), so both reads are
allowed. The department's own host, deq.nd.gov, is not read: its
`/robots.txt` answers a web page, not a robots file.

## Attribution shown

Every site page footer and the app's About screen carry:

> Advisory data: California State Water Resources Control Board, Freshwater
> Harmful Algal Bloom Program, via data.ca.gov (public domain). Advisories
> are recommendations; reporting is voluntary and incomplete.

with a link to the dataset page and to the official map. The text lives in
`pipeline/src/caalgae/sources.py` and is copied into every snapshot
(`sources[].attribution`), with the license, per source. Every record names
its source id, so a second state's records carry their own terms.

## robots.txt (read 2026-10-12)

- `https://data.ca.gov/robots.txt`: `Disallow: /api/`, `/datastore/`,
  `/search?`; `Allow: /`.
- `https://publish.data.ca.gov/robots.txt`: `Disallow: /api/`,
  `Crawl-Delay: 10`.
- `https://mywaterquality.ca.gov/robots.txt`: Googlebot only.

The pipeline never builds a URL under a disallowed prefix; `fetch.guard_url`
refuses one if it ever did, and the tests try each.

- `https://gis.dnr.mo.gov/robots.txt` (Missouri's layer): **404, no file**,
  read 2026-10-12. `https://dnr.mo.gov/robots.txt` and
  `https://mo.gov/robots.txt` are 200 and allow the pages read.
- `https://qed.epa.gov/robots.txt` and `https://cyan.epa.gov/robots.txt`:
  **404, no file**. `https://www.epa.gov/robots.txt` is 200.

How the pipeline treats robots.txt for these hosts (`fetch.robots_allows`,
checked on every live run before any other request), per the owner's ruling
of 2026-10-12 (docs/DECISIONS.md 0011): a readable file is enforced; a 404 or
missing file means no rules; a 403, a 5xx, a redirect to a page that is not a
robots.txt, any other status, or no answer makes the host off-limits, and
nothing is fetched from it.

## Crawl budget

- One GET of the dataset page and one GET of the file it links, per run,
  once a day. The file GET is a 302 to signed storage that expires in about
  60 seconds, so it is followed at once.
- `User-Agent: ca-algae-alerts/<version> (+https://github.com/ChelseaKR/ca-algae-alerts)`.
- 2026-10-12, by hand while building: two dataset-page reads (one hit a
  308 to the publisher-scoped path) and three file downloads (the Responses
  CSV and two PDFs), at least 2 seconds apart.
- 2026-10-12, Missouri and CyAN while building: the two robots.txt files,
  one Missouri layer-metadata request, one Missouri query, the MO DNR HAB
  page and the mo.gov data policy (both robots-allowed), one CyAN list
  request, two CyAN sample series, then one live refresh (robots, list, 85
  series at 2 s spacing).
- The research lane's earlier slip (four CKAN `package_search` calls before
  robots.txt was read) is recorded in its own notes. This repository has
  made none.
