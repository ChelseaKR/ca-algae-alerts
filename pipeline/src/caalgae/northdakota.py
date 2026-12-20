"""North Dakota DEQ harmful algal bloom lists, built and switched off.

docs/NORTH-DAKOTA-READER.md. The department publishes its lists in an ArcGIS
StoryMap whose item carries an open license, "CC BY-SA" (read 2026-12-19).
Share-alike asks for "a product under identical terms", and how that applies
to Lake Notice is the owner's decision, so this reader stays off
(``LN_ENABLE_NORTH_DAKOTA``) and a run with it on writes a review file only.

Two reads on www.arcgis.com (robots.txt: ``User-agent: *`` and no
disallow, read 2026-12-19), 5 seconds apart: the item's description, to
check the license is still CC BY-SA, and the story's own JSON. Nothing else
is requested: not the map layers, not the report form.

The story has four lists, each a "tour" under its own heading: "Under
Investigation", "Watch", "Advisories" and "Warnings". Each entry is a water,
titled "<water> - <county> County", with dated lines such as::

    08/26/2026: Results received. Sample collected 08/17 shows low toxin
    levels, 3.01 ppb. WATCH in effect.

How a line is read:

=============================================  ==============================
the line says                                  treated as
=============================================  ==============================
WATCH, ADVISORY or WARNING "in effect",        an advisory, the department's
"remains in effect" or "still in effect"       word as the level
any other capitalized word "in effect"         undetermined (0027)
no status (report received, sample taken)      decides nothing; not recorded
=============================================  ==============================

The level is the line's own word, never mapped onto California's caution,
warning and danger. The list an entry sits in is not its level: a water in
"Advisories" whose newest line says "WATCH in effect" is a WATCH that day.

The department records no lift. The season's "Monitoring Concluded" note and
a water leaving the lists are never an end, so no record here ends anything
and none says "no advisory". Entries the story hides, and its "[EXAMPLE]"
entries, are skipped. The lists carry no coordinates Lake Notice reads, so
none is given.

A read that is not this shape is refused whole: a license that no longer
says CC BY-SA, a missing list, or no water with a status. Out of season the
lists keep last season's lines with their dates; an empty read is never
taken as "no advisory".
"""

from __future__ import annotations

import datetime as dt
import html
import json
import re
import time
from collections import Counter
from collections.abc import Callable
from typing import Any

import httpx

from caalgae import fetch
from caalgae.normalize import Normalized, Record, clean, water_key
from caalgae.sources import ND_DEQ_HAB

HOLD = (
    "Review only. North Dakota's license is CC BY-SA; nothing here is "
    "published until the owner decides how share-alike applies "
    "(docs/NORTH-DAKOTA-READER.md)."
)
LICENSE_MARK = "CC BY-SA"
LISTS = ("Under Investigation", "Watch", "Advisories", "Warnings")
LEVELS = frozenset({"WATCH", "ADVISORY", "WARNING"})
POLITE_DELAY_SECONDS = 5.0
EARLIEST_PLAUSIBLE = dt.date(2015, 1, 1)

_TAG = re.compile(r"<[^>]+>")
_TITLE = re.compile(r"^(?P<water>.+?)\s*-\s*(?P<county>[^-]+)$")
_LINE = re.compile(
    r"^(?P<month>\d{1,2})/(?P<day>\d{1,2})/(?P<year>\d{2}|\d{4})"
    r"(?:\s*\((?P<where>[^)]*)\))?\s*:\s*(?P<text>.*)$"
)
_STATUS = re.compile(r"\b(?P<word>[A-Z]{4,})\s+(?:remains\s+|still\s+)?in effect\b")
_COUNTY_WORD = re.compile(r"\s+Count(?:y|ies)$")


class NorthDakotaRefused(fetch.FetchError):
    """The item or the story is not the shape read here. Refused whole."""


def item_url() -> str:
    return f"{ND_DEQ_HAB.dataset_url}?f=json"


def story_url() -> str:
    return f"{ND_DEQ_HAB.dataset_url}/data?f=json"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "blank"


def _text(node: dict[str, Any]) -> str:
    raw = str(node.get("data", {}).get("text", ""))
    return clean(html.unescape(_TAG.sub("", raw)).replace("\xa0", " "))


def _json(body: bytes, what: str) -> Any:
    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise NorthDakotaRefused(f"North Dakota {what} is not JSON: {error}") from error


def check_license(body: bytes) -> None:
    """The item's license field must still say CC BY-SA."""
    item = _json(body, "item")
    if not isinstance(item, dict):
        raise NorthDakotaRefused("North Dakota item is not an object")
    license_text = _TAG.sub("", str(item.get("licenseInfo") or ""))
    if LICENSE_MARK not in license_text:
        raise NorthDakotaRefused(
            f"North Dakota item license no longer says {LICENSE_MARK}; "
            "re-read the terms before any use"
        )


def lists(story: Any) -> dict[str, dict[str, Any]]:
    """Each list's tour node, by the heading just before it in the story."""
    if not isinstance(story, dict):
        raise NorthDakotaRefused("North Dakota story is not an object")
    nodes = story.get("nodes")
    root = story.get("root")
    if not isinstance(nodes, dict) or root not in nodes:
        raise NorthDakotaRefused("North Dakota story has no nodes or root")
    found: dict[str, dict[str, Any]] = {}
    heading = ""
    for key in nodes[root].get("children", []):
        node = nodes.get(key, {})
        if node.get("type") == "text" and node.get("data", {}).get("type") == "h2":
            heading = _text(node)
        elif node.get("type") == "tour" and heading in LISTS:
            if heading in found:
                raise NorthDakotaRefused(
                    f"North Dakota story has two {heading!r} lists"
                )
            found[heading] = node
            heading = ""
    missing = [name for name in LISTS if name not in found]
    if missing:
        raise NorthDakotaRefused(
            f"North Dakota story no longer has the lists {missing}"
        )
    return found


def _date(match: re.Match[str]) -> dt.date | None:
    try:
        return dt.date(
            int(match.group("year")), int(match.group("month")), int(match.group("day"))
        )
    except ValueError:
        return None


def _line_record(
    line: str, water: str, county: str, run_date: dt.date
) -> Record | str | None:
    """A record, a quarantine reason, or None for a line with no status."""
    match = _LINE.match(line)
    if match is None:
        return "a status line with no date" if _STATUS.search(line) else None
    status = _STATUS.search(match.group("text"))
    if status is None:
        return None
    if len(match.group("year")) == 2:
        return "a status line whose year has two digits"
    day = _date(match)
    if day is None:
        return "a status line whose date is not a date"
    if not EARLIEST_PLAUSIBLE <= day <= run_date:
        return "a status line dated outside 2015 to the run date"
    word = status.group("word")
    tier = "other_advisory" if word in LEVELS else "unknown"
    where = clean(match.group("where"))
    detail = clean(match.group("text"))
    if where:
        detail = f"{where}: {detail}"
    site = f"nd-{_slug(water)}-{_slug(county)}"
    return Record(
        id=f"{site}-{day.isoformat()}-{_slug(word)}",
        source=ND_DEQ_HAB.id,
        state="ND",
        site_id=site,
        water_key=water_key(water, county, "ND"),
        water_name=water,
        county_text=county,
        landmark=where,
        lat=None,
        lon=None,
        date=day,
        level=word,
        tier=tier,
        explicit_no_advisory=False,
        end_date=None,
        detail=detail,
        stamp=None,
        end_kind="none_recorded",
    )


def _entries(
    found: dict[str, dict[str, Any]],
    nodes: dict[str, Any],
    quarantine: Counter[str],
) -> list[tuple[str, str, list[str]]]:
    """Each visible water entry, in list order: water, county, its lines."""
    out: list[tuple[str, str, list[str]]] = []
    for name in LISTS:
        for place in found[name].get("data", {}).get("places", []):
            if (place.get("config") or {}).get("isHidden"):
                continue
            title = _text(nodes.get(place.get("title"), {}))
            if title.startswith("["):
                quarantine["an example entry"] += 1
                continue
            parts = _TITLE.match(title)
            if parts is None:
                # A note such as "Monitoring Concluded for 2026": not a water,
                # and never an end.
                continue
            water = clean(parts.group("water"))
            county = _COUNTY_WORD.sub("", clean(parts.group("county")))
            lines = [_text(nodes.get(key, {})) for key in place.get("contents", [])]
            out.append((water, county, lines))
    return out


def normalize(pages: list[bytes], run_date: dt.date) -> Normalized:
    """The item, then the story."""
    if len(pages) != 2:
        raise NorthDakotaRefused(f"North Dakota read is 2 documents, not {len(pages)}")
    check_license(pages[0])
    story = _json(pages[1], "story")
    found = lists(story)
    records: dict[str, Record] = {}
    quarantine: Counter[str] = Counter()
    rows = 0
    for water, county, lines in _entries(found, story["nodes"], quarantine):
        for line in lines:
            result = _line_record(line, water, county, run_date)
            if result is None:
                continue
            rows += 1
            if isinstance(result, str):
                quarantine[result] += 1
            elif result.id in records:
                quarantine["the same status on the same water and day twice"] += 1
            else:
                records[result.id] = result
    if not records:
        raise NorthDakotaRefused(
            "North Dakota lists have no water with a status; an empty read is "
            "not a reading"
        )
    return Normalized(
        records=list(records.values()), quarantine=quarantine, rows_read=rows
    )


def fetch_pages(
    client: httpx.Client, sleep: Callable[[float], None] = time.sleep
) -> list[bytes]:
    """Robots first, then the item and the story, 5 seconds apart."""
    fetch.robots_allows(client, story_url())
    pages: list[bytes] = []
    for index, (what, url) in enumerate((("item", item_url()), ("story", story_url()))):
        if index:
            sleep(POLITE_DELAY_SECONDS)
        response = client.get(url)
        if response.status_code != 200:
            raise fetch.FetchError(
                f"North Dakota {what} returned HTTP {response.status_code}"
            )
        pages.append(response.content)
    return pages
