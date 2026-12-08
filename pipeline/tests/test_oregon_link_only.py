"""Oregon is link-only (DECISIONS 0047).

The Oregon Health Authority asked on 2026-12-08 for a link to its page and
no copy of its advisories. These tests fail if a later change adds an Oregon
reader, flag, source, fixture, page or record, or changes the words on the
about page without changing them here.

Each checker has a negative control that first asserts the sabotage changed
its input, then asserts the checker fails.
"""

from __future__ import annotations

import copy
import html
import json
import re
from pathlib import Path
from typing import Any

import pytest
from paths import FIXTURES
from test_site import affirmative_safety_claims, build, pages

from caalgae import flagged, oregon, site, sources

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "pipeline" / "src" / "caalgae"
_SECTION = re.compile(r'<h2 id="oregon">.*?(?=<h2 )', re.S)
_HREF = re.compile(r'href="([^"]+)"')

# The exact words of the about page's Oregon section, as a reader sees them.
SECTION_TEXT = (
    "Oregon "
    "Lake Notice does not list Oregon's cyanobacteria (toxic algae) "
    "advisories. We asked the Oregon Health Authority (OHA) whether we could "
    "republish its list. On Dec 8, 2026 OHA asked us to link to its page and "
    "not copy it, because its advisories change and a copy can be out of "
    "date. The link below is all of Lake Notice's Oregon coverage: no Oregon "
    "water has a page, a status or a date on this site. "
    "Current cyanobacteria advisories, on the Oregon Health Authority's "
    "website "
    "OHA's points for anyone going to the water, in our words: "
    "Not every water in Oregon is monitored for blooms or their toxins. "
    "Conditions can change quickly. Check OHA's page as close as you can to "
    "the time you go. "
    "Learn the signs of a bloom before you go into the water. "
    "OHA's phrase is “when in doubt, stay out.” "
    "A water that is not on OHA's page may still have a bloom. Lake Notice "
    "is independent, and OHA has not reviewed or approved this page."
)
HOME_TEXT = (
    "Oregon is not listed here, at the Oregon Health Authority's request. "
    "Check the Oregon Health Authority's current advisories page (why Lake "
    "Notice only links)."
)


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build(tmp_path_factory.mktemp("oregon"))


def words(fragment: str) -> str:
    inline = re.sub(r"</?a\b[^>]*>", "", fragment)
    text = html.unescape(re.sub(r"<[^>]+>", " ", inline))
    return re.sub(r"\s+", " ", text).strip()


def section(root: Path) -> str:
    found = _SECTION.search((root / "about" / "index.html").read_text("utf-8"))
    assert found, "the about page has no Oregon section"
    return found.group(0)


# -- nothing reads Oregon -------------------------------------------------------


def reader_problems() -> list[str]:
    """Ways Oregon could be read or listed again."""
    problems = []
    if oregon.STATE in flagged.READERS:
        problems.append("an Oregon reader is registered")
    if any("OREGON" in r.flag for r in flagged.READERS.values()):
        problems.append("an Oregon flag exists")
    for registry in (sources.SOURCES, sources.FLAGGED_SOURCES):
        problems += [
            f"source {s.id} is Oregon's"
            for s in registry.values()
            if s.state == oregon.STATE or "oregon" in s.dataset_url.lower()
        ]
    if oregon.STATE in site.STATE_NAMES or oregon.STATE in site.STATE_SOURCE:
        problems.append("Oregon is a listed state")
    for name in ("fetch_pages", "normalize", "FIELDS", "QUERY_URL"):
        if hasattr(oregon, name):
            problems.append(f"oregon.{name} exists")
    return problems


def test_no_reader_flag_source_or_listed_state() -> None:
    assert reader_problems() == []


def test_reader_check_catches_each_way_back(monkeypatch: pytest.MonkeyPatch) -> None:
    kansas = flagged.READERS["KS"]
    monkeypatch.setitem(
        flagged.READERS,
        "OR",
        flagged.Reader(
            "OR",
            "LN_ENABLE_OREGON",
            kansas.source,
            kansas.fetch_pages,
            kansas.normalize,
        ),
    )
    monkeypatch.setitem(site.STATE_NAMES, "OR", "Oregon")
    monkeypatch.setattr(oregon, "fetch_pages", lambda client: [], raising=False)
    assert reader_problems() == [
        "an Oregon reader is registered",
        "an Oregon flag exists",
        "Oregon is a listed state",
        "oregon.fetch_pages exists",
    ]


def test_no_source_file_reads_the_agency_s_list() -> None:
    # The list's address and the reader's flag appear nowhere in the package,
    # the workflows or the fixtures.
    needles = ("CurrentCyanobacteriaAdvisories", "_api/web", "LN_ENABLE_OREGON")
    files = [
        *SRC.rglob("*.py"),
        *SRC.rglob("*.jinja"),
        *(ROOT / ".github" / "workflows").glob("*.y*ml"),
        *(p for p in FIXTURES.rglob("*") if p.is_file()),
    ]
    assert len(files) > 40
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for needle in needles:
            assert needle not in text, f"{path.relative_to(ROOT)} has {needle}"
    assert not list(FIXTURES.rglob("or-*")), "an Oregon fixture is committed"


def test_the_flag_no_longer_does_anything(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LN_ENABLE_OREGON", "1")
    assert flagged.enabled() == []
    with pytest.raises(flagged.FlagError):
        flagged.parse_fixtures(["OR=anything.json"])


# -- the guard ------------------------------------------------------------------


def snapshot(root: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((root / "snapshot" / "v1.json").read_text())
    return loaded


def test_the_real_snapshot_passes_the_guard(built: Path) -> None:
    snap = snapshot(built)
    assert snap["waterbodies"] and snap["sources"]
    oregon.refuse_oregon_records(snap)
    oregon.refuse_oregon_records({})


@pytest.mark.parametrize("how", ["state", "id", "source"])
def test_a_snapshot_with_an_oregon_record_is_refused(
    built: Path, tmp_path: Path, how: str
) -> None:
    snap = snapshot(built)
    changed = copy.deepcopy(snap)
    if how == "state":
        changed["waterbodies"][0]["state"] = "OR"
    elif how == "id":
        changed["waterbodies"][0]["id"] = "or-invented-lake"
    else:
        changed["sources"].append({**changed["sources"][0], "state": "OR"})
    assert changed != snap  # the sabotage applied
    with pytest.raises(oregon.OregonListed, match="link-only"):
        oregon.refuse_oregon_records(changed)
    out = tmp_path / "site"
    with pytest.raises(oregon.OregonListed):
        site.build_site(changed, out)
    assert not out.exists(), "a refused build wrote files"


def test_a_refused_build_leaves_the_last_site_alone(
    built: Path, tmp_path: Path
) -> None:
    snap = snapshot(built)
    out = tmp_path / "site"
    site.build_site(snap, out)
    before = (out / "index.html").read_bytes()
    snap["waterbodies"][0]["state"] = "OR"
    with pytest.raises(oregon.OregonListed):
        site.build_site(snap, out)
    assert (out / "index.html").read_bytes() == before


# -- the pages ------------------------------------------------------------------


def page_problems(root: Path) -> list[str]:
    """Oregon pages or records in a built site."""
    problems = []
    if (root / "state" / "or").exists():
        problems.append("state/or/ exists")
    problems += [
        f"{p.parent.name} is an Oregon water page"
        for p in (root / "water").glob("or-*/index.html")
    ]
    sitemap = (root / "sitemap.xml").read_text(encoding="utf-8")
    if "/state/or/" in sitemap or "/water/or-" in sitemap:
        problems.append("the sitemap lists an Oregon page")
    snap = snapshot(root)
    if any(w["state"] == "OR" for w in snap["waterbodies"]):
        problems.append("the snapshot has an Oregon water")
    if any(s["state"] == "OR" for s in snap["sources"]):
        problems.append("the snapshot has an Oregon source")
    return problems


def test_no_oregon_page_or_record_is_built(built: Path) -> None:
    assert len(pages(built)) > 20
    assert page_problems(built) == []


def test_page_check_catches_an_oregon_page(built: Path, tmp_path: Path) -> None:
    import shutil

    root = tmp_path / "copy"
    shutil.copytree(built, root)
    (root / "state" / "or").mkdir(parents=True)
    (root / "water" / "or-invented-lake").mkdir()
    (root / "water" / "or-invented-lake" / "index.html").write_text("x")
    snap = snapshot(root)
    snap["waterbodies"][0]["state"] = "OR"
    (root / "snapshot" / "v1.json").write_text(json.dumps(snap))
    assert page_problems(root) == [
        "state/or/ exists",
        "or-invented-lake is an Oregon water page",
        "the snapshot has an Oregon water",
    ]


def test_the_about_section_says_exactly_this(built: Path) -> None:
    assert words(section(built)) == SECTION_TEXT


def test_the_section_has_one_link_and_no_rows(built: Path) -> None:
    raw = section(built)
    assert _HREF.findall(html.unescape(raw)) == [oregon.ADVISORIES_URL]
    assert oregon.ADVISORIES_URL.startswith("https://www.oregon.gov/oha/")
    assert raw.count("<li>") == len(oregon.POINTS) + 1
    for mark in ("<table", "<tr", "<time", "<dl", "<img", 'class="status'):
        assert mark not in raw, mark


def test_the_section_quotes_the_agency_s_phrase_as_its_own(built: Path) -> None:
    text = words(section(built))
    assert f"OHA's phrase is “{oregon.OHA_PHRASE}.”" in text
    assert text.count(oregon.OHA_PHRASE) == 1


def claim_problems(text: str) -> list[str]:
    """Words that would read as a status or a clearance for an Oregon water."""
    banned = re.compile(
        r"\b(?:safe|safety|all[- ]clear|in effect|lifted|no advisory|"
        r"no advisories|endorsed|official)\b",
        re.I,
    )
    return [*banned.findall(text), *affirmative_safety_claims(text)]


def test_the_section_states_no_status_and_clears_no_water(built: Path) -> None:
    assert claim_problems(SECTION_TEXT) == []
    assert claim_problems(words(section(built))) == []
    assert "may still have a bloom" in SECTION_TEXT
    assert "all of Lake Notice's Oregon coverage" in SECTION_TEXT


@pytest.mark.parametrize(
    "added",
    [
        "Invented Lake: advisory in effect.",
        "Invented Lake: advisory lifted Dec 1.",
        "Invented Lake is safe to swim in.",
        "No advisories at Invented Lake.",
    ],
)
def test_claim_check_catches_a_status_or_a_clearance(added: str) -> None:
    sabotaged = f"{SECTION_TEXT} {added}"
    assert sabotaged != SECTION_TEXT
    assert claim_problems(sabotaged) != []


def test_an_added_row_changes_the_section(built: Path) -> None:
    raw = section(built)
    sabotaged = raw.replace("</ul>", "<li>Invented Lake: advisory</li></ul>", 1)
    assert sabotaged != raw  # the sabotage applied
    assert words(sabotaged) != SECTION_TEXT
    assert sabotaged.count("<li>") != len(oregon.POINTS) + 1


def signup_problems(text: str) -> list[str]:
    """An alert sign-up link or sentence, which was never verified."""
    return re.findall(r"govdelivery|subscriber|sign[- ]?up|subscribe", text, re.I)


def test_no_unverified_sign_up_link_anywhere(built: Path) -> None:
    assert not hasattr(oregon, "ALERT_SIGNUP_URL")
    assert not hasattr(oregon, "SIGNUP_TEXT")
    assert signup_problems(section(built)) == []
    for name in ("index.html", "llms.txt"):
        text = (built / name).read_text(encoding="utf-8")
        assert "govdelivery" not in text.lower(), name


def test_sign_up_check_catches_a_sign_up_link(built: Path) -> None:
    raw = section(built)
    link = '<a href="https://public.govdelivery.com/x">Sign up for alerts</a>'
    sabotaged = raw.replace("</a></p>", f"</a> {link}</p>", 1)
    assert sabotaged != raw  # the sabotage applied
    assert signup_problems(sabotaged) != []


def test_home_points_to_the_agency_and_to_the_reason(built: Path) -> None:
    raw = (built / "index.html").read_text(encoding="utf-8")
    line = re.search(r'<p id="oregon-link">.*?</p>', raw, re.S)
    assert line
    assert words(line.group(0)) == HOME_TEXT
    assert _HREF.findall(html.unescape(line.group(0))) == [
        oregon.ADVISORIES_URL,
        "./about/#oregon",
    ]
    assert claim_problems(HOME_TEXT) == []


def test_llms_txt_names_the_agency_s_page_and_no_oregon_page(built: Path) -> None:
    text = (built / "llms.txt").read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if "Oregon" in line]
    assert len(lines) == 1
    assert oregon.ADVISORIES_URL in lines[0]
    assert "not listed on this site" in lines[0]
    assert "/state/or/" not in text


def test_only_home_about_and_llms_txt_mention_oregon(built: Path) -> None:
    named = sorted(
        str(p.relative_to(built))
        for p in built.rglob("*")
        if p.is_file()
        and p.suffix in {".html", ".txt", ".xml", ".json"}
        and "oregon" in p.read_text(encoding="utf-8", errors="replace").lower()
    )
    assert named == ["about/index.html", "index.html", "llms.txt"]


# -- the record of the answer -----------------------------------------------------


def test_the_license_doc_records_the_answer_without_contact_details() -> None:
    doc = (ROOT / "docs" / "LICENSES-AND-ATTRIBUTION.md").read_text(encoding="utf-8")
    start = doc.index("## Oregon: link only")
    part = re.sub(r"\s+", " ", doc[start : doc.index("\n## ", start + 1)])
    assert "2026-12-08" in part and "2026-11-02" in part
    assert "Recreational Waters Specialist" in part
    assert "by email" in part
    assert "@" not in part, "the section carries an email address"
    assert not re.search(r"\d{3}[-.) ]\s?\d{3}[-.]\d{4}", part), "a phone number"
