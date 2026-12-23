"""The North Dakota reader, built behind a flag that is off.

docs/NORTH-DAKOTA-READER.md. The two fixtures under fixtures/states-invented/
are written by hand in the StoryMap's JSON shape with invented waters,
counties and results; no department data is committed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from test_flagged_states import ALL_FLAGS, INVENTED, RUN, build, build_args

from caalgae import cli, fetch, flagged, northdakota, sources

ND_PAGES = [INVENTED / "nd-item.json", INVENTED / "nd-story.json"]
FLAG = "LN_ENABLE_NORTH_DAKOTA"


@pytest.fixture(autouse=True)
def _flags_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    for flag in ALL_FLAGS:
        monkeypatch.delenv(flag, raising=False)


def pages() -> list[bytes]:
    return [p.read_bytes() for p in ND_PAGES]


def story() -> dict[str, Any]:
    doc: dict[str, Any] = json.loads(ND_PAGES[1].read_text(encoding="utf-8"))
    return doc


def nd_records() -> dict[str, northdakota.Record]:
    return {r.id: r for r in northdakota.normalize(pages(), RUN).records}


def _with_story(doc: dict[str, Any]) -> list[bytes]:
    return [ND_PAGES[0].read_bytes(), json.dumps(doc).encode()]


def _heading_key(doc: dict[str, Any], heading: str) -> str:
    for key, node in doc["nodes"].items():
        if node["type"] == "text" and node["data"].get("text") == heading:
            return str(key)
    raise AssertionError(heading)


# ---- the flag and the source -------------------------------------------------


@pytest.mark.parametrize("value", ["", "0"])
def test_unset_empty_and_zero_leave_north_dakota_off(value: str) -> None:
    assert flagged.enabled({FLAG: value}) == []


@pytest.mark.parametrize("value", ["yes", "true", " 1", "2"])
def test_any_other_north_dakota_value_refuses(value: str) -> None:
    with pytest.raises(flagged.FlagError, match=FLAG):
        flagged.enabled({FLAG: value})


def test_the_north_dakota_source_is_off_unlisted_and_held_for_share_alike() -> None:
    reader = flagged.READERS["ND"]
    source = reader.source
    assert source is sources.ND_DEQ_HAB
    assert source.enabled is False
    assert source.license.startswith("CC BY-SA")
    assert "share-alike" in source.rights
    assert source.attribution == ""
    assert source.lift_semantics == "none_recorded"
    assert source.id not in sources.SOURCES
    assert source not in sources.enabled_sources()
    assert sources.FLAGGED_SOURCES[source.id] is source
    assert reader.hold == northdakota.HOLD
    assert "share-alike" in reader.hold


def test_the_other_readers_keep_the_default_hold() -> None:
    for state in ("KS", "IA"):
        assert flagged.READERS[state].hold == flagged.DEFAULT_HOLD


# ---- a default build -----------------------------------------------------------


def test_a_default_build_is_byte_identical_with_or_without_the_north_dakota_reader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    with_nd, printed = build(tmp_path / "with", capsys)
    assert "snapshot.json" in with_nd
    monkeypatch.delitem(flagged.READERS, "ND")
    without, printed_without = build(tmp_path / "without", capsys)
    assert with_nd == without
    assert printed == printed_without


def test_the_north_dakota_flag_set_to_zero_builds_the_same_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    default, _ = build(tmp_path / "default", capsys)
    monkeypatch.setenv(FLAG, "0")
    zero, _ = build(
        tmp_path / "zero", capsys, "--state-review-out", str(tmp_path / "r")
    )
    assert zero == default
    assert not (tmp_path / "r").exists()


def test_a_default_run_never_reaches_north_dakota(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def refuse(_client: object) -> list[bytes]:
        raise AssertionError("North Dakota was fetched with its flag off")

    reader = flagged.READERS["ND"]
    monkeypatch.setitem(
        flagged.READERS,
        "ND",
        flagged.Reader(
            reader.state, reader.flag, reader.source, refuse, northdakota.normalize
        ),
    )
    build(tmp_path, capsys)


def test_a_north_dakota_fixture_never_turns_it_on(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = cli.main(build_args(tmp_path, "--state-fixture", f"ND={ND_PAGES[0]}"))
    assert code == 2
    assert "its flag is off" in capsys.readouterr().err
    assert not (tmp_path / "history.json").exists()


def test_north_dakota_on_writes_a_review_file_and_publishes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    default, _ = build(tmp_path / "default", capsys)
    monkeypatch.setenv(FLAG, "1")
    review = tmp_path / "review"
    on, printed = build(
        tmp_path / "on",
        capsys,
        "--state-fixture",
        f"ND={ND_PAGES[0]}",
        "--state-fixture",
        f"ND={ND_PAGES[1]}",
        "--state-review-out",
        str(review),
    )
    assert on == default
    assert "ND review only, not published: 8 records from 13 rows" in printed
    doc = json.loads((review / "nd-review.json").read_text(encoding="utf-8"))
    assert doc["not_published"] == northdakota.HOLD
    assert doc["flag"] == FLAG
    assert doc["source"]["license"].startswith("CC BY-SA")
    assert len(doc["records"]) == 8
    for name in on:
        assert "review" not in name


# ---- the reading ----------------------------------------------------------------


def test_each_status_line_is_an_advisory_in_the_departments_own_word() -> None:
    records = nd_records()
    watch = records["nd-invented-lake-invented-2026-07-28-watch"]
    assert (watch.level, watch.tier, watch.state) == ("WATCH", "other_advisory", "ND")
    assert watch.site_id == "nd-invented-lake-invented"
    assert (watch.water_name, watch.county_text) == ("Invented Lake", "Invented")
    assert watch.water_key == "nd|invented|invented lake"
    assert (watch.lat, watch.lon) == (None, None)
    assert watch.detail == (
        "Results received. Sample collected 07/21 shows low toxin levels, "
        "< 0.15 ppb. WATCH in effect."
    )
    remains = records["nd-invented-lake-invented-2026-09-14-advisory"]
    assert (remains.level, remains.tier) == ("ADVISORY", "other_advisory")
    still = records["nd-invented-bay-sample-2026-10-05-warning"]
    assert (still.level, still.tier) == ("WARNING", "other_advisory")


def test_the_list_an_entry_sits_in_is_not_its_level() -> None:
    # Invented Lake sits in "Watch" and in "Advisories"; each line keeps its
    # own word.
    records = nd_records()
    levels = {
        r.date.isoformat(): r.level
        for r in records.values()
        if r.site_id == "nd-invented-lake-invented"
    }
    assert levels == {
        "2026-07-28": "WATCH",
        "2026-08-26": "ADVISORY",
        "2026-09-14": "ADVISORY",
    }


def test_markup_is_stripped_and_a_place_note_is_kept() -> None:
    records = nd_records()
    tagged = records["nd-invented-reservoir-sample-2026-08-26-watch"]
    assert "<" not in tagged.detail
    assert tagged.detail.endswith("WATCH in effect.")
    twin = records["nd-invented-twin-lakes-north-south-2026-09-02-advisory"]
    assert twin.county_text == "North/South"
    assert twin.landmark == "multiple locations"
    assert twin.detail.startswith("multiple locations: Results received.")
    dash = records["nd-invented-dam-example-2026-07-14-watch"]
    assert (dash.water_name, dash.county_text) == ("Invented Dam", "Example")


def test_an_unknown_status_word_is_undetermined() -> None:
    record = nd_records()["nd-invented-bay-sample-2026-09-20-caution"]
    assert (record.level, record.tier, record.is_unrecognized) == (
        "CAUTION",
        "unknown",
        True,
    )
    assert not record.is_advisory


def test_north_dakota_never_records_an_end_or_no_advisory() -> None:
    for record in nd_records().values():
        assert record.explicit_no_advisory is False
        assert record.end_date is None
        assert record.end_kind == "none_recorded"
        assert record.tier in {"other_advisory", "unknown"}


def test_progress_lines_hidden_entries_and_notes_decide_nothing() -> None:
    records = nd_records()
    sites = {r.site_id for r in records.values()}
    # Only progress lines: no record at all, never "no advisory".
    assert "nd-invented-pond-invented" not in sites
    # Hidden entries (last season's, a "no active warnings" note) are skipped.
    assert "nd-old-invented-lake-invented" not in sites
    # "Monitoring Concluded for 2026" is a note, not a water.
    assert not any("monitoring" in s for s in sites)
    assert len(records) == 8


def test_north_dakota_quarantines_what_it_cannot_place() -> None:
    result = northdakota.normalize(pages(), RUN)
    assert result.rows_read == 13
    assert dict(result.quarantine) == {
        "an example entry": 1,
        "a status line whose year has two digits": 1,
        "a status line dated outside 2015 to the run date": 1,
        "a status line with no date": 1,
        "a status line whose date is not a date": 1,
        "the same status on the same water and day twice": 1,
    }


def test_north_dakota_never_invents_a_level() -> None:
    raw = ND_PAGES[1].read_text(encoding="utf-8")
    for record in nd_records().values():
        assert f"{record.level} " in raw


# ---- refusals ----------------------------------------------------------------------


def test_a_changed_license_refuses_the_read() -> None:
    item = json.loads(ND_PAGES[0].read_text(encoding="utf-8"))
    item["licenseInfo"] = "<p>All rights reserved.</p>"
    body = json.dumps(item).encode()
    with pytest.raises(northdakota.NorthDakotaRefused, match="no longer says CC BY-SA"):
        northdakota.normalize([body, ND_PAGES[1].read_bytes()], RUN)


@pytest.mark.parametrize("heading", list(northdakota.LISTS))
def test_a_missing_list_refuses_the_read(heading: str) -> None:
    doc = story()
    doc["nodes"][_heading_key(doc, heading)]["data"]["text"] = "Renamed"
    with pytest.raises(northdakota.NorthDakotaRefused, match=repr(heading)):
        northdakota.normalize(_with_story(doc), RUN)


def test_a_repeated_list_refuses_the_read() -> None:
    doc = story()
    doc["nodes"][_heading_key(doc, "Watch")]["data"]["text"] = "Under Investigation"
    with pytest.raises(northdakota.NorthDakotaRefused, match="two 'Under"):
        northdakota.normalize(_with_story(doc), RUN)


def test_lists_with_no_status_line_are_refused_not_read_as_no_advisory() -> None:
    doc = story()
    for node in doc["nodes"].values():
        if node["type"] == "tour":
            for place in node["data"]["places"]:
                place["config"] = {"isHidden": True}
    with pytest.raises(northdakota.NorthDakotaRefused, match="empty read"):
        northdakota.normalize(_with_story(doc), RUN)


@pytest.mark.parametrize(
    ("bodies", "match"),
    [
        ([b"{}"], "2 documents, not 1"),
        ([b"<html>", b"{}"], "item is not JSON"),
        ([b"[]", b"{}"], "item is not an object"),
        ([ND_PAGES[0].read_bytes(), b"\xff\xfe"], "story is not JSON"),
        ([ND_PAGES[0].read_bytes(), b"[]"], "story is not an object"),
        ([ND_PAGES[0].read_bytes(), b'{"nodes": {}}'], "no nodes or root"),
    ],
)
def test_north_dakota_refuses_a_changed_read_whole(
    bodies: list[bytes], match: str
) -> None:
    with pytest.raises(northdakota.NorthDakotaRefused, match=match):
        northdakota.normalize(bodies, RUN)


# ---- the fetch -----------------------------------------------------------------------


def test_north_dakota_fetch_reads_robots_then_the_item_and_story_politely() -> None:
    seen: list[str] = []
    bodies = pages()

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        assert request.headers["User-Agent"] == fetch.USER_AGENT
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\n")
        return httpx.Response(
            200, content=bodies[1 if request.url.path.endswith("/data") else 0]
        )

    slept: list[float] = []
    client = httpx.Client(
        transport=httpx.MockTransport(handler), headers={"User-Agent": fetch.USER_AGENT}
    )
    assert northdakota.fetch_pages(client, sleep=slept.append) == bodies
    assert seen == [
        "https://www.arcgis.com/robots.txt",
        northdakota.item_url(),
        northdakota.story_url(),
    ]
    assert slept == [northdakota.POLITE_DELAY_SECONDS]


@pytest.mark.parametrize("robots", ["403", "disallow"])
def test_north_dakota_fetch_stops_at_robots(robots: str) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        if robots == "403":
            return httpx.Response(403)
        return httpx.Response(200, text="User-agent: *\nDisallow: /sharing/\n")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(fetch.RobotsOffLimits):
        northdakota.fetch_pages(client, sleep=lambda _s: None)
    assert seen == ["/robots.txt"]


def test_north_dakota_fetch_refuses_an_http_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(503)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(fetch.FetchError, match="item returned HTTP 503"):
        northdakota.fetch_pages(client, sleep=lambda _s: None)


def test_a_failed_north_dakota_read_refuses_the_run_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv(FLAG, "1")
    broken = tmp_path / "broken.json"
    broken.write_text("{}", encoding="utf-8")
    code = cli.main(
        build_args(
            tmp_path / "out",
            "--state-fixture",
            f"ND={ND_PAGES[0]}",
            "--state-fixture",
            f"ND={broken}",
        )
    )
    assert code == 2
    assert "nothing published" in capsys.readouterr().err
    assert not (tmp_path / "out" / "history.json").exists()


def test_north_dakota_on_without_a_fixture_reads_through_the_reader(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(northdakota, "POLITE_DELAY_SECONDS", 0.0)
    bodies = pages()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(
            200, content=bodies[1 if request.url.path.endswith("/data") else 0]
        )

    def client() -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(handler))

    flagged.review(
        run_date=RUN,
        fixtures={},
        out_dir=None,
        site_out=None,
        environ={FLAG: "1"},
        client_factory=client,
    )
    assert "ND review only" in capsys.readouterr().out


# ---- the copy rules ----------------------------------------------------------------


def test_no_north_dakota_record_says_safe_or_clear() -> None:
    for record in nd_records().values():
        for text in (record.level, record.detail, record.landmark):
            lowered = text.lower()
            assert "safe" not in lowered
            assert "all clear" not in lowered
            assert "all-clear" not in lowered
            assert "no advisory" not in lowered
