"""Oregon is link-only: one link to the Oregon Health Authority's page, and
nothing copied from it (DECISIONS 0047).

Lake Notice asked the Oregon Health Authority (OHA) on 2026-11-02 whether it
may republish Oregon's recreational cyanobacteria advisories. OHA answered by
email on 2026-12-08 and asked for a link to its page instead, because its
advisories change and a copy can be out of date. So this module holds a link,
OHA's points in plain words, and a guard. It reads nothing from OHA: there is
no reader, no flag, no source entry and no fixture for Oregon.

``refuse_oregon_records`` is the guard. The site build calls it first, and
it refuses a snapshot that carries an Oregon water or an Oregon source.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

STATE = "OR"
AGENCY = "Oregon Health Authority"
AGENCY_SHORT = "OHA"

# Read once on 2026-12-08: HTTP 200, titled "Current Cyanobacteria
# Advisories". www.oregon.gov/robots.txt does not disallow it.
ADVISORIES_URL = (
    "https://www.oregon.gov/oha/PH/HEALTHYENVIRONMENTS/RECREATION/"
    "HARMFULALGAEBLOOMS/Pages/Blue-GreenAlgaeAdvisories.aspx"
)
# OHA's GovDelivery topic for cyanobacteria advisories (ORHA_197), as the
# 2026-10-12 state research recorded it. Empty leaves the sentence out.
ALERT_SIGNUP_URL = (
    "https://public.govdelivery.com/accounts/ORHA/subscriber/new?topic_id=ORHA_197"
)

ASKED_ON = dt.date(2026, 11, 2)
ANSWERED_ON = dt.date(2026, 12, 8)

# OHA's own phrase, quoted. Everything else is this project's wording.
OHA_PHRASE = "when in doubt, stay out"

# OHA's points from its 2026-12-08 answer, in plain words.
POINTS: tuple[str, ...] = (
    "Not every water in Oregon is monitored for blooms or their toxins.",
    "Conditions can change quickly. Check OHA's page as close as you can to "
    "the time you go.",
    "Learn the signs of a bloom before you go into the water.",
)

LINK_TEXT = "Current cyanobacteria advisories, on the Oregon Health Authority's website"
SIGNUP_TEXT = "Sign up for OHA's advisory alerts"
HOME_LINK_TEXT = "the Oregon Health Authority's current advisories page"


class OregonListed(ValueError):
    """A build was handed Oregon records. Oregon is link-only."""


def refuse_oregon_records(snap: dict[str, Any]) -> None:
    """Refuse a snapshot that names an Oregon water or an Oregon source."""
    found = [
        f"water {w.get('id')!r}"
        for w in snap.get("waterbodies", [])
        if w.get("state") == STATE or str(w.get("id", "")).startswith("or-")
    ]
    found += [
        f"source {s.get('id')!r}"
        for s in snap.get("sources", [])
        if s.get("state") == STATE
    ]
    if found:
        raise OregonListed(
            "Oregon is link-only at the Oregon Health Authority's request "
            f"(DECISIONS 0047); the snapshot carries {', '.join(found[:5])}"
        )
