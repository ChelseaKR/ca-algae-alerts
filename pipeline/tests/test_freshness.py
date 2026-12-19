"""Water pages say when they were last updated, from what, dated, and a
water whose records list no advisory says "No current advisory listed as of
<date>" (DECISIONS 0048). The visible date, the sitemap lastmod and the
JSON-LD dateModified are one date. A shared name whose county squeezed the
date out of its title gets the dated title without the county, when that
title is unique. Each checker has a negative control that first asserts the
sabotage changed the output, then asserts the checker fails."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

import pytest
from paths import MO_POINTS, PAGE, TRAPS

from caalgae import cli, site, wording

_UPDATED = re.compile(r'<p class="updated">(.*?)</p>', re.S)
_LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)
_ENTRY = re.compile(r"<url><loc>([^<]+)</loc>(?:<lastmod>([^<]+)</lastmod>)?</url>")
_TAG = re.compile(r"<[^>]+>")


@pytest.fixture(scope="module")
def traps(tmp_path_factory: pytest.TempPathFactory) -> Path:
    tmp = tmp_path_factory.mktemp("fresh")
    out = tmp / "site"
    assert (
        cli.main(
            [
                "--fixture-page", str(PAGE),
                "--fixture-csv", str(TRAPS),
                "--mo-fixture", str(MO_POINTS),
                "--run-today", "2026-10-12",
                "--history", str(tmp / "history.json"),
                "--site-out", str(out),
                "--ny-history", "off",
            ]
        )
        == 0
    )  # fmt: skip
    return out


def snap_of(root: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((root / "snapshot" / "v1.json").read_text())
    return loaded


def text(fragment: str) -> str:
    return html.unescape(_TAG.sub("", fragment))


def date_modified(page: str) -> str | None:
    for block in _LD.findall(page):
        for node in json.loads(html.unescape(block)).get("@graph", []):
            if node.get("@type") == "WebPage":
                value = node.get("dateModified")
                return str(value) if value else None
    return None


def expected_date(water: dict[str, Any], run: str) -> str | None:
    """The newest date the page shows, as the sitemap test computes it."""
    days = [r["date"] for r in water["records"]]
    days += [
        water["status"][k]
        for k in ("posted", "last_advisory")
        if water["status"].get(k)
    ]
    newest = max(days, default=None)
    return newest if newest and newest <= run else None


def none_listed(status: dict[str, Any]) -> bool:
    """The records list no advisory at any spot."""
    return status["kind"] == "no_advisory_recorded" or (
        status["kind"] == "undetermined" and not status.get("level")
    )


def line_problems(
    water: dict[str, Any],
    line: str,
    expected: str | None,
    agency: str,
    file_date: str | None,
) -> list[str]:
    """One water's freshness line against its records."""
    wid = water["id"]
    problems = []
    if expected:
        # The page shows the display name (0009), not the file's spelling.
        want = wording.last_updated(site.display_water(water)["name"], expected)
        if want not in line:
            problems.append(f"{wid}: line lacks {want!r}")
    if f"Source: {agency}" not in line:
        problems.append(f"{wid}: no source")
    listed = none_listed(water["status"])
    if file_date:
        if f"data dated {wording.date_label(file_date)}" not in line:
            problems.append(f"{wid}: no data date")
        said = f"No current advisory listed as of {wording.date_label(file_date)}."
        if listed and not line.startswith(said):
            problems.append(f"{wid}: no 'no current advisory' line")
    if not listed and "No current advisory" in line:
        problems.append(f"{wid}: 'no current advisory' on {water['status']['kind']}")
    if re.search(r"\bsafe\b", line, re.I):
        problems.append(f"{wid}: says safe")
    return problems


def freshness_problems(root: Path) -> list[str]:
    """Every water page against what its snapshot says it should show.
    Written from the snapshot's records and file dates, not from site.py."""
    snap = snap_of(root)
    files = {f["source"]: f.get("file_date") for f in snap["source_files"]}
    sitemap = dict(_ENTRY.findall((root / "sitemap.xml").read_text()))
    problems: list[str] = []
    for water in snap["waterbodies"]:
        loc = f"{site.DEFAULT_BASE_URL}water/{water['id']}/"
        page = (root / "water" / water["id"] / "index.html").read_text()
        found = _UPDATED.search(page)
        if not found:
            problems.append(f"{water['id']}: no freshness line")
            continue
        expected = expected_date(water, snap["run_date"])
        if date_modified(page) != expected:
            problems.append(f"{water['id']}: dateModified {date_modified(page)!r}")
        if loc in sitemap and (sitemap[loc] or None) != expected:
            problems.append(f"{water['id']}: sitemap lastmod {sitemap[loc]!r}")
        source = next(s for s in snap["sources"] if s["state"] == water["state"])
        problems += line_problems(
            water,
            text(found.group(1)),
            expected,
            source["agency"],
            files.get(source["id"]),
        )
    return problems


def test_every_water_page_is_dated_sourced_and_worded(traps: Path) -> None:
    snap = snap_of(traps)
    kinds = {w["status"]["kind"] for w in snap["waterbodies"]}
    # The fixture covers both sides of the rule and both states.
    assert {"advisory", "no_advisory_recorded"} <= kinds
    assert {"CA", "MO"} <= {w["state"] for w in snap["waterbodies"]}
    assert freshness_problems(traps) == []


def test_freshness_checker_catches_each_sabotage(traps: Path, tmp_path: Path) -> None:
    snap = snap_of(traps)
    advisory = next(w for w in snap["waterbodies"] if w["status"]["kind"] == "advisory")
    quiet = next(
        w for w in snap["waterbodies"] if w["status"]["kind"] == "no_advisory_recorded"
    )
    root = tmp_path / "sabotaged"
    site.build_site(snap, root)
    (root / "snapshot").mkdir(exist_ok=True)
    (root / "snapshot" / "v1.json").write_text(json.dumps(snap))
    assert freshness_problems(root) == []

    a = root / "water" / advisory["id"] / "index.html"
    raw = a.read_text()
    changed = raw.replace('"dateModified": "', '"dateModified": "1999-01-01x', 1)
    changed = changed.replace(
        '<p class="updated">',
        '<p class="updated"><strong>No current advisory listed as of Oct 9, 2026.</strong> ',
        1,
    )
    assert changed != raw
    a.write_text(changed)

    q = root / "water" / quiet["id"] / "index.html"
    raw = q.read_text()
    changed = re.sub(
        r"<strong>No current advisory listed as of [^<]*</strong>",
        "<strong>This lake is safe.</strong>",
        raw,
        count=1,
    )
    assert changed != raw
    q.write_text(changed)

    problems = freshness_problems(root)
    assert any(advisory["id"] in p and "dateModified" in p for p in problems)
    assert any(advisory["id"] in p and "on advisory" in p for p in problems)
    assert any(quiet["id"] in p and "no current advisory" in p for p in problems)
    assert any(quiet["id"] in p and "says safe" in p for p in problems)


def test_no_current_advisory_only_where_the_records_list_none() -> None:
    day = "2026-12-18"
    said = "No current advisory listed as of Dec 18, 2026."
    none = {"kind": "no_advisory_recorded", "lift_kind": "no_advisory_record"}
    assert wording.no_current_advisory(none, day) == said
    assert wording.no_current_advisory({"kind": "undetermined"}, day) == said
    # A level this site cannot read may be an advisory: nothing is said.
    odd = {"kind": "undetermined", "level": "Pink sign"}
    assert wording.no_current_advisory(odd, day) is None
    assert wording.no_current_advisory({"kind": "advisory"}, day) is None
    # Without the state's data date there is no "as of", so no sentence.
    assert wording.no_current_advisory(none, None) is None
    assert wording.last_updated("Lake Alpha", "2026-09-24") == (
        "Last updated Sep 24, 2026, the date of the newest record on file for "
        "Lake Alpha."
    )
    for line in (said, wording.LAST_UPDATED):
        assert "safe" not in line.casefold()


def _w(wid: str, name: str, county: str, posted: str = "2026-11-13") -> dict[str, Any]:
    return {
        "id": wid,
        "state": "CA",
        "name": name,
        "source_name": name,
        "counties": [county],
        "status": {"kind": "advisory", "tier": "caution", "posted": posted},
    }


def test_a_shared_name_keeps_its_date_when_the_county_will_not_fit() -> None:
    waters = [
        _w("ca-sb-big-bear-lake", "Big Bear Lake", "San Bernardino"),
        _w("ca-sb-big-bear-lake-2", "Big Bear Lake", "San Bernardino", "2026-08-18"),
        _w("ca-mono-bear-creek", "Bear Creek", "Mono"),
        _w("ca-inyo-bear-creek", "Bear Creek", "Inyo", "2026-08-18"),
    ]
    titles = site.unique_water_titles(waters, lambda w: True)
    # Before 0048 the first lost its level and date to the county.
    assert site.water_title("Big Bear Lake", "San Bernardino", waters[0]["status"]) == (
        "Big Bear Lake, San Bernardino algae advisories | Lake Notice"
    )
    assert titles["ca-sb-big-bear-lake"] == (
        "Big Bear Lake algae: Caution advisory, Nov 13, 2026"
    )
    assert titles["ca-sb-big-bear-lake-2"] == (
        "Big Bear Lake algae: Caution advisory, Aug 18, 2026"
    )
    # A county that fits with the date stays.
    assert titles["ca-mono-bear-creek"].startswith("Bear Creek, Mono County")
    assert len(set(titles.values())) == len(titles)
    assert all(len(t) <= site.TITLE_MAX for t in titles.values())


def test_a_county_is_dropped_only_when_the_title_stays_unique() -> None:
    # Same name, same level, same date: dropping the county would make two
    # identical titles, so both keep the plain county title.
    waters = [
        _w("ca-alameda-sf-bay-central", "San Francisco Bay, Central", "Alameda"),
        _w("ca-marin-sf-bay-central", "San Francisco Bay, Central", "Marin"),
        _w("ca-slo-unnamed-pond", "Unnamed pond", "San Luis Obispo"),
        _w("ca-slo-unnamed-pond-2", "Unnamed pond", "San Luis Obispo", "2026-01-02"),
    ]
    titles = site.unique_water_titles(waters, lambda w: True)
    assert titles["ca-alameda-sf-bay-central"].endswith("| Lake Notice")
    assert titles["ca-marin-sf-bay-central"].endswith("| Lake Notice")
    assert titles["ca-alameda-sf-bay-central"] != titles["ca-marin-sf-bay-central"]
    # "Unnamed pond" says nothing without its county, so it keeps it.
    assert "San Luis Obispo" in titles["ca-slo-unnamed-pond"]
    assert "San Luis Obispo" in titles["ca-slo-unnamed-pond-2"]
    # Negative control: without the uniqueness rule the two would collide.
    alt = [site.dated_water_title(w["name"], None, w["status"]) for w in waters[:2]]
    assert alt[0] is not None and alt[0] == alt[1]


def test_new_york_pages_carry_the_same_date_visibly_and_in_json_ld(
    tmp_path: Path,
) -> None:
    out = tmp_path / "ny-site"
    assert (
        cli.main(
            [
                "--fixture-page", str(PAGE),
                "--fixture-csv", str(TRAPS),
                "--run-today", "2026-10-12",
                "--history", str(tmp_path / "history.json"),
                "--site-out", str(out),
                "--ny-history", "on",
                "--ny-cache", str(Path(__file__).parent / "fixtures" / "ny"),
            ]
        )
        == 0
    )  # fmt: skip
    pages = sorted((out / "state" / "ny").glob("*/index.html"))
    assert pages
    for path in pages:
        page = path.read_text()
        found = _UPDATED.search(page)
        assert found, path
        modified = date_modified(page)
        assert modified, path
        assert f"Last updated {wording.date_label(modified)}," in text(found.group(1))
        # History only: never a status sentence (0020).
        assert "No current advisory" not in page
