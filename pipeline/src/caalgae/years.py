"""California advisory postings by year: /advisories/years/ and one page per
year, /advisories/<year>/ (DECISIONS 0050). Off on main (``ENABLED``), so a
build today writes neither page and links neither.

The pages are history, counted from the state's own records in the snapshot:
how many Caution, Warning, Danger and other advisory postings the state's
file lists in a year, at how many waters, by month and by water. Rules:

- A count of postings is not a count of blooms, and a water missing from a
  year is not a finding that it had none. Every page says both.
- Every count is dated by the state's file date. The current year says
  "so far" and lists only the months the file has reached.
- A month with no posting in the file says "None on file", the state's own
  record count, never a blank or a level.
- Records withdrawn from the state's file are not counted (as 0028).
- California only: Missouri's file holds too few postings a year to make a
  page that says anything (51 in all since 2023 on 2026-12-19).
- A year gets its own page only with ``MIN_POSTINGS`` or more postings. The
  state's file is far thinner before 2020 (23 to 31 a year), so those years
  are counted on the hub without a page of their own.
- While California's data is unavailable (0024) the pages carry the same
  banner as every other page, and the current year is not called "so far".
"""

from __future__ import annotations

import calendar
import dataclasses
import datetime as dt
from collections import Counter, defaultdict
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

from caalgae import wording
from caalgae.normalize import TIER_RANK

if TYPE_CHECKING:
    from caalgae.site import SiteBuilder

ENABLED = False
STATE = "CA"
MIN_POSTINGS = 100
HUB_PATH = "advisories/years/"

# The three standard levels in the order a reader expects, then the rest.
_TIER_ORDER = ("danger", "warning", "caution", "other_advisory")


def year_path(year: int) -> str:
    return f"advisories/{year}/"


@dataclasses.dataclass(frozen=True)
class WaterYear:
    id: str
    name: str
    place: str
    postings: int
    highest: dict[str, Any]
    first: str
    last: str


@dataclasses.dataclass(frozen=True)
class YearSummary:
    year: int
    postings: int
    by_tier: dict[str, int]
    waters: tuple[WaterYear, ...]
    counties: int
    # (month number, postings, waters), for every month the file has reached.
    months: tuple[tuple[int, int, int], ...]
    newest: str
    partial: bool

    @property
    def water_count(self) -> int:
        return len(self.waters)

    @property
    def has_page(self) -> bool:
        return self.postings >= MIN_POSTINGS


def _postings(water: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        r
        for r in water["records"]
        if not r.get("removed_from_source") and r["tier"] in TIER_RANK
    ]


def summarize(
    waters: Iterable[dict[str, Any]],
    *,
    file_date: dt.date,
    place: Any,
) -> list[YearSummary]:
    """One summary per year with any posting on or before ``file_date``,
    newest year first. ``place(water)`` names where a water is."""
    by_year: dict[int, list[tuple[dict[str, Any], dict[str, Any]]]] = defaultdict(list)
    for water in waters:
        if water["state"] != STATE:
            continue
        for r in _postings(water):
            day = dt.date.fromisoformat(r["date"])
            # A date after the state's own file date cannot be a real posting.
            if day > file_date:
                continue
            by_year[day.year].append((water, r))
    out = []
    for year in sorted(by_year, reverse=True):
        rows = by_year[year]
        per_water: dict[str, list[dict[str, Any]]] = defaultdict(list)
        water_of: dict[str, dict[str, Any]] = {}
        month_posts: Counter[int] = Counter()
        month_waters: dict[int, set[str]] = defaultdict(set)
        tiers: Counter[str] = Counter()
        for water, r in rows:
            per_water[water["id"]].append(r)
            water_of[water["id"]] = water
            month = int(r["date"][5:7])
            month_posts[month] += 1
            month_waters[month].add(water["id"])
            tiers[r["tier"]] += 1
        listed = []
        for wid, recs in per_water.items():
            water = water_of[wid]
            top = max(recs, key=lambda r: (TIER_RANK[r["tier"]], r["date"]))
            listed.append(
                WaterYear(
                    id=wid,
                    name=water["name"],
                    place=place(water),
                    postings=len(recs),
                    highest={
                        "tier": top["tier"],
                        "level": top["level"],
                        "date": top["date"],
                    },
                    first=min(r["date"] for r in recs),
                    last=max(r["date"] for r in recs),
                )
            )
        listed.sort(key=lambda w: (-w.postings, w.name.casefold(), w.id))
        partial = year == file_date.year
        last_month = file_date.month if partial else 12
        out.append(
            YearSummary(
                year=year,
                postings=len(rows),
                by_tier={t: tiers[t] for t in _TIER_ORDER if tiers[t]},
                waters=tuple(listed),
                counties=len({c for w in water_of.values() for c in w["counties"]}),
                months=tuple(
                    (m, month_posts[m], len(month_waters[m]))
                    for m in range(1, last_month + 1)
                ),
                newest=max(r["date"] for _, r in rows),
                partial=partial,
            )
        )
    return out


def _n(count: int, one: str, many: str) -> str:
    return f"{count:,} {one if count == 1 else many}"


def tier_breakdown(summary: YearSummary) -> str:
    """ "Danger 120, Warning 40, Caution 900 and other levels 2"."""
    parts = []
    for tier, count in summary.by_tier.items():
        label = wording.TIER_LABEL.get(tier, "other levels")
        parts.append(f"{label} {count:,}")
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def year_words(summary: YearSummary, live: bool) -> str:
    """ "in 2025", or "in 2026 so far" for the year the live file is in."""
    return (
        f"in {summary.year} so far"
        if summary.partial and live
        else f"in {summary.year}"
    )


def first_line(summary: YearSummary, file_date: dt.date, live: bool) -> str:
    return (
        f"As of the state's file dated {wording.date_label(file_date)}, "
        f"California's records list {_n(summary.postings, 'advisory posting', 'advisory postings')} "
        f"{year_words(summary, live)} ({tier_breakdown(summary)}), at "
        f"{_n(summary.water_count, 'water', 'waters')} in "
        f"{_n(summary.counties, 'county', 'counties')}."
    )


def caveat(year: int) -> str:
    return (
        "A posting is the state's recommendation for one spot on one date. "
        "A count of postings is not a count of blooms: one bloom can be posted "
        "many times, and reporting and follow-up monitoring are voluntary. "
        f"A water missing from this page is not a finding that it had no bloom in {year}."
    )


HUB_TITLE = "California algae advisories by year"
HUB_CAVEAT = (
    "A count of postings is not a count of blooms. Reporting and follow-up "
    "monitoring are voluntary, and the state's records before 2020 are far "
    "fewer, so these numbers do not show whether blooms grew or shrank from "
    "one year to the next."
)


def page_title(summary: YearSummary, live: bool) -> str:
    from caalgae.site import SITE_NAME, TITLE_MAX, fit

    when = f"{summary.year} so far" if summary.partial and live else str(summary.year)
    waters = _n(summary.water_count, "water", "waters")
    return fit(
        [
            f"California algae advisories in {when}: {waters}",
            f"California algae advisories, {when} | {SITE_NAME}",
            f"California algae advisories, {when}",
        ],
        TITLE_MAX,
    )


def page_description(summary: YearSummary, file_date: dt.date, live: bool) -> str:
    from caalgae.site import DESCRIPTION_MAX, fit

    posts = _n(summary.postings, "advisory posting", "advisory postings")
    waters = _n(summary.water_count, "California water", "California waters")
    when = year_words(summary, live)
    date = wording.date_label(file_date)
    return fit(
        [
            f"The state's records list {posts} at {waters} {when}, by month and "
            f"by water, with each water's highest level. State data dated {date}.",
            f"The state's records list {posts} at {waters} {when}, by month and "
            f"by water. State data dated {date}.",
            f"{posts} at {waters} {when}. State data dated {date}.",
        ],
        DESCRIPTION_MAX,
    )


def _summaries(builder: SiteBuilder) -> tuple[dt.date, list[YearSummary]] | None:
    """The file date and the years, or None when no page would be written:
    no California file on record (nothing to count, and no number goes in
    place of the missing file) or no year with a page."""
    file_day = builder._file_date(STATE)
    if file_day is None:
        return None
    file_date = dt.date.fromisoformat(file_day)
    summaries = summarize(builder.waters, file_date=file_date, place=builder._place)
    if not any(s.has_page for s in summaries):
        return None
    return file_date, summaries


def hub_link(builder: SiteBuilder, enabled: bool) -> dict[str, str] | None:
    """The one line /advisories/ adds while the pages are on and the hub is
    written; None otherwise, so the link never points at a missing page."""
    if not enabled or _summaries(builder) is None:
        return None
    return {"href": HUB_PATH, "text": HUB_TITLE}


def build(builder: SiteBuilder, *, enabled: bool) -> None:
    """Write the hub and each year's page, or nothing when ``enabled`` is
    False."""
    if not enabled:
        return
    found = _summaries(builder)
    if found is None:
        return
    file_date, summaries = found
    outage = builder.unavailable.get(STATE)
    live = outage is None
    banner = (
        wording.unavailable_banner(
            "California",
            outage["since"],
            outage["last_read"],
            what="postings after its last file",
        )
        if outage
        else ""
    )
    from caalgae.site import SITE_NAME, TITLE_MAX, fit

    hub_crumbs = builder._crumbs(
        ("Every open advisory", builder.base_url + "advisories/"),
        (HUB_TITLE, builder.base_url + HUB_PATH),
    )
    paged = [s for s in summaries if s.has_page]
    builder._write(
        HUB_PATH,
        "years.html.jinja",
        title=fit(
            [
                f"{HUB_TITLE}, {paged[-1].year} to {paged[0].year} | {SITE_NAME}",
                f"{HUB_TITLE}, {paged[-1].year} to {paged[0].year}",
                HUB_TITLE,
            ],
            TITLE_MAX,
        ),
        description=(
            "How many advisory postings the state's records list in each year, "
            "and at how many California waters. State data "
            f"dated {wording.date_label(file_date)}."
        ),
        page_title=HUB_TITLE,
        file_date=file_date,
        summaries=summaries,
        live=live,
        outage_banner=banner,
        year_path=year_path,
        min_postings=MIN_POSTINGS,
        hub_caveat=HUB_CAVEAT,
        lastmod=dt.date.fromisoformat(summaries[0].newest),
        breadcrumb=hub_crumbs,
        structured_data={
            "@context": "https://schema.org",
            **builder._breadcrumb_data(hub_crumbs),
        },
    )
    for summary in paged:
        rel = year_path(summary.year)
        crumbs = builder._crumbs(
            (HUB_TITLE, builder.base_url + HUB_PATH),
            (str(summary.year), builder.base_url + rel),
        )
        heading = f"California algae advisories posted in {summary.year}" + (
            " so far" if summary.partial and live else ""
        )
        builder._write(
            rel,
            "year.html.jinja",
            title=page_title(summary, live),
            description=page_description(summary, file_date, live),
            page_title=heading,
            summary=summary,
            first_line=first_line(summary, file_date, live),
            year_caveat=caveat(summary.year),
            month_name=calendar.month_name,
            others=[s for s in paged if s.year != summary.year],
            year_path=year_path,
            hub_path=HUB_PATH,
            outage_banner=banner,
            lastmod=dt.date.fromisoformat(summary.newest),
            breadcrumb=crumbs,
            structured_data={
                "@context": "https://schema.org",
                "@graph": [
                    builder._breadcrumb_data(crumbs),
                    {
                        "@type": "WebPage",
                        "name": heading,
                        "url": builder.base_url + rel,
                        "isBasedOn": builder.common["source"]["dataset_url"],
                    },
                ],
            },
        )
