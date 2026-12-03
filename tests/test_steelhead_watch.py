import json
from pathlib import Path

import steelhead_watch as sw

ROOT = Path(__file__).resolve().parent.parent
PATS = sw.name_patterns(json.loads((ROOT / "waters.json").read_text())["waters"])


def run(text):
    return sw.find(text, PATS)


def test_march_2026_northwest_report():
    # ODFW Northwest Zone Recreation Report, March 27, 2026
    hits = run("Coffenbury Lake, Vernonia Pond, Lost Lake, and Sunset Lake have all been "
               "stocked with hundreds of surplus hatchery winter steelhead (over 600 in "
               "Coffenbury). Good luck out there.")
    assert len(hits) == 1
    h = hits[0]
    for name in ("Coffenbury Lake", "Vernonia Pond", "Lost Lake", "Sunset Lake"):
        assert name in h["waters"]
    assert h["ambiguous"] == "yes"          # several waters in the app are called Lost Lake
    assert h["count_mentioned"] == "600"


def test_transport_count():
    # ODFW 2026 Winter Steelhead Roundup, Jan 6, 2026
    hits = run("Big Creek Hatchery had enough fish to release 500 back to fishery and "
               "transport 120 steelhead to Coffenbury Lake last week.")
    assert len(hits) == 1 and hits[0]["water_ids"] == "or-coffenbury-lake"
    assert hits[0]["count_mentioned"] == "120"


def test_rainbow_trout_and_river_steelhead_ignored():
    assert run("Coffenbury, Lost Lake and Vernonia pond are getting another stocking "
               "this week with hatchery rainbow trout.") == []
    assert run("Hatchery steelhead are being caught on the Wilson River after the rain.") == []
    assert run("Hebo Lake and Town Lake were stocked with trophy trout a couple weeks ago.") == []
