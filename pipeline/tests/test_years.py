"""California advisory postings by year (DECISIONS 0050): /advisories/years/
and /advisories/<year>/, off on main.

Every count is the state's own records, dated by the state's file. A month
with no posting says "None on file", never a zero; a water missing from a
year is not a finding; a year below the page threshold gets no page. Each
negative control checks that its sabotage applied.
"""

from __future__ import annotations

import datetime as dt
import html
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from test_site import affirmative_safety_claims

from caalgae import history as hist
from caalgae import site as site_mod
from caalgae import snapshot, years
from caalgae.normalize import Record, water_key
from caalgae.sources import CA_SWRCB_FHAB

RUN = dt.date(2026, 11, 3)
INFO = {
    "source": "ca-swrcb-fhab",
    "url": "https://publish.data.ca.gov/x/hab-responses_2026-11-03.csv",
    "file_name": "hab-responses_2026-11-03.csv",
    "file_date": "2026-11-03",
    "fetched_at": "2026-11-03T14:00:00Z",
    "rows_read": 10,
    "quarantined": 0,
}
TIERS = {
    "Danger": "danger",
    "Warning": "warning",
    "Caution": "caution",
    "Algal mat alert sign": "other_advisory",
    "None": "no_advisory",
}
_TAG = re.compile(r"<[^>]+>")


def rec(rid: str, name: str, county: str, day: str, level: str) -> Record:
    tier = TIERS[level]
    return Record(
        id=rid,
        source=CA_SWRCB_FHAB.id,
        state="CA",
        site_id=f"r{rid}",
        water_key=water_key(name, county),
        water_name=name,
        county_text=county,
        landmark="Boat ramp",
        lat=34.0 + int(rid) * 0.001,
        lon=-118.0,
        date=dt.date.fromisoformat(day),
        level=level,
        tier=tier,
        explicit_no_advisory=tier == "no_advisory",
        end_date=None,
        detail="",
        stamp=None,
    )


def records() -> list[Record]:
    """2025: 4 postings at 2 waters (and one "None", not a posting).
    2026 so far: 2 postings at 1 water. 2019: 1 posting."""
    return [
        rec("1", "Alpha Lake", "Kern", "2025-06-10", "Caution"),
        rec("2", "Alpha Lake", "Kern", "2025-08-01", "Danger"),
        rec("3", "Alpha Lake", "Kern", "2025-09-12", "Caution"),
        rec("4", "Beta Reservoir", "Lake", "2025-08-20", "Algal mat alert sign"),
        rec("5", "Beta Reservoir", "Lake", "2025-10-01", "None"),
        rec("6", "Alpha Lake", "Kern", "2026-02-03", "Warning"),
        rec("7", "Alpha Lake", "Kern", "2026-07-04", "Caution"),
        rec("8", "Gamma Pond", "Kern", "2019-07-04", "Caution"),
    ]


def snap_of(recs: list[Record]) -> dict[str, Any]:
    h = hist.merge(hist.empty(), recs, run_date=RUN, file_info=INFO)
    snap = snapshot.build(
        h,
        run_date=RUN,
        generated_at=dt.datetime(2026, 11, 3, 14, tzinfo=dt.UTC),
        quarantine=Counter(),
    )
    snapshot.validate(snap)
    return snap


@pytest.fixture
def low_threshold(monkeypatch: pytest.MonkeyPatch) -> None:
    """The fixture years are small; a threshold of 2 gives 2025 and 2026 a
    page and leaves 2019 (1 posting) without one."""
    monkeypatch.setattr(years, "MIN_POSTINGS", 2)


def build(tmp: Path, snap: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(years, "ENABLED", True)
    site_mod.build_site(snap, tmp, ga4_measurement_id="")
    return tmp


def text(page: Path) -> str:
    return html.unescape(re.sub(r"\s+", " ", _TAG.sub(" ", page.read_text("utf-8"))))


def summaries() -> list[years.YearSummary]:
    snap = snap_of(records())
    return years.summarize(
        snap["waterbodies"], file_date=dt.date(2026, 11, 3), place=lambda w: "here"
    )


# -- counting -----------------------------------------------------------------


def test_counts_postings_waters_and_levels_per_year() -> None:
    by_year = {s.year: s for s in summaries()}
    assert sorted(by_year) == [2019, 2025, 2026]
    y25 = by_year[2025]
    assert (y25.postings, y25.water_count, y25.counties) == (4, 2, 2)
    assert y25.by_tier == {"danger": 1, "caution": 2, "other_advisory": 1}
    assert not y25.partial
    alpha = y25.waters[0]
    assert (alpha.name, alpha.postings, alpha.first, alpha.last) == (
        "Alpha Lake",
        3,
        "2025-06-10",
        "2025-09-12",
    )
    assert alpha.highest["tier"] == "danger"
    assert alpha.highest["date"] == "2025-08-01"


def test_a_none_record_is_not_a_posting() -> None:
    (y25,) = [s for s in summaries() if s.year == 2025]
    beta = next(w for w in y25.waters if w.name == "Beta Reservoir")
    assert beta.postings == 1
    assert beta.last == "2025-08-20"


def test_withdrawn_records_and_dates_past_the_file_are_not_counted() -> None:
    snap = snap_of(records())
    for water in snap["waterbodies"]:
        for r in water["records"]:
            if r["id"] == "2":
                r["removed_from_source"] = "2026-11-01"
    by_year = {
        s.year: s
        for s in years.summarize(
            snap["waterbodies"], file_date=dt.date(2026, 7, 1), place=lambda w: ""
        )
    }
    assert by_year[2025].postings == 3
    assert by_year[2025].by_tier.get("danger") is None
    # 2026-07-04 is after a file dated 2026-07-01, so it cannot be real.
    assert by_year[2026].postings == 1
    # Negative control: the same data with a later file counts it.
    later = {
        s.year: s
        for s in years.summarize(
            snap["waterbodies"], file_date=dt.date(2026, 11, 3), place=lambda w: ""
        )
    }
    assert later[2026].postings == 2


def test_missouri_is_not_counted() -> None:
    snap = snap_of(records())
    for water in snap["waterbodies"]:
        water["state"] = "MO"
    assert years.summarize(snap["waterbodies"], file_date=RUN, place=str) == []


def test_the_current_year_lists_only_the_months_the_file_reached() -> None:
    by_year = {s.year: s for s in summaries()}
    y26 = by_year[2026]
    assert y26.partial
    assert [m for m, _, _ in y26.months] == list(range(1, 12))
    assert [m for m, _, _ in by_year[2025].months] == list(range(1, 13))


# -- pages --------------------------------------------------------------------


def test_off_by_default_writes_no_page_and_no_link(tmp_path: Path) -> None:
    assert years.ENABLED is False
    site_mod.build_site(snap_of(records()), tmp_path, ga4_measurement_id="")
    assert not (tmp_path / "advisories" / "years").exists()
    assert not (tmp_path / "advisories" / "2025").exists()
    assert (
        "advisories/years/" not in (tmp_path / "advisories" / "index.html").read_text()
    )
    assert "advisories/20" not in (tmp_path / "sitemap.xml").read_text()


def test_on_writes_the_hub_and_a_page_per_year_over_the_threshold(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, low_threshold: None
) -> None:
    out = build(tmp_path, snap_of(records()), monkeypatch)
    assert (out / "advisories" / "years" / "index.html").exists()
    assert (out / "advisories" / "2025" / "index.html").exists()
    assert (out / "advisories" / "2026" / "index.html").exists()
    # 2019 has one posting: counted on the hub, no page of its own.
    assert not (out / "advisories" / "2019").exists()
    hub = text(out / "advisories" / "years" / "index.html")
    assert "2019 1 1 1" in hub
    sitemap = (out / "sitemap.xml").read_text()
    assert "advisories/2025/</loc><lastmod>2025-09-12" in sitemap
    assert "advisories/years/" in sitemap
    assert "advisories/years/" in (out / "advisories" / "index.html").read_text()


def test_negative_control_the_threshold_decides_which_years_get_a_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(years, "MIN_POSTINGS", 1)
    out = build(tmp_path, snap_of(records()), monkeypatch)
    assert (out / "advisories" / "2019" / "index.html").exists()


def test_no_year_over_the_threshold_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = build(tmp_path, snap_of(records()), monkeypatch)  # MIN_POSTINGS 100
    assert not (out / "advisories" / "years").exists()
    assert "advisories/years/" not in (out / "advisories" / "index.html").read_text()


def test_the_year_page_says_what_a_count_is_and_is_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, low_threshold: None
) -> None:
    out = build(tmp_path, snap_of(records()), monkeypatch)
    page = text(out / "advisories" / "2025" / "index.html")
    assert (
        "As of the state's file dated Nov 3, 2026, California's records list "
        "4 advisory postings in 2025 (Danger 1, Caution 2 and other levels 1), "
        "at 2 waters in 2 counties." in page
    )
    assert "A count of postings is not a count of blooms" in page
    assert "is not a finding that it had no bloom in 2025" in page
    assert "Danger advisory, Aug 1, 2025" in page
    assert "Algal mat alert sign, Aug 20, 2025" in page
    current = text(out / "advisories" / "2026" / "index.html")
    assert "postings in 2026 so far" in current


def test_an_empty_month_says_none_on_file_never_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, low_threshold: None
) -> None:
    out = build(tmp_path, snap_of(records()), monkeypatch)
    page = text(out / "advisories" / "2025" / "index.html")
    assert "January None on file" in page
    assert "June 1 1" in page
    rows = re.findall(
        r"<td>0</td>", (out / "advisories" / "2025" / "index.html").read_text()
    )
    assert rows == []


def test_no_year_page_claims_a_water_is_safe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, low_threshold: None
) -> None:
    out = build(tmp_path, snap_of(records()), monkeypatch)
    for rel in ("advisories/years", "advisories/2025", "advisories/2026"):
        assert affirmative_safety_claims(text(out / rel / "index.html")) == [], rel


def test_titles_and_descriptions_fit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, low_threshold: None
) -> None:
    out = build(tmp_path, snap_of(records()), monkeypatch)
    for rel in ("advisories/years", "advisories/2025", "advisories/2026"):
        raw = (out / rel / "index.html").read_text()
        title_match = re.search(r"<title>(.*?)</title>", raw)
        desc_match = re.search(r'name="description" content="(.*?)"', raw)
        assert title_match and desc_match, rel
        title = html.unescape(title_match.group(1))
        desc = html.unescape(desc_match.group(1))
        assert len(title) <= site_mod.TITLE_MAX, title
        assert len(desc) <= site_mod.DESCRIPTION_MAX, desc
    assert (
        "California algae advisories in 2025: 2 waters"
        in (out / "advisories" / "2025" / "index.html").read_text()
    )


def test_while_california_is_unavailable_the_pages_say_so_and_drop_so_far(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, low_threshold: None
) -> None:
    snap = snap_of(records())
    for mode in snap["state_status"]:
        if mode["state"] == "CA":
            mode.update(mode="unavailable", since="2026-10-20", reason="test")
    out = build(tmp_path, snap, monkeypatch)
    page = text(out / "advisories" / "2026" / "index.html")
    assert "stopped reaching Lake Notice on Oct 20, 2026" in page
    assert "so far" not in page
    assert "stopped reaching Lake Notice" in text(
        out / "advisories" / "years" / "index.html"
    )
    # Negative control: the live build has neither.
    live = build(tmp_path / "live", snap_of(records()), monkeypatch)
    assert "stopped reaching" not in text(live / "advisories" / "2026" / "index.html")


def test_no_california_file_on_record_writes_nothing_and_links_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, low_threshold: None
) -> None:
    snap = snap_of(records())
    snap["source_files"] = [
        f for f in snap["source_files"] if f["source"] != "ca-swrcb-fhab"
    ]
    out = build(tmp_path, snap, monkeypatch)
    assert not (out / "advisories" / "years").exists()
    assert not (out / "advisories" / "2025").exists()
    assert "advisories/years/" not in (out / "advisories" / "index.html").read_text()
