# North Dakota reader, built and switched off (2026-12-19)

This is the record for the North Dakota reader. It belongs in
docs/DECISIONS.md as the next free number (0050 at the time of writing; 0048
and 0049 are on open branches). It is kept here so this change does not edit
DECISIONS.md while other pull requests do. Move it there once they merge.

## Why North Dakota

It is the one state with advisory lists that is both openly licensed and on
a host whose robots.txt allows the read. The 2026-10-12 research found five
states that were clear or needed only attribution (NC, MO, RI, NJ, ND).
Missouri is live. North Carolina has citizen reports, not advisories. On
2026-12-19, Rhode Island's pages (dem.ri.gov, health.ri.gov) answered a
bot-check challenge, and its feed and New Jersey's sit on ArcGIS
`servicesN` hosts whose robots.txt answers 403, which 0011 makes
off-limits. North Dakota's lists are in a StoryMap read from
www.arcgis.com, whose robots.txt allows all.

0010 left North Dakota out until the owner decides how share-alike applies
(research open question 3). This change keeps it out: like 0037 and 0038,
the reader is built, tested and switched off, and turning it on publishes
nothing.

## The terms

The item's own license field, read 2026-12-19, says "CC BY-SA" and asks
users to "credit the NDDEQ and create a product under identical terms". It
names no version. The quote and the robots.txt reading are in
docs/LICENSES-AND-ATTRIBUTION.md. Every live read checks the license field
first and refuses the read if it no longer says CC BY-SA.

## What is built

- **The flag.** `LN_ENABLE_NORTH_DAKOTA`, read like the others: `1` is on;
  unset, empty and `0` are off; anything else refuses the run. No workflow
  sets it.
- **Off means identical.** With it off, nothing is fetched, printed or
  written. A default build is byte-identical with or without the reader
  registered and with the flag at `0`.
- **On is review only.** It writes `nd-review.json` and nothing else. Its
  hold reason says the license is CC BY-SA and share-alike is undecided.
  The source `sources.ND_DEQ_HAB` has `enabled=False`, no attribution, and is
  kept out of `SOURCES`.
- **What is read.** `pipeline/src/caalgae/northdakota.py`: robots.txt, then
  the item's description, then the story's JSON, 5 seconds apart. Nothing
  else: not the map layers, not the bloom report form.
- **How it reads.** The four lists ("Under Investigation", "Watch",
  "Advisories", "Warnings") are found by their headings. Each visible entry
  titled "<water> - <county> County" gives a water. Each dated line that
  says WATCH, ADVISORY or WARNING "in effect" (or "remains in effect" or
  "still in effect") is an advisory, with that word as the level, under
  the `other_advisory` tier. Any other capitalized word "in effect" is
  undetermined (0027). A line with no status (report received, sample
  taken) decides nothing and is not recorded. The list an entry sits in is
  not its level.
- **No end is ever recorded.** The department records no lift per water.
  The season's "Monitoring Concluded" note and a water leaving the lists
  are never read as an end, so no North Dakota record says "no advisory".
  `lift_semantics` is `none_recorded`.
- **Refusals.** A license that no longer says CC BY-SA, a missing or
  repeated list, a document that is not JSON, or lists with no status line
  at all are refused whole. An empty read is never taken as "no advisory".
  Hidden entries and "[EXAMPLE]" entries are skipped. A status line with a
  two-digit year, an impossible date, a date outside 2015 to the run date,
  or no date is quarantined.
- **Fixtures are invented.** `nd-item.json` and `nd-story.json` under
  `pipeline/tests/fixtures/states-invented/`, in the StoryMap's JSON shape
  with invented waters and counties. No department data is committed.

## Development reads, 2026-12-19

With a generic User-Agent: www.arcgis.com/robots.txt, the item's
description and the story's JSON, once each. Against them the reader gave
106 records (44 WATCH, 41 ADVISORY, 21 WARNING) on 50 waters in 30
counties, all dated 2026, with nothing quarantined. The story says
monitoring ended for the season on October 1, 2026. Nothing from these
reads is committed.

## Turning it on

That is the owner's call. First decide share-alike (see the hand-back
question). Then record the decision, and in a separate change add the state
to `SOURCES`, `site.STATE_NAMES`, the snapshot and any page, with the NDDEQ
credit.

Open questions for the department, before any page: whether a water with no
newer line after the season's end still has the advisory posted, and
whether the lists have coordinates Lake Notice may use.
