"""Build the free static site from a validated snapshot.

One page per waterbody (its status, its sites, every record since 2016),
county pages, a page of every open advisory, a page for dog owners, an
about page that states the data's limits, privacy and support pages, a
sitemap, robots.txt and the snapshot itself at ``snapshot/v1.json``.

Every page is plain HTML with relative links, so the build works on any
host and from a local folder. Google Analytics 4 is added only when
``GA4_MEASUREMENT_ID`` is set, and never loads for a browser that sends
Global Privacy Control or Do Not Track (``_ga4.html.jinja``).
"""

from __future__ import annotations

import calendar
import datetime as dt
import json
import math
import re
import shutil
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from importlib import resources
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlsplit

import jinja2

from caalgae import (
    county_adjacency,
    i18n,
    indexnow,
    levels,
    llms,
    newyork,
    oregon,
    where_to_check,
    wording,
)
from caalgae.normalize import CA_COUNTIES, TIER_RANK
from caalgae.snapshot import UNAVAILABLE_INDEX_DAYS, slugify
from caalgae.water_names import display_water

# The product name, the domain and the site's default base URL live here and
# nowhere else in code; tests/test_naming.py checks every other place that
# carries the name (the two Info.plist display names, README, the style sheet
# header, the listing draft) against SITE_NAME.
SITE_NAME = "Lake Notice"
SITE_DOMAIN = "lakenotice.com"
STATE_NAMES = {"CA": "California", "MO": "Missouri"}
STATE_SOURCE = {"CA": "ca-swrcb-fhab", "MO": "mo-dnr-hab"}
DEFAULT_BASE_URL = f"https://{SITE_DOMAIN}/"
# The mark as PNG files, each a multiple of 48 px: the sizes Google Search
# asks for in a site icon (scripts/render_icons.sh renders them from
# templates/mark.svg; templates/_head_icons.html.jinja links them).
ICON_PNG_SIZES = (48, 96, 192)
# The one share image, the picture a link preview shows: the mark and the
# site's name, nothing about any water (scripts/render_share_image.sh). Its
# size is stated in every page's Open Graph tags, so it lives here.
SHARE_IMAGE_FILE = "og-image.png"
SHARE_IMAGE_SIZE = (1200, 630)
# Sitemap staging (owner decision, 2026-10-23). A water page is listed in the
# sitemap and indexable only when the state recorded an advisory for it within
# this many months of the build's data date (``run_date``, never the wall
# clock). Every other water page is still built and linked, with
# ``noindex,follow`` and no canonical, and its body is identical. Most waters
# have one or two state records, so unstaged they are near-copies of each other
# (growth/lake-notice-page-audit-2026-10-23.md). To undo: set this to a number
# that reaches back past 2016, such as 1200, and every water is indexable
# again; the sitemap and the robots tags both follow this one value.
INDEX_WINDOW_MONTHS = 24
# A water outside that window is still indexable when the state has published
# at least this many records for it (DECISIONS 0016). The audit's thin pages
# were the ones with one or two records, 85 to 92% template; a page with five
# or more has its own history table. On the 2026-11-03 snapshot this adds 118
# waters (Salton Sea, Trinity Lake, Lake Merced, Lake Natoma and others) to
# the 308 the window keeps. To undo: set it to a number no water reaches,
# such as 100000.
INDEX_MIN_RECORDS = 5
# New York's yearly bloom history (docs/DECISIONS.md 0020): a separate section
# at /state/ny/, history only, built from the pinned cache in data/ny/. ON since
# DECISIONS 0021, at the first stage of the rollout: NY_INDEX_LIMIT = 50, so
# only the 50 waters with the deepest history may be indexed. After about three
# weeks of Search Console, set the limit to None so every water over the
# thin-page threshold may be. Pages under the threshold, or past the limit, are
# built with noindex and kept out of the sitemap. Off again: set
# NY_HISTORY_ENABLED to False; nothing else changes.
NY_HISTORY_ENABLED = True
NY_INDEX_LIMIT: int | None = 50


# Search results show about 60 characters of a title and 155 of a
# description; longer ones are cut mid-phrase. Every page is held to both.
TITLE_MAX = 60
DESCRIPTION_MAX = 155


def fit(candidates: list[str], limit: int) -> str:
    """The first candidate within ``limit``; failing that, the last one cut at
    a word boundary with an ellipsis, so a very long name still fits."""
    for candidate in candidates:
        if len(candidate) <= limit:
            return candidate
    last = candidates[-1]
    return last[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,:;|-") + "\u2026"


def dated_water_title(
    name: str, county: str | None, status: dict[str, Any] | None
) -> str | None:
    """The dated form of a water page title (DECISIONS 0018): the name, then
    the headline's level and its last posted date. None when the status is
    not an advisory or no dated form fits TITLE_MAX. "last posted" is dropped
    before the word "algae" or the date is."""
    if not status or not wording.title_status(status):
        return None
    where = f"{name}, {county} County" if county else name
    short = f"{name}, {county}" if county else name
    posted = wording.title_status(status)
    dated = wording.title_status(status, short=True)
    candidates = [
        f"{where} toxic algae: {posted}",
        f"{where} algae: {posted}",
        f"{where} algae: {dated}",
        f"{where}: {dated}",
        f"{short}: {dated}",
    ]
    return next((c for c in candidates if len(c) <= TITLE_MAX), None)


def water_title(
    name: str, county: str | None, status: dict[str, Any] | None = None
) -> str:
    """A waterbody page title of at most TITLE_MAX characters. ``county`` is
    passed only when another water in the same state has the same name, so two
    "Bear Creek" pages never share a title.

    A water with an advisory leads with its name, then the headline's level
    and its last posted date (``dated_water_title``), because that is what
    a search for "<water> algae" asks (DECISIONS 0018). Any other status gets
    no status in the title: "recommends no advisory" needs its not-a-finding
    sentence next to it (0002), and a title has no room for one. A name too
    long for the status falls back to the plain title, never a cut date.
    SiteBuilder may drop the county from a shared name's title when only that
    keeps the date and the title stays unique (0048)."""
    where = f"{name}, {county} County" if county else name
    short = f"{name}, {county}" if county else name
    tail = f" | {SITE_NAME}"
    plain = [
        f"{where} toxic algae advisories{tail}",
        f"{where} algae advisories{tail}",
        f"{short} algae advisories{tail}",
        f"{short}{tail}",
        f"{name}{tail}",
    ]
    return dated_water_title(name, county, status) or fit(plain, TITLE_MAX)


def unique_water_titles(
    waters: list[dict[str, Any]], shared: Callable[[dict[str, Any]], bool]
) -> dict[str, str]:
    """Every water page's title, by water id (DECISIONS 0048).

    A shared name carries its county (0009). When that makes every dated form
    too long, the page lost its level and date ("Big Bear Lake, San
    Bernardino algae advisories"), so a search for "<water> algae" saw no
    answer. Such a page now takes the dated title without the county, but
    only when no other page in the build would have the same title; if two
    would, both keep the plain county title. The page's first sentence still
    names the county. A name that starts "Unnamed" says nothing without its
    county, so it keeps it."""
    titles: dict[str, str] = {}
    dropped: dict[str, str] = {}
    for water in waters:
        county = SiteBuilder._county_label(water) if shared(water) else None
        titles[water["id"]] = water_title(water["name"], county, water["status"])
        if (
            county
            and not water["name"].casefold().startswith("unnamed")
            and dated_water_title(water["name"], county, water["status"]) is None
        ):
            alt = dated_water_title(water["name"], None, water["status"])
            if alt:
                dropped[water["id"]] = alt
    counts = Counter({**titles, **dropped}.values())
    for wid, alt in dropped.items():
        if counts[alt] == 1:
            titles[wid] = alt
    return titles


def unavailable_title(name: str, state_name: str, since: str) -> str:
    """The title of a water page while its state's data is unavailable
    (DECISIONS 0024): the gap and its date, never a status."""
    when = wording.date_label(since)
    tail = f": unavailable since {when}"
    room = TITLE_MAX - len(tail)
    short = name if len(name) <= room else fit([name], room)
    return fit(
        [
            f"{name} algae: {state_name} data unavailable since {when}",
            f"{name}: {state_name} data unavailable since {when}",
            f"{name}: data unavailable since {when}",
            f"{name}: no current data since {when}",
            # A name too long for any of these is cut; the date never is.
            f"{short}{tail}",
        ],
        TITLE_MAX,
    )


def unavailable_description(
    name: str, state_name: str, since: str, scope: str = "its"
) -> str:
    when = wording.date_label(since)
    return fit(
        [
            f"{name}: {state_name}'s algae data has been unavailable since {when}, "
            f"so {scope} current status is unknown. Check the state's map before you go.",
            f"{name}: {state_name}'s algae data has been unavailable since {when}.",
            f"{state_name} algae data unavailable since {when}.",
        ],
        DESCRIPTION_MAX,
    )


def water_description(
    name: str,
    place: str | None,
    headline: str,
    file_date: str | None = None,
    advisory: bool = True,
) -> str:
    """A waterbody page description of at most DESCRIPTION_MAX characters.
    The status and its date come first and are never the part that is cut.

    A status that is not an advisory carries the same not-a-finding sentence
    as the page's first line (0002), in every candidate: a search snippet is
    quoted on its own. The date of the state's file follows when it fits
    (0018); without one, nothing is put in its place."""
    # A place the name already carries ("Lake Havasu (Arizona)") is not repeated.
    if place and f"({place})" in name:
        place = None
    lead = f"{name}, {place}: " if place else f"{name}: "
    answer = headline if advisory else f"{headline} {wording.NOT_A_FINDING}"
    dated = (
        [f"From the state's data dated {wording.date_label(file_date)}."]
        if file_date
        else []
    )
    extras = [
        " ".join(["", *dated, "Every state advisory record since 2016."]),
        " ".join(["", *dated, "State records since 2016."]),
        " ".join(["", *dated]),
        " Every state advisory record since 2016.",
        "",
    ]
    return fit(
        [*(f"{lead}{answer}{extra}" for extra in extras), f"{name}: {answer}", answer],
        DESCRIPTION_MAX,
    )


def _waters(count: int) -> str:
    return f"{count} water" if count == 1 else f"{count} waters"


def county_title(county: str, with_advisory: int, total: int) -> str:
    """A county page title of at most TITLE_MAX characters.

    A county where some water's latest record is an advisory says how many,
    out of the waters on record, because a county search ("<county> county
    lake algae") is asking whether anything is posted there. It is the same
    count as the county index's "Latest record is an advisory" column and the
    page's first line. A county with none keeps the plain title: "0 of 2
    waters" in a title, without the not-a-finding sentence beside it, would
    read as an all-clear (DECISIONS 0002)."""
    tail = f" | {SITE_NAME}"
    plain = [
        f"{county} County lake toxic algae advisories{tail}",
        f"{county} County algae advisories{tail}",
    ]
    if with_advisory > 0:
        share = f"{with_advisory} of {_waters(total)}"
        for candidate in (
            f"{county} County lake algae advisories: {share}",
            f"{county} County algae advisories: {share}",
        ):
            if len(candidate) <= TITLE_MAX:
                return candidate
    return fit(plain, TITLE_MAX)


def county_count_line(
    county: str, with_advisory: int, total: int, file_date: str | None
) -> str:
    """The county page's count sentence, which its description also leads
    with. Nothing is said about a county with no advisory on record beyond
    the table itself."""
    if with_advisory <= 0:
        return ""
    lead = (
        f"{with_advisory} of the {_waters(total)} in {county} County "
        + (
            "has an advisory as its"
            if with_advisory == 1
            else "have an advisory as their"
        )
        + " latest state record"
        if total != 1
        else f"The one water in {county} County has an advisory as its latest "
        "state record"
    )
    when = (
        f", in the state's data dated {wording.date_label(file_date)}"
        if file_date
        else ""
    )
    return f"{lead}{when}."


def county_description(
    county: str, with_advisory: int, total: int, file_date: str | None
) -> str:
    """A county page description of at most DESCRIPTION_MAX characters."""
    plain = (
        f"Toxic algae advisory status and history for {total} "
        f"lakes and rivers in {county} County, California."
    )
    line = county_count_line(county, with_advisory, total, file_date)
    if not line:
        return plain
    return fit(
        [
            f"{line} An advisory stays listed until the state records an end.",
            line,
            plain,
        ],
        DESCRIPTION_MAX,
    )


# State pages whose title, description and first line count the waters with
# an advisory as their latest record, the way county pages do (DECISIONS
# 0041). Missouri only: /state/mo/ is the page the owner asked to change, and
# /state/ca/ keeps its launch title and description. To widen, add "CA".
STATE_COUNTED = frozenset({"MO"})


def state_title(name: str, with_advisory: int, total: int) -> str:
    """A state page title of at most TITLE_MAX characters.

    With an advisory on record it keeps the launch title's words and adds
    how many waters have one as their latest record, out of the waters on
    record: the count the page's first line and its table carry. Without one
    it is the launch title: "0 of 225 waters", with no room for the
    not-a-finding sentence, would read as an all-clear (DECISIONS 0002)."""
    tail = f" | {SITE_NAME}"
    if with_advisory > 0:
        share = f"{with_advisory} of {_waters(total)}"
        for candidate in (
            f"{name} lake algae advisories: {share}",
            f"{name} algae advisories: {share}",
        ):
            if len(candidate) <= TITLE_MAX:
                return candidate
    return fit(
        [f"{name} lake algae advisories{tail}", f"{name} algae advisories{tail}"],
        TITLE_MAX,
    )


def state_count_line(
    name: str,
    with_advisory: int,
    total: int,
    file_date: str | None,
    algae: str = "toxic algae",
) -> str:
    """The state page's count sentence, which its description also leads
    with. Empty for a state with no advisory on record, as on a county page:
    the table says the rest."""
    if with_advisory <= 0:
        return ""
    if total == 1:
        lead = f"The one water in {name} has a {algae} advisory as its"
    elif with_advisory == 1:
        lead = f"1 of the {_waters(total)} in {name} has a {algae} advisory as its"
    else:
        lead = (
            f"{with_advisory} of the {_waters(total)} in {name} have a {algae} "
            "advisory as their"
        )
    when = (
        f", in the state's data dated {wording.date_label(file_date)}"
        if file_date
        else ""
    )
    return f"{lead} latest state record{when}."


def state_description(
    name: str, with_advisory: int, total: int, file_date: str | None
) -> str:
    """A state page description of at most DESCRIPTION_MAX characters: the
    count sentence, naming harmful algal blooms too when that fits, or the
    launch description for a state with no advisory on record."""
    plain = (
        f"Toxic algae advisory status and history for {total} "
        f"lakes and rivers in {name}, from the state's own records."
    )
    if with_advisory <= 0:
        return plain
    return fit(
        [
            state_count_line(
                name,
                with_advisory,
                total,
                file_date,
                algae="toxic algae (harmful algal bloom)",
            ),
            state_count_line(name, with_advisory, total, file_date),
            plain,
        ],
        DESCRIPTION_MAX,
    )


def _listed_counts(waters: list[dict[str, Any]]) -> dict[str, int] | None:
    """How many listed waters each state has, in STATE_NAMES order, only when
    the counted form applies (DECISIONS 0032, 2026-11-15): two or more states
    each list at least one water, and every listed water is in one of them,
    so the total is the length of the page's table. Otherwise None, and the
    title and description keep the wording they had before."""
    counts = Counter(w["state"] for w in waters)
    named = {state: counts[state] for state in STATE_NAMES if counts[state]}
    if len(named) < 2 or sum(named.values()) != len(waters):
        return None
    return named


def _oldest_file_date(
    states: Iterable[str], file_dates: dict[str, str | None]
) -> str | None:
    """The oldest of the listed states' file dates, so "the states' data
    dated <date>" never claims a state's data is newer than it is. None when
    any listed state has no file date."""
    dates = [file_dates.get(state) for state in states]
    if not dates or any(d is None for d in dates):
        return None
    return min(d for d in dates if d is not None)


def advisories_description(
    waters: list[dict[str, Any]], file_dates: dict[str, str | None] | None = None
) -> str:
    """The advisory list's description: how many waters it lists, by state,
    the same waters the page's table lists. Missouri waters are on the page,
    so the description names them rather than calling the list California's.

    With two or more states listed and each state's file date known, it
    ends with the oldest of those dates (DECISIONS 0032, 2026-11-15):
    "477 California and 47 Missouri lakes and rivers whose latest state
    record is a toxic algae advisory, from the states' data dated Nov 13,
    2026." Any other build keeps the earlier wording below."""
    counts = Counter(w["state"] for w in waters)
    parts = [
        f"{counts[state]} {name}"
        for state, name in STATE_NAMES.items()
        if counts[state]
    ]
    if not parts:
        return (
            "Lakes and rivers whose latest state record is a toxic algae "
            "advisory, with its level and date."
        )
    lead = " and ".join(parts)
    earlier = [
        f"{lead} lakes and rivers whose latest state record is a toxic algae "
        "advisory, with its level and date, including old ones with no "
        "recorded end.",
        f"{lead} lakes and rivers whose latest state record is a toxic algae "
        "advisory, with its level and date.",
    ]
    listed = _listed_counts(waters)
    when = _oldest_file_date(listed, file_dates or {}) if listed else None
    dated = (
        [
            # Leads with what a search for one water's name finds here
            # (DECISIONS 0032, 2026-11-25 read).
            f"Level and date by lake: {lead} waters whose latest state record "
            f"is a toxic algae advisory, in state data dated "
            f"{wording.date_label(when)}.",
            f"{lead} lakes and rivers whose latest state record is a toxic "
            f"algae advisory, from the states' data dated "
            f"{wording.date_label(when)}.",
        ]
        if when
        else []
    )
    return fit([*dated, *earlier], DESCRIPTION_MAX)


def state_list(states: Iterable[str]) -> str:
    """State codes as names in STATE_NAMES order: "California",
    "California and Missouri", "California, Missouri and ..."."""
    present = set(states)
    names = [name for code, name in STATE_NAMES.items() if code in present]
    if len(names) <= 1:
        return "".join(names)
    return f"{', '.join(names[:-1])} and {names[-1]}"


def home_title(states: Iterable[str]) -> str:
    """The home page title, naming every state whose data is live in this
    build (DECISIONS 0032). California alone keeps the title it has had
    since launch; a state is named only while its waters are in the
    snapshot, so an empty or dropped Missouri source drops the name too."""
    where = state_list(states) or "California"
    # With two or more states the title leads with what the page lists first,
    # the newest advisories (DECISIONS 0032, 2026-11-25 read). California
    # alone keeps the launch title.
    newest = (
        [f"Newest toxic algae advisories: {where} lakes"] if " and " in where else []
    )
    return fit(
        [
            *newest,
            f"{where} lake toxic algae advisories by date | {SITE_NAME}",
            f"{where} toxic algae advisories by date",
            f"{where} algae advisories by date",
        ],
        TITLE_MAX,
    )


def home_description(
    states: Iterable[str], file_dates: dict[str, str | None] | None = None
) -> str:
    """The home page description, naming the same states as its title.
    "Since 2016" is California's span only, so a build with another state
    says "history" without a year.

    With two or more states and each one's file date known, it names the
    list the page opens with and dates it by the oldest of those files
    (DECISIONS 0032, 2026-11-25 read), so it never says a state's data is
    newer than it is. Any other build keeps the earlier wording."""
    states = list(states)
    where = state_list(states) or "California"
    span = " since 2016" if where == "California" else ""
    named = [state for state in STATE_NAMES if state in set(states)]
    when = _oldest_file_date(named, file_dates or {}) if len(named) >= 2 else None
    dated = (
        [
            f"Advisories posted in the last {wording.RECENT_DAYS} days at "
            f"{where} lakes and rivers, from the states' data dated "
            f"{wording.date_label(when)}, with each lake's history."
        ]
        if when
        else []
    )
    return fit(
        [
            *dated,
            f"Toxic algae (harmful algal bloom) advisories at {where} lakes "
            f"and rivers, newest first, with each lake's history{span} for "
            "swimmers and dogs.",
            f"Toxic algae advisories at {where} lakes and rivers, newest "
            f"first, with each lake's history{span}.",
        ],
        DESCRIPTION_MAX,
    )


def advisories_title(waters: list[dict[str, Any]]) -> str:
    """The advisory list's title, naming the states its table lists, the
    same states its description counts (DECISIONS 0032).

    With two or more states listed it leads with the number of waters the
    table lists (2026-11-15): "Toxic algae advisories: 524 California and
    Missouri waters". One state, or none, keeps the earlier title."""
    where = state_list(w["state"] for w in waters) or "California"
    listed = _listed_counts(waters)
    counted = (
        [
            # By lake first: the queries this page shows for are water names
            # (DECISIONS 0032, 2026-11-25 read).
            f"Algae advisories by lake: {sum(listed.values())} {where} waters",
            f"Toxic algae advisories: {sum(listed.values())} {where} waters",
        ]
        if listed
        else []
    )
    return fit(
        [
            *counted,
            f"All {where} toxic algae advisories on file | {SITE_NAME}",
            f"All {where} toxic algae advisories on file",
            f"{where} toxic algae advisories on file",
        ],
        TITLE_MAX,
    )


# Lake Notice's own GA4 web stream (property 561648146, "Lake Notice", created
# 2026-10-31 in the ChelseaKR account; DECISIONS 0007). Set, every page carries
# the tag and the privacy page describes it; empty, no page loads any script
# and the privacy page says nothing is collected. Never copy another
# product's id here: it would mix this site's visits into that property
# (tests/test_site.py checks this one against the portfolio's other ids).
GA4_MEASUREMENT_ID = "G-75YLGQKDHG"
# Amazon Associates dog-gear links (docs/DECISIONS.md 0013, narrowed by 0029).
# Website only, and only on the Dogs and algae page (/dogs/): never on a lake,
# county, state or any other page, and never in the iOS app, which has no web
# view. The one config value is the tracking id below: Lake Notice's own
# Associates id, lakenotice-20, never Trout Truck's. Empty, the gear block and
# the privacy paragraph render nothing and no Amazon URL is built anywhere.
# Never a home toxin test kit: a negative strip is not safety, and nothing here
# may imply that gear makes algae exposure any less of a risk
# (tests/test_site_affiliate.py fails on test-kit or safety wording in the
# categories or in a built page).
AMAZON_ASSOCIATE_TAG = "lakenotice-20"
AMAZON_SEARCH_URL = "https://www.amazon.com/s"
# Amazon's required wording, byte for byte: do not paraphrase it.
AMAZON_ASSOCIATE_DISCLOSURE = "As an Amazon Associate I earn from qualifying purchases."
AFFILIATE_LINK_REL = "sponsored nofollow noopener"
# The Ko-fi tip link in the footer (docs/DECISIONS.md 0043): the one money
# surface besides the dogs page's gear links. Footer only, on every page that
# extends base.html.jinja, and never in the iOS app, which has no web view.
# A plain link that opens in the same tab (0043 addendum, 2026-11-17; no
# target, so no rel): no Ko-fi script, image or widget, nothing loaded until
# it is pressed, and no click tracking. The address is Chelsea's Ko-fi page, sent
# 2026-11-17, and it lives here and nowhere else. Empty,
# the footer line is gone from every page. Judged on 2027-05-31: under $20 in
# tips by then, it comes out. Never tie the ask to an advisory, a lake, a dog
# or anyone's safety (tests/test_site_tip.py holds the words).
KOFI_URL = "https://ko-fi.com/chelseakr"
TIP_LEAD = wording.TIP_LEAD.format(site_name=SITE_NAME)
TIP_LINK_TEXT = wording.TIP_LINK_TEXT
# Label, the search terms, then the line tying the item to the dogs page's own
# advice (DOG_ADVICE and "At the water"). Generic searches, not products, so
# nothing goes stale and the page states no price, rating or "best" claim.
GEAR_CATEGORIES: tuple[tuple[str, str, str], ...] = (
    ("Portable dog water bottle", "portable dog water bottle",
     "Bring fresh drinking water so your dog does not drink from the lake."),
    ("Collapsible dog water bowl", "collapsible dog water bowl",
     "Something to pour that fresh water into, away from the shore."),
    ("Long dog leash", "long dog leash",
     "Keep your dog out of the water and away from scum on the shore where "
     "an advisory is on file or the water looks green, blue-green or scummy."),
    ("Portable dog rinse bottle", "portable dog rinse shower bottle",
     "If your dog does go in, rinse it off with fresh water you brought."),
    ("Dog drying towel", "dog drying towel",
     "Dry its coat after the rinse, and do not let it lick its coat."),
)  # fmt: skip
# How each state's agency is named in the non-endorsement sentence.
AGENCY_GEAR_NAME = {"CA": "the Water Board", "MO": "Missouri DNR"}


def amazon_search_url(terms: str) -> str:
    """An Amazon search URL for ``terms`` carrying the associate tag."""
    return f"{AMAZON_SEARCH_URL}?{urlencode({'k': terms, 'tag': AMAZON_ASSOCIATE_TAG})}"


def gear_links() -> list[dict[str, str]]:
    """The gear block's links; none at all while the tag is empty."""
    if not AMAZON_ASSOCIATE_TAG:
        return []
    return [
        {"label": label, "url": amazon_search_url(terms), "why": why}
        for label, terms, why in GEAR_CATEGORIES
    ]


def gear_endorsement(state: str | None = None) -> str:
    """The sentence that keeps a commercial link from implying that the agency
    whose data the page shows endorses it. With no state, it names both."""
    if state is None:
        return (
            f"The links are {SITE_NAME}'s, not the Water Board's or Missouri "
            "DNR's, and neither agency endorses them or Amazon."
        )
    agency = AGENCY_GEAR_NAME[state]
    return (
        f"The links are {SITE_NAME}'s, not {agency}'s, and {agency} does not "
        "endorse them or Amazon."
    )


GA4_DENIED_REGIONS = [
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR",
    "HU", "IS", "IE", "IT", "LV", "LI", "LT", "LU", "MT", "NL", "NO", "PL",
    "PT", "RO", "SK", "SI", "ES", "SE", "GB", "CH",
]  # fmt: skip


def _env() -> jinja2.Environment:
    env = jinja2.Environment(
        loader=jinja2.PackageLoader("caalgae", "templates"),
        autoescape=jinja2.select_autoescape(["html", "jinja", "xml"]),
        undefined=jinja2.StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["date"] = wording.date_label
    env.globals.update(
        headline=wording.headline,
        last_updated=wording.last_updated,
        caveat=wording.caveat,
        level_name=wording.level_name,
        newer_posting=wording.newer_posting,
        older_higher=wording.older_higher,
        dog_answer=wording.dog_answer,
        list_row=wording.list_row,
        list_caveat=wording.LIST_CAVEAT,
        guidance=wording.LEVEL_GUIDANCE,
        guidance_for=wording.guidance_for,
        cells_label=wording.cells_label,
        satellite_explainer=wording.SATELLITE_EXPLAINER,
        dog_advice=wording.DOG_ADVICE,
        human_advice=wording.HUMAN_ADVICE,
        unavailable_status=wording.unavailable_status,
        unavailable_history_heading=wording.unavailable_history_heading,
        unavailable_dog_answer=wording.unavailable_dog_answer,
        row_date=wording.row_date,
        not_medical_advice=wording.NOT_MEDICAL_ADVICE,
        # The footer's Ko-fi line (0043); None turns it off. Read when the
        # environment is built, so a test can switch it with site.KOFI_URL.
        tip=_tip(),
    )
    return env


def _tip() -> dict[str, str] | None:
    if not KOFI_URL:
        return None
    return {
        "url": KOFI_URL,
        "lead": TIP_LEAD,
        "link_text": TIP_LINK_TEXT,
    }


def _advisory_sort(water: dict[str, Any]) -> tuple[str, int, str]:
    s = water["status"]
    newest = wording.newest_posted(water) or ""
    return (newest, TIER_RANK.get(s["tier"] or "", 0), water["name"])


def months_before(day: dt.date, months: int) -> dt.date:
    """``day`` minus ``months`` calendar months, the day clamped to the month."""
    index = day.year * 12 + (day.month - 1) - months
    year, month = divmod(index, 12)
    last = calendar.monthrange(year, month + 1)[1]
    return dt.date(year, month + 1, min(day.day, last))


def is_indexable(
    water: dict[str, Any],
    run_date: dt.date,
    months: int,
    min_records: int | None = None,
) -> bool:
    """True when the state's last advisory for this water falls within
    ``months`` months before ``run_date``, or when the state has published at
    least ``min_records`` records for it (INDEX_MIN_RECORDS by default)."""
    floor = INDEX_MIN_RECORDS if min_records is None else min_records
    if len(water.get("records", [])) >= floor:
        return True
    last = water["status"].get("last_advisory")
    if not last:
        return False
    return dt.date.fromisoformat(last) >= months_before(run_date, months)


def water_lastmod(water: dict[str, Any]) -> dt.date | None:
    """The newest date this water's page shows: its records (the history
    table), its status's last-posted date and its last advisory. None when the
    water has no dated record. Never the wall clock or the build date."""
    days = [r["date"] for r in water["records"]]
    for key in ("posted", "last_advisory"):
        if water["status"].get(key):
            days.append(water["status"][key])
    return max(map(dt.date.fromisoformat, days), default=None)


# Matching names nearby. The state's file sometimes lists one water as two or
# more entries: under two counties (Lake Tulloch), with a stray suffix ("Big
# bear lake ca") or with the words swapped ("Lake Crowley"). Identity stays
# as DECISIONS 0009 defines it; a water page only links to entries whose names
# match its own and whose centers lie within this distance, with each entry's
# own status, so a visitor who lands on one entry sees the others. Names that
# start "Unnamed" never match. On the 2026-10-29 snapshot this puts the
# section on 56 water pages (Big Bear Lake, Lake Tulloch, Crowley Lake, Clear
# Lake, Lake Havasu and others); the page says "may be the same water", never
# that it is.
SAME_NAME_NEARBY_MILES = 6
_NAME_WORD = re.compile(r"[a-z0-9]+")
_STATE_SUFFIXES = {"ca", "california", "mo", "missouri"}
_EARTH_RADIUS_MILES = 3958.8


def name_key(name: str) -> tuple[str, ...]:
    """A water's name as a sorted tuple of words, without a trailing state
    word, so "Lake Crowley" matches "Crowley Lake" and "Big bear lake ca"
    matches "Big Bear Lake". Empty for a name that cannot be matched."""
    words = _NAME_WORD.findall(name.casefold())
    while words and words[-1] in _STATE_SUFFIXES:
        words.pop()
    if not words or words[0] == "unnamed":
        return ()
    return tuple(sorted(words))


def miles_between(a: dict[str, float], b: dict[str, float]) -> float:
    """Great-circle distance between two ``{"lat", "lon"}`` points, in miles."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * _EARTH_RADIUS_MILES * math.asin(math.sqrt(h))


def same_name_nearby(waters: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """For each water id, the other waters in the same state whose names match
    (``name_key``) and whose centers are within SAME_NAME_NEARBY_MILES. A water
    with no center is never matched."""
    groups: dict[tuple[str, tuple[str, ...]], list[dict[str, Any]]] = defaultdict(list)
    for water in waters:
        key = name_key(water["name"])
        if key and water.get("center"):
            groups[(water["state"], key)].append(water)
    nearby: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for group in groups.values():
        for i, a in enumerate(group):
            for b in group[i + 1 :]:
                if miles_between(a["center"], b["center"]) <= SAME_NAME_NEARBY_MILES:
                    nearby[a["id"]].append(b)
                    nearby[b["id"]].append(a)
    return {
        wid: sorted(others, key=lambda w: (w["name"].casefold(), w["id"]))
        for wid, others in nearby.items()
    }


# Winter records (DECISIONS 0028). "Winter" is November through February
# (wording.WINTER_MONTHS). A winter is named by its two years: the 2025-26
# winter runs from 2025-11-01 up to 2026-03-01. Records withdrawn from the
# state's file stay in the history table but are not counted here.
_MONTH_KEYS = {11: "november", 12: "december", 1: "january", 2: "february"}


def winter_of(day: dt.date) -> int | None:
    """The year a winter starts in, for a day inside one; else None."""
    if day.month in (11, 12):
        return day.year
    if day.month in (1, 2):
        return day.year - 1
    return None


def winter_label(start_year: int) -> str:
    return f"November {start_year} through February {start_year + 1}"


def last_whole_winter(run_date: dt.date) -> int:
    """The start year of the most recent winter that ended on or before
    ``run_date`` (a winter ends on March 1)."""
    return run_date.year - 1 if run_date.month >= 3 else run_date.year - 2


def _counted(water: dict[str, Any]) -> list[dict[str, Any]]:
    return [r for r in water["records"] if not r.get("removed_from_source")]


def state_months(
    waters: Iterable[dict[str, Any]], *, advisories_only: bool
) -> dict[str, Any] | None:
    """Records per calendar month across ``waters`` (one state's), all years
    together: the four winter months by name, the peak month and its count,
    and how many of the 12 months have any. None when there is no record."""
    counts: Counter[int] = Counter()
    for water in waters:
        for r in _counted(water):
            if advisories_only and r["tier"] not in TIER_RANK:
                continue
            counts[dt.date.fromisoformat(r["date"]).month] += 1
    if not counts:
        return None
    peak = max(range(1, 13), key=lambda m: (counts[m], -m))
    return {
        **{key: counts[m] for m, key in _MONTH_KEYS.items()},
        "peak": counts[peak],
        "peak_month": calendar.month_name[peak],
        "months_with": sum(1 for m in range(1, 13) if counts[m]),
    }


def winter_record(
    water: dict[str, Any], run_date: dt.date, months: dict[str, Any] | None
) -> dict[str, Any] | None:
    """What a water's "Winter records" section says, from its own records.

    ``kind`` is one of:

    - ``advisories``: the state posted advisory records here in winter. The
      count, the latest winter posting (its level and date together, 0017),
      last whole winter's count, and one row per winter that has any.
    - ``no_advisory_level``: winter records, none at an advisory level.
    - ``absent``: no record in any winter since the water's records begin,
      and they begin by the start of the last whole winter, so that is a fact
      about a covered record. ``state_months`` carries the state's own counts
      for the not-a-finding sentence.
    - ``uncovered``: the records begin after that, so they cannot say.

    None for a water with no counted record, or ``absent`` without the
    state's month counts (nothing is put in their place)."""
    records = _counted(water)
    if not records:
        return None
    first = min(r["date"] for r in records)
    winter = [
        r for r in records if winter_of(dt.date.fromisoformat(r["date"])) is not None
    ]
    advisories = [r for r in winter if r["tier"] in TIER_RANK]
    if advisories:

        def key(r: dict[str, Any]) -> tuple[str, int]:
            return (r["date"], TIER_RANK[r["tier"]])

        latest = max(advisories, key=key)
        by_winter: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for r in advisories:
            year = winter_of(dt.date.fromisoformat(r["date"]))
            if year is not None:
                by_winter[year].append(r)
        rows = []
        for year in sorted(by_winter, reverse=True):
            group = by_winter[year]
            top = max(group, key=lambda r: (TIER_RANK[r["tier"]], r["date"]))
            rows.append(
                {
                    "label": winter_label(year),
                    "count": len(group),
                    "highest": wording.level_name(top),
                    "last_date": max(r["date"] for r in group),
                }
            )
        last_year = last_whole_winter(run_date)
        last = by_winter.get(last_year)
        return {
            "kind": "advisories",
            "count": len(advisories),
            "latest": {
                "date": latest["date"],
                "tier": latest["tier"],
                "level": latest["level"],
            },
            "last_winter": (
                {
                    "label": winter_label(last_year),
                    "count": len(last),
                    "last_date": max(r["date"] for r in last),
                }
                if last
                else None
            ),
            "winters": rows,
        }
    if winter:
        return {"kind": "no_advisory_level", "any_count": len(winter)}
    covered = first <= f"{last_whole_winter(run_date)}-11-01"
    if not covered:
        return {"kind": "uncovered", "first": first}
    if months is None:
        return None
    return {"kind": "absent", "first": first, "state_months": months}


# Trout Truck links (DECISIONS 0026). A CA water page links to the same water's
# page on Trout Truck, Chelsea's other free site, only when a reviewed pair in
# pipeline/data/trout_truck_pairs.json names it; there is no fuzzy match at
# build time, and no footer or sitewide link. The page links Trout Truck's page
# and nothing else: no planting week, date or count is copied here, because
# those go stale on Trout Truck's schedule, not this one. A pair is dropped
# when its Lake Notice id is gone from the snapshot or its Trout Truck path is
# gone from trout_truck_pages.json (read from Trout Truck's committed
# snapshot by scripts/trout_truck_pages.py), so the site never links a dead
# page. Plain links: no tag, no tracking parameter, no rel="sponsored"
# (nothing is paid); GA4's enhanced measurement already counts outbound clicks.
TROUT_TRUCK_URL = "https://trouttruck.com"
_DATA_DIR = Path(__file__).resolve().parents[2] / "data"
TROUT_TRUCK_PAIRS_FILE = _DATA_DIR / "trout_truck_pairs.json"
TROUT_TRUCK_PAGES_FILE = _DATA_DIR / "trout_truck_pages.json"
TROUT_TRUCK_KINDS = frozenset({"lake", "stream"})
_TT_PATH = re.compile(r"/water/[a-z0-9]+(?:-[a-z0-9]+)*/")


def trout_truck_links(
    pairs: list[dict[str, Any]],
    tt_paths: Iterable[str],
    water_ids: Iterable[str],
) -> dict[str, dict[str, str]]:
    """Each Lake Notice water id with a live pair, mapped to its Trout Truck
    page (``url``, ``name``, ``kind``). A row whose Lake Notice id or Trout
    Truck path is gone is dropped; a malformed row or a water paired twice is
    an error, because the file is hand-reviewed and a typo must not ship."""
    live_tt = set(tt_paths)
    live_ln = set(water_ids)
    links: dict[str, dict[str, str]] = {}
    for row in pairs:
        ln_id, path, name, kind = (
            row["ln_id"],
            row["tt_path"],
            row["tt_name"],
            row["kind"],
        )
        if kind not in TROUT_TRUCK_KINDS or not _TT_PATH.fullmatch(path) or not name:
            raise ValueError(f"trout_truck_pairs.json: bad row {row!r}")
        if ln_id in links:
            raise ValueError(f"trout_truck_pairs.json: {ln_id} is paired twice")
        if ln_id in live_ln and path in live_tt:
            links[ln_id] = {"url": TROUT_TRUCK_URL + path, "name": name, "kind": kind}
    return links


def load_trout_truck_links(water_ids: Iterable[str]) -> dict[str, dict[str, str]]:
    pairs = json.loads(TROUT_TRUCK_PAIRS_FILE.read_text("utf-8"))["pairs"]
    pages = json.loads(TROUT_TRUCK_PAGES_FILE.read_text("utf-8"))["paths"]
    return trout_truck_links(pairs, pages, water_ids)


# Also listed under another county (DECISIONS 0034). The state's file lists
# some waters once per county: Lake Tahoe under El Dorado and Placer, the
# South Fork Eel River under Humboldt and Mendocino. Their centers are farther
# apart than SAME_NAME_NEARBY_MILES, so "Matching names nearby" misses them
# and the pages compete with each other in search. A pair is linked when its
# names match (``name_key``), its counties touch (share a county or a border,
# ``county_adjacency``) and its centers are within the cap below. Rivers and
# other long waters reach farther than lakes and creeks, whose names repeat
# across neighboring counties for different waters (two Horseshoe Lakes 67
# miles apart, two Rock Creeks 80 miles apart). Pairs that "Matching names
# nearby" already links are left to it. Detected from the data, never a list
# of names.
SPLIT_COUNTY_MILES = 30
SPLIT_COUNTY_LONG_MILES = 120
_LONG_WATER_WORDS = frozenset({"river", "bay", "sea", "ocean", "slough", "strait"})


def split_county_miles(name: str) -> int:
    """The distance cap for a water's name: longer for a river or bay."""
    return (
        SPLIT_COUNTY_LONG_MILES
        if _LONG_WATER_WORDS & set(name_key(name))
        else SPLIT_COUNTY_MILES
    )


def also_listed(
    waters: list[dict[str, Any]], nearby: dict[str, list[dict[str, Any]]]
) -> dict[str, list[dict[str, Any]]]:
    """For each water id, the other entries for what may be the same water
    listed under another county. Symmetric: if A lists B, B lists A."""
    groups: dict[tuple[str, tuple[str, ...]], list[dict[str, Any]]] = defaultdict(list)
    for water in waters:
        key = name_key(water["name"])
        if key and water.get("center") and water["counties"]:
            groups[(water["state"], key)].append(water)
    found: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for group in groups.values():
        for i, a in enumerate(group):
            for b in group[i + 1 :]:
                if set(a["counties"]) == set(b["counties"]):
                    continue
                if any(o["id"] == b["id"] for o in nearby.get(a["id"], [])):
                    continue
                if not county_adjacency.touching(a["counties"], b["counties"]):
                    continue
                if miles_between(a["center"], b["center"]) > split_county_miles(
                    a["name"]
                ):
                    continue
                found[a["id"]].append(b)
                found[b["id"]].append(a)
    return {
        wid: sorted(others, key=lambda w: (w["counties"], w["id"]))
        for wid, others in found.items()
    }


def date_modified(day: dt.date | None) -> dict[str, str]:
    """A page's schema.org ``dateModified``: the same date as its sitemap
    lastmod and its visible "Last updated" line, the newest record the page
    shows (DECISIONS 0048). Empty when the page has no dated record, never
    the build date."""
    return {"dateModified": day.isoformat()} if day else {}


def newest(days: Iterable[dt.date | None]) -> dt.date | None:
    present = [d for d in days if d is not None]
    return max(present) if present else None


class SiteBuilder:
    def __init__(
        self,
        snap: dict[str, Any],
        out: Path,
        *,
        base_url: str,
        support_email: str,
        ga4_measurement_id: str,
        ny_history: newyork.History | None = None,
        ny_index_limit: int | None = NY_INDEX_LIMIT,
    ) -> None:
        self.snap = snap
        self.ny = ny_history
        self.ny_indexed = (
            newyork.indexed_ids(ny_history.waters, ny_index_limit)
            if ny_history
            else set()
        )
        self.out = out
        self.base_url = (base_url or DEFAULT_BASE_URL).rstrip("/") + "/"
        self.env = _env()
        self.run_date = dt.date.fromisoformat(snap["run_date"])
        self.urls: list[str] = []
        self.lastmods: dict[str, str] = {}
        self.sources = {s["id"]: s for s in snap["sources"]}
        # States in their "data unavailable" mode (DECISIONS 0024), by code.
        self.unavailable: dict[str, dict[str, Any]] = {
            m["state"]: m
            for m in snap.get("state_status", [])
            if m["mode"] == "unavailable"
        }
        source = self.sources["ca-swrcb-fhab"]
        self.common: dict[str, Any] = {
            "site_name": SITE_NAME,
            "icon_png_sizes": ICON_PNG_SIZES,
            "share_image_url": f"{self.base_url}assets/{SHARE_IMAGE_FILE}",
            "share_image_size": SHARE_IMAGE_SIZE,
            "support_email": support_email,
            "ga4_measurement_id": ga4_measurement_id,
            "ga4_denied_regions": GA4_DENIED_REGIONS,
            # The one host the GA4 tag loads on (_ga4.html.jinja).
            "ga4_host": SITE_DOMAIN,
            "affiliate_enabled": bool(AMAZON_ASSOCIATE_TAG),
            "amazon_disclosure": AMAZON_ASSOCIATE_DISCLOSURE,
            "gear_endorsement_all": gear_endorsement(),
            "source": source,
            "source_file": snap["source_file"],
            "source_files": snap["source_files"],
            "all_sources": snap["sources"],
            "state_names": STATE_NAMES,
            "run_date": self.run_date,
            "quarantine": snap["quarantine"],
            "unavailable": self.unavailable,
            "ny_history": ny_history is not None,
            "ny_attribution": newyork.ATTRIBUTION,
            # Oregon is one link and no records (DECISIONS 0047).
            "oregon": oregon,
        }
        self.waters = [display_water(w) for w in snap["waterbodies"]]
        # Titles add the county when the source's name is shared (0009), so a
        # display name (0009, "Display names") never adds or drops one.
        self._name_counts = Counter(
            (w["state"], w["source_name"].casefold()) for w in self.waters
        )
        self._titles = unique_water_titles(self.waters, self._name_is_shared)
        self._same_name_nearby = same_name_nearby(self.waters)
        self._trout_truck = load_trout_truck_links(w["id"] for w in self.waters)
        self._also_listed = also_listed(self.waters, self._same_name_nearby)
        self.common["states_present"] = sorted({w["state"] for w in self.waters})
        # States whose data is live in this build: waters in the snapshot and
        # the state's source listed, the same test state_pages uses.
        self.live_states = [
            state
            for state in STATE_NAMES
            if state in self.common["states_present"]
            and STATE_SOURCE[state] in self.sources
        ]
        self.by_county: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.no_county: list[dict[str, Any]] = []
        for water in self.waters:
            for county in water["counties"]:
                self.by_county[county].append(water)
            if not water["counties"]:
                self.no_county.append(water)
        # A date after the snapshot's run_date cannot be real: that water gets
        # no lastmod and does not move its county, state or the site-wide date.
        self.water_dates: dict[str, dt.date] = {}
        for water in self.waters:
            day = water_lastmod(water)
            if day is not None and day <= self.run_date:
                self.water_dates[water["id"]] = day
        self.site_date = newest(self.water_dates.values())
        # The state's records per calendar month (DECISIONS 0028): all
        # records for a water page's not-a-finding sentence, advisory
        # records for /dogs/.
        self.state_months = {
            state: state_months(
                (w for w in self.waters if w["state"] == state), advisories_only=False
            )
            for state in STATE_NAMES
        }
        self.ca_advisory_months = state_months(
            (w for w in self.waters if w["state"] == "CA"), advisories_only=True
        )

    # -- helpers --------------------------------------------------------

    def _write(self, rel: str, template: str, **context: Any) -> None:
        """Write ``rel`` (a directory path ending in / or a file name)."""
        is_page = rel == "" or rel.endswith("/")
        path = self.out / (rel + "index.html" if is_page else rel)
        # A 404 page is served at whatever path was asked for, so its links
        # are absolute; every other page links relatively.
        root = "../" * rel.count("/") or "./"
        if rel == "404.html":
            root = self.base_url
        canonical = None if context.get("noindex") else self.base_url + rel
        lastmod: dt.date | None = context.pop("lastmod", None)
        html = self.env.get_template(template).render(
            **self.common,
            root=root or "./",
            canonical_url=canonical,
            breadcrumb=context.pop("breadcrumb", None),
            structured_data=context.pop("structured_data", None),
            noindex=context.pop("noindex", False),
            robots=context.pop("robots", "noindex"),
            **context,
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8")
        if canonical:
            self.urls.append(canonical)
            if lastmod is not None and lastmod <= self.run_date:
                self.lastmods[canonical] = lastmod.isoformat()

    def _newest_of(self, waters: Iterable[dict[str, Any]]) -> dt.date | None:
        return newest(self.water_dates.get(w["id"]) for w in waters)

    def _crumbs(self, *trail: tuple[str, str]) -> list[tuple[str, str]]:
        return [("Home", self.base_url), *trail]

    def _breadcrumb_data(self, crumbs: list[tuple[str, str]]) -> dict[str, Any]:
        return {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": i, "name": name, "item": url}
                for i, (name, url) in enumerate(crumbs, start=1)
            ],
        }

    # -- pages ----------------------------------------------------------

    def _indexable_unavailable(self, state: str) -> bool:
        """An unavailable state's pages stay indexed for
        ``UNAVAILABLE_INDEX_DAYS`` after ``since``, then carry noindex."""
        since = dt.date.fromisoformat(self.unavailable[state]["since"])
        return (self.run_date - since).days < UNAVAILABLE_INDEX_DAYS

    def _headline(self, water: dict[str, Any]) -> str:
        if water["state"] in self.unavailable:
            return wording.unavailable_status(
                STATE_NAMES[water["state"]], self.unavailable[water["state"]]["since"]
            )
        return wording.headline(water["status"])

    def open_advisories(self) -> list[dict[str, Any]]:
        # An unavailable state's last records are not current advisories.
        open_ = [
            w
            for w in self.waters
            if w["status"]["kind"] == "advisory" and w["state"] not in self.unavailable
        ]
        return sorted(open_, key=_advisory_sort, reverse=True)

    def home(self) -> None:
        open_ = self.open_advisories()
        recent = [w for w in open_ if wording.is_recent_water(w, self.run_date)]
        self._write(
            "",
            "index.html.jinja",
            title=home_title(self.live_states),
            description=home_description(
                self.live_states,
                {state: self._file_date(state) for state in STATE_NAMES},
            ),
            lastmod=self.site_date,
            recent=recent,
            older_count=len(open_) - len(recent),
            water_count=len(self.waters),
            recent_days=wording.RECENT_DAYS,
            structured_data={
                "@context": "https://schema.org",
                "@type": "WebSite",
                "name": SITE_NAME,
                "url": self.base_url,
            },
        )

    def advisories(self) -> None:
        crumbs = self._crumbs(("Every open advisory", self.base_url + "advisories/"))
        waters = self.open_advisories()
        self._write(
            "advisories/",
            "advisories.html.jinja",
            title=advisories_title(waters),
            description=advisories_description(
                waters, {state: self._file_date(state) for state in STATE_NAMES}
            ),
            lastmod=self.site_date,
            waters=waters,
            breadcrumb=crumbs,
            structured_data={
                "@context": "https://schema.org",
                **self._breadcrumb_data(crumbs),
            },
        )

    def _name_is_shared(self, water: dict[str, Any]) -> bool:
        """True when another water in the same state has this source name."""
        key = (water["state"], water["source_name"].casefold())
        return self._name_counts[key] > 1

    @staticmethod
    def _county_label(water: dict[str, Any]) -> str | None:
        """The county to name in a title, or None when there is none."""
        if water["counties"]:
            return " and ".join(water["counties"])
        return None

    @staticmethod
    def _place(water: dict[str, Any]) -> str:
        """Where a water is, as its page's lede says it."""
        if water["counties"]:
            return f"{' and '.join(water['counties'])} County"
        # Missouri's layer names no county; California's rows sometimes omit it.
        return str(
            water["county_text"]
            or (
                "County not recorded"
                if water["state"] == "CA"
                else STATE_NAMES[water["state"]]
            )
        )

    def _file_date(self, state: str) -> str | None:
        """The date of the state's data file, or None when it has none."""
        return next(
            (
                f.get("file_date")
                for f in self.snap["source_files"]
                if f["source"] == STATE_SOURCE[state]
            ),
            None,
        )

    def water_page(self, water: dict[str, Any]) -> None:
        rel = f"water/{water['id']}/"
        trail = [(water["name"], self.base_url + rel)]
        if water["counties"]:
            first = water["counties"][0]
            trail.insert(
                0, (f"{first} County", self.base_url + f"county/{slugify(first)}/")
            )
        crumbs = self._crumbs(*trail)
        sites = {s["id"]: s for s in water["sites"]}
        county = self._place(water)
        about: dict[str, Any] = {"@type": "BodyOfWater", "name": water["name"]}
        if water["center"]:
            about["geo"] = {
                "@type": "GeoCoordinates",
                "latitude": water["center"]["lat"],
                "longitude": water["center"]["lon"],
            }
        water_source = self.sources[STATE_SOURCE[water["state"]]]
        indexable = is_indexable(water, self.run_date, INDEX_WINDOW_MONTHS)
        file_date = self._file_date(water["state"])
        satellite_source = self.sources.get("epa-cyan")
        outage = self.unavailable.get(water["state"])
        state_name = STATE_NAMES[water["state"]]
        if outage:
            title = unavailable_title(water["name"], state_name, outage["since"])
            description = unavailable_description(
                water["name"], state_name, outage["since"]
            )
            indexable = indexable and self._indexable_unavailable(water["state"])
        else:
            title = self._titles[water["id"]]
            description = water_description(
                water["name"],
                None if county == "County not recorded" else county,
                wording.headline(water["status"]),
                file_date,
                advisory=water["status"]["kind"] == "advisory",
            )
        # Winter records only on indexed pages (0016's five-or-more-records
        # pages and the 24-month window), DECISIONS 0028.
        winter = (
            winter_record(water, self.run_date, self.state_months.get(water["state"]))
            if indexable
            else None
        )
        self._write(
            rel,
            "water.html.jinja",
            title=title,
            description=description,
            outage=outage,
            outage_banner=wording.unavailable_banner(
                state_name, outage["since"], outage["last_read"]
            )
            if outage
            else "",
            state_name=state_name,
            noindex=not indexable,
            robots="noindex,follow",
            lastmod=self.water_dates.get(water["id"]),
            updated=self.water_dates.get(water["id"]),
            no_current_advisory=None
            if outage
            else wording.no_current_advisory(water["status"], file_date),
            file_date=file_date,
            water=water,
            water_source=water_source,
            satellite_source=satellite_source,
            county=county,
            summary=wording.summary(water["name"], county, water["status"], file_date),
            status_notes=[
                note
                for note in (
                    wording.newer_posting(water),
                    wording.older_higher(water),
                    wording.age_note(water, file_date),
                )
                if note
            ],
            sites=sites,
            winter=winter,
            winter_heading=wording.WINTER_HEADING.format(name=water["name"]),
            winter_lines=wording.winter_lines(water["name"], winter) if winter else [],
            winter_caption=wording.WINTER_TABLE_CAPTION.format(name=water["name"]),
            dogs_winter=wording.dogs_winter_line(winter, self.run_date),
            county_links=[(c, slugify(c)) for c in water["counties"]],
            same_name_nearby=[
                {
                    "id": other["id"],
                    "name": other["name"],
                    "place": self._place(other),
                    "headline": self._headline(other),
                }
                for other in self._same_name_nearby.get(water["id"], [])
            ],
            same_name_miles=SAME_NAME_NEARBY_MILES,
            trout_truck=self._trout_truck.get(water["id"]),
            # "Swimming at <water>" on indexed pages only (DECISIONS 0033), and
            # never while the state's data is unavailable: the answer reads the
            # water's status, which 0024 says such a page does not show.
            swim=wording.swim_answer(water) if indexable and not outage else [],
            swim_heading=wording.SWIM_HEADING.format(name=water["name"]),
            swim_check=wording.SWIM_CHECK,
            swim_own_page=wording.SWIM_OWN_PAGE.format(name=water["name"]),
            swim_covers=wording.SWIM_COVERS,
            swim_sources=[
                {"name": src.name, "url": src.url, "slug": slugify(src.name)}
                for src in where_to_check.sources_for(water["id"])
            ],
            also_listed=[
                {
                    "id": other["id"],
                    "name": other["name"],
                    "place": self._place(other),
                    "headline": self._headline(other),
                }
                for other in self._also_listed.get(water["id"], [])
            ],
            breadcrumb=crumbs,
            structured_data={
                "@context": "https://schema.org",
                "@graph": [
                    self._breadcrumb_data(crumbs),
                    {
                        "@type": "WebPage",
                        "name": f"{water['name']} toxic algae advisories",
                        "url": self.base_url + rel,
                        "about": about,
                        "isBasedOn": water_source["dataset_url"],
                        **date_modified(self.water_dates.get(water["id"])),
                    },
                ],
            },
        )

    def counties(self) -> None:
        crumbs = self._crumbs(("By county", self.base_url + "county/"))
        rows = [
            (c, slugify(c), len(self.by_county[c]),
             sum(w["status"]["kind"] == "advisory" for w in self.by_county[c]))
            for c in sorted(self.by_county)
        ]  # fmt: skip
        self._write(
            "county/",
            "counties.html.jinja",
            title=f"California algae advisories by county | {SITE_NAME}",
            description="Lakes and rivers with California toxic algae advisory records, by county.",
            rows=rows,
            lastmod=self._newest_of(w for ws in self.by_county.values() for w in ws),
            no_county=self.no_county,
            breadcrumb=crumbs,
            structured_data={
                "@context": "https://schema.org",
                **self._breadcrumb_data(crumbs),
            },
        )
        # County pages are California's: Missouri's layer names no county.
        ca_file_date = self._file_date("CA")
        for county, waters in self.by_county.items():
            rel = f"county/{slugify(county)}/"
            crumbs_c = [*crumbs, (f"{county} County", self.base_url + rel)]
            ordered = sorted(waters, key=wording.list_sort_key)
            with_advisory = sum(w["status"]["kind"] == "advisory" for w in waters)
            self._write(
                rel,
                "county.html.jinja",
                title=county_title(county, with_advisory, len(waters)),
                description=county_description(
                    county, with_advisory, len(waters), ca_file_date
                ),
                count_line=county_count_line(
                    county, with_advisory, len(waters), ca_file_date
                ),
                county=county,
                file_date=ca_file_date,
                lastmod=self._newest_of(waters),
                waters=ordered,
                breadcrumb=crumbs_c,
                structured_data={
                    "@context": "https://schema.org",
                    **self._breadcrumb_data(crumbs_c),
                },
            )

    def state_pages(self) -> None:
        for state, name in STATE_NAMES.items():
            waters = [w for w in self.waters if w["state"] == state]
            if not waters or STATE_SOURCE[state] not in self.sources:
                continue
            rel = f"state/{state.lower()}/"
            crumbs = self._crumbs((name, self.base_url + rel))
            ordered = sorted(waters, key=wording.list_sort_key)
            outage = self.unavailable.get(state)
            file_date = self._file_date(state)
            # No count while the state's data is unavailable (DECISIONS 0024).
            count_line = ""
            if outage:
                when = wording.date_label(outage["since"])
                title = fit(
                    [
                        f"{name} lake algae: data unavailable since {when}",
                        f"{name} algae data unavailable since {when}",
                    ],
                    TITLE_MAX,
                )
                description = unavailable_description(
                    f"{name} lakes", name, outage["since"], scope="their"
                )
            else:
                # Counted for Missouri only (STATE_COUNTED); zero keeps the
                # launch title and description, and no count line.
                counted = (
                    sum(w["status"]["kind"] == "advisory" for w in waters)
                    if state in STATE_COUNTED
                    else 0
                )
                title = state_title(name, counted, len(waters))
                description = state_description(name, counted, len(waters), file_date)
                count_line = state_count_line(name, counted, len(waters), file_date)
            self._write(
                rel,
                "state.html.jinja",
                title=title,
                description=description,
                count_line=count_line,
                outage=outage,
                outage_banner=wording.unavailable_banner(
                    name,
                    outage["since"],
                    outage["last_read"],
                    what="the current status of any of its waters",
                )
                if outage
                else "",
                noindex=bool(outage) and not self._indexable_unavailable(state),
                robots="noindex,follow",
                state=state,
                file_date=file_date,
                lastmod=self._newest_of(waters),
                state_name=name,
                waters=ordered,
                state_source=self.sources[STATE_SOURCE[state]],
                breadcrumb=crumbs,
                structured_data={
                    "@context": "https://schema.org",
                    **self._breadcrumb_data(crumbs),
                },
            )

    def static_pages(self) -> None:
        pages = [
            ("dogs/", "dogs.html.jinja", "Is this lake safe for my dog? Algae advisories",
             "How to read California algae advisories before a lake trip with your dog: what each level means, why no advisory is not an all-clear, and signs to watch."),
            ("about/", "about.html.jinja", "About the data and its limits",
             "Where the advisories come from, how a status is decided, and what the data cannot tell you."),
            ("privacy/", "privacy.html.jinja", "Privacy policy",
             "What the website collects."),
            ("support/", "support.html.jinja", "Support",
             "Help with the website."),
            ("terms/", "terms.html.jinja", "Terms of use",
             "Who runs Lake Notice, what it is and is not, and why it is never a determination about a water."),
        ]  # fmt: skip
        for rel, template, title, description in pages:
            name = title.split("?")[0] if rel == "dogs/" else title
            crumbs = self._crumbs(
                (name if rel != "dogs/" else "Dogs and algae", self.base_url + rel)
            )
            self._write(
                rel,
                template,
                title=f"{title} | {SITE_NAME}",
                description=description,
                breadcrumb=crumbs,
                structured_data={
                    "@context": "https://schema.org",
                    **self._breadcrumb_data(crumbs),
                },
                # Only the dogs page shows record data; about, privacy,
                # support and terms have no content date in the repo, so no lastmod.
                lastmod=self.site_date if rel == "dogs/" else None,
                counties_known=len(CA_COUNTIES),
                winter_line=wording.dogs_page_winter(self.ca_advisory_months),
                tiers=["caution", "warning", "danger", "other_advisory"],
                # The gear block is on the dogs page and nowhere else
                # (DECISIONS 0029); every other page gets no links.
                gear_links=gear_links() if rel == "dogs/" else [],
                affiliate_rel=AFFILIATE_LINK_REL,
                gear_endorsement=gear_endorsement(),
            )
        self._write("404.html", "404.html.jinja", title=f"Page not found | {SITE_NAME}",
                    description="Page not found.", noindex=True)  # fmt: skip

    def where_to_check_page(self) -> None:
        """The dated "where to check" page. Its lastmod is the page's own data
        date (the newest read date in ``where_to_check.SOURCES``), set directly:
        it is a fixed fact about the page, not a record date, so the run-date
        ceiling that guards record dates does not apply."""
        rel = "where-to-check/"
        crumbs = self._crumbs((where_to_check.TITLE, self.base_url + rel))
        self._write(
            rel,
            "where_to_check.html.jinja",
            title=f"{where_to_check.TITLE} | {SITE_NAME}",
            description=where_to_check.DESCRIPTION,
            page_title=where_to_check.TITLE,
            sources=[
                {**vars(src), "slug": slugify(src.name)}
                for src in where_to_check.SOURCES
            ],
            county_counts=where_to_check.COUNTY_COUNTS,
            unread=where_to_check.UNREAD_COUNTIES,
            as_of=where_to_check.AS_OF,
            breadcrumb=crumbs,
            structured_data={
                "@context": "https://schema.org",
                **self._breadcrumb_data(crumbs),
            },
        )
        self.lastmods[self.base_url + rel] = where_to_check.AS_OF.isoformat()

    # -- New York: yearly bloom history, never a status (DECISIONS 0020) ------

    @staticmethod
    def _ny_context(history: newyork.History) -> dict[str, Any]:
        return {
            "ny": history,
            "ny_source": {
                "agency": newyork.AGENCY,
                "dataset_name": newyork.DATASET_NAME,
                "dataset_url": newyork.DATASET_PAGE_URL,
                "notifications_url": newyork.NOTIFICATIONS_URL,
                "program_url": newyork.PROGRAM_URL,
                "terms_url": newyork.TERMS_URL,
                "no_vouch": newyork.NO_VOUCH_CLAUSE,
            },
            # The date of DEC's file: its own "rows updated" time, the same
            # role the state's file date plays on the other pages (0016).
            "ny_file_date": history.rows_updated_at[:10],
            "ny_min_years": newyork.MIN_YEARS,
            "ny_min_reports": newyork.MIN_REPORTS,
        }

    def ny_pages(self) -> None:
        if self.ny is None:
            return
        context = self._ny_context(self.ny)
        rel = "state/ny/"
        crumbs = self._crumbs(("New York bloom history", self.base_url + rel))
        ordered = sorted(self.ny.waters, key=newyork.rank_key)
        self._write(
            rel,
            "ny_state.html.jinja",
            title=f"New York lake algae bloom history by year | {SITE_NAME}",
            description=fit(
                [
                    f"Years New York DEC confirmed a harmful algal bloom at "
                    f"{len(ordered)} lakes and rivers, {self.ny.first_year} to "
                    f"{self.ny.last_year}. History only, not a current status.",
                    f"New York DEC's confirmed algal blooms by water and year, "
                    f"{self.ny.first_year} to {self.ny.last_year}. History only.",
                ],
                DESCRIPTION_MAX,
            ),
            lastmod=newest(w.newest_report for w in ordered),
            waters=ordered,
            breadcrumb=crumbs,
            structured_data={
                "@context": "https://schema.org",
                **self._breadcrumb_data(crumbs),
            },
            **context,
        )
        names = Counter(w.name.casefold() for w in ordered)
        in_county = Counter((w.name.casefold(), w.counties[0]) for w in ordered)
        for water in ordered:
            where = water.name
            if names[water.name.casefold()] > 1:
                where = f"{water.name}, {water.counties[0]} County"
            if in_county[(water.name.casefold(), water.counties[0])] > 1:
                where = f"{where} ({water.lat:.2f}\u00b0 N)"
            self.ny_water_page(water, where, context)

    def ny_water_page(
        self, water: newyork.Water, where: str, context: dict[str, Any]
    ) -> None:
        rel = f"state/ny/{water.slug}/"
        crumbs = self._crumbs(
            ("New York bloom history", self.base_url + "state/ny/"),
            (water.name, self.base_url + rel),
        )
        span = (
            str(water.last_year)
            if water.first_year == water.last_year
            else f"{water.first_year} to {water.last_year}"
        )
        years = "1 year" if water.year_count == 1 else f"{water.year_count} years"
        reports = (
            "1 report" if water.report_count == 1 else f"{water.report_count} reports"
        )
        # The title leads with what DEC's summary records and its years, as
        # 0018 does for advisories, in this data's own words: confirmed blooms
        # by year, never an advisory, a status or an end. The years in a title
        # always appear in the page's first sentence (0016). A name too long
        # for any of them keeps the plain title.
        found = (
            f"a confirmed bloom in {span}"
            if water.year_count == 1
            else f"confirmed blooms in {years}, {span}"
        )
        short = (
            f"a bloom in {span}"
            if water.year_count == 1
            else f"blooms in {years}, {span}"
        )
        listed = (
            f"a confirmed algal bloom in 1 year ({span})"
            if water.year_count == 1
            else f"confirmed algal blooms in {years} ({span})"
        )
        file_date = wording.date_label(context["ny_file_date"])
        self._write(
            rel,
            "ny_water.html.jinja",
            title=fit(
                [
                    f"{where}, NY algae: {found}",
                    f"{where}, NY: {found}",
                    f"{where}, NY: {short}",
                    f"{where}, NY algae bloom history | {SITE_NAME}",
                    f"{where}, NY bloom history | {SITE_NAME}",
                    f"{where} | {SITE_NAME}",
                    # og:site_name still names the site; a cut name helps no one.
                    where,
                ],
                TITLE_MAX,
            ),
            description=fit(
                [
                    f"{water.name}, NY: DEC's summary dated {file_date} lists "
                    f"{listed}, {reports}. History, not a current status.",
                    f"{water.name}, {water.place}, New York: DEC confirmed a harmful "
                    f"algal bloom in {years} ({span}), {reports}. History, not a current status.",
                    f"{water.name}, NY: DEC confirmed an algal bloom in {years} "
                    f"({span}), {reports}. History, not a current status.",
                    f"{water.name}, NY: confirmed algal blooms in {years}. History only.",
                ],
                DESCRIPTION_MAX,
            ),
            noindex=water.id not in self.ny_indexed,
            robots="noindex,follow",
            lastmod=water.newest_report,
            updated=water.newest_report
            if water.newest_report <= self.run_date
            else None,
            water=water,
            years_label=years,
            span_label=span,
            reports_label=reports,
            breadcrumb=crumbs,
            structured_data={
                "@context": "https://schema.org",
                "@graph": [
                    self._breadcrumb_data(crumbs),
                    {
                        "@type": "WebPage",
                        "name": f"{water.name} algae bloom history",
                        "url": self.base_url + rel,
                        "about": {
                            "@type": "BodyOfWater",
                            "name": water.name,
                            "geo": {
                                "@type": "GeoCoordinates",
                                "latitude": water.lat,
                                "longitude": water.lon,
                            },
                        },
                        "isBasedOn": newyork.DATASET_PAGE_URL,
                        **date_modified(
                            water.newest_report
                            if water.newest_report <= self.run_date
                            else None
                        ),
                    },
                ],
            },
            **context,
        )

    def extras(self) -> None:
        assets = self.out / "assets"
        assets.mkdir(parents=True, exist_ok=True)
        css = (
            resources.files("caalgae")
            .joinpath("templates/style.css")
            .read_text("utf-8")
        )
        (assets / "style.css").write_text(css, encoding="utf-8")
        # The favicon: the sign-board mark (docs/DESIGN.md).
        mark = resources.files("caalgae").joinpath("templates/mark.svg")
        (assets / "mark.svg").write_text(mark.read_text("utf-8"), encoding="utf-8")
        # The same mark as files a search engine can show next to a result:
        # PNG at multiples of 48 px, and /favicon.ico at the site root for
        # clients that ask for it unprompted (scripts/render_icons.sh).
        templates = resources.files("caalgae").joinpath("templates")
        for size in ICON_PNG_SIZES:
            name = f"icon-{size}.png"
            (assets / name).write_bytes(templates.joinpath(name).read_bytes())
        (self.out / "favicon.ico").write_bytes(
            templates.joinpath("favicon.ico").read_bytes()
        )
        (assets / SHARE_IMAGE_FILE).write_bytes(
            templates.joinpath(SHARE_IMAGE_FILE).read_bytes()
        )
        snap_dir = self.out / "snapshot"
        snap_dir.mkdir(parents=True, exist_ok=True)
        (snap_dir / "v1.json").write_text(
            json.dumps(self.snap, separators=(",", ":"), ensure_ascii=False),
            encoding="utf-8",
        )
        sitemap = self.env.get_template("sitemap.xml.jinja").render(
            entries=[(u, self.lastmods.get(u)) for u in sorted(self.urls)]
        )
        (self.out / "sitemap.xml").write_text(sitemap, encoding="utf-8")
        (self.out / "robots.txt").write_text(
            f"User-agent: *\nAllow: /\nSitemap: {self.base_url}sitemap.xml\n",
            encoding="utf-8",
        )
        (self.out / ".nojekyll").write_text("", encoding="utf-8")
        # /llms.txt (llms.py), plain text served as text/plain by the host.
        (self.out / "llms.txt").write_text(llms.render(self), encoding="utf-8")
        # The IndexNow ownership file (indexnow.py), served from the domain's
        # root. Public by design. Only a build for lakenotice.com carries it,
        # because the key proves ownership of that one host; find_key reads the
        # templates directory, which holds exactly one such file.
        if urlsplit(self.base_url).hostname == SITE_DOMAIN:
            indexnow.copy_key_file(Path(__file__).parent / "templates", self.out)

    def build(self) -> None:
        # Oregon is link-only (DECISIONS 0047): refused before anything is
        # written or removed.
        oregon.refuse_oregon_records(self.snap)
        if self.out.exists():
            shutil.rmtree(self.out)
        self.out.mkdir(parents=True)
        self.home()
        self.advisories()
        for water in self.waters:
            self.water_page(water)
        self.counties()
        self.state_pages()
        self.static_pages()
        self.where_to_check_page()
        self.ny_pages()
        # /levels/ and /es/niveles/, both off on main (DECISIONS 0025).
        levels.build(self, levels=i18n.LEVELS_ENABLED, es=i18n.ES_ENABLED)
        self.extras()


def build_site(
    snap: dict[str, Any],
    out: Path,
    *,
    base_url: str = "",
    support_email: str = "",
    ga4_measurement_id: str | None = None,
    ny_history: newyork.History | None = None,
    ny_index_limit: int | None = NY_INDEX_LIMIT,
) -> None:
    """``ny_history`` is the loaded New York cache, or None to build without
    the New York section (the default while NY_HISTORY_ENABLED is False)."""
    SiteBuilder(
        snap,
        out,
        base_url=base_url,
        support_email=support_email,
        ga4_measurement_id=GA4_MEASUREMENT_ID
        if ga4_measurement_id is None
        else ga4_measurement_id,
        ny_history=ny_history,
        ny_index_limit=ny_index_limit,
    ).build()
