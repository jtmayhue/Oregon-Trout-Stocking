#!/usr/bin/env python3
"""
Surplus hatchery steelhead put into lakes and ponds, as ODFW reports them.

Some winters ODFW trucks surplus adult hatchery steelhead into a handful of
lakes and ponds (Coffenbury, Vernonia Pond, Lost Lake, Sunset Lake, Cape
Meares, Loren's Pond, Olalla Reservoir...). These releases are not on the
stocking schedule and the zone reports mention them only in prose, e.g. the
Northwest Zone report of March 27, 2026: "Coffenbury Lake, Vernonia Pond, Lost
Lake, and Sunset Lake have all been stocked with hundreds of surplus hatchery
winter steelhead (over 600 in Coffenbury)."

This reads EVERY archived zone report (archive/raw/<date>/<zone>.html) and
logs each sentence that names steelhead, a release word and a lake, pond or
reservoir from waters.json. Like report_tables.py it is idempotent, backfills
on its own and never fails the workflow. The output is a watch log for a
person to review (is this reported often enough to put in the app?), not data
the app reads.

    python steelhead_watch.py --archive ./archive --waters ./waters.json \
        --out ./archive/steelhead_lake_releases.csv
"""
import argparse, csv, json, re, sys
from pathlib import Path

from bs4 import BeautifulSoup

RELEASE = re.compile(r"\b(stock(?:ed|ing)?|releas(?:ed|ing)|transport(?:ed|ing)?|"
                     r"recycl(?:ed|ing)|plant(?:ed|ing)?|surplus|excess)\b", re.I)
STEELHEAD = re.compile(r"\bsteelhead\b", re.I)
STILL_WATER = ("lake", "pond", "reservoir")
COUNT = re.compile(r"(?:over|about|nearly|approximately|around)?\s*(\d[\d,]*)\s+"
                   r"(?:surplus\s+|adult\s+|hatchery\s+|winter\s+|summer\s+)*steelhead", re.I)
COUNT_IN = re.compile(r"(?:over|about|nearly|approximately|around)?\s*(\d[\d,]*)\s+in\s+", re.I)


def page_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "nav", "header", "footer"]):
        t.decompose()
    return re.sub(r"\s+", " ", soup.get_text(" ", strip=True))


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text) if s.strip()]


def name_patterns(waters: list[dict]) -> list[tuple[re.Pattern, str, str]]:
    """(pattern, water id, display name) for still waters only."""
    out = []
    for w in waters:
        if w.get("type") not in STILL_WATER:
            continue
        names = {w["name"], *w.get("odfw_names", [])}
        base = re.sub(r"\s*\([^)]*\)", "", w["name"]).strip()   # 'Lost Lake (Clatsop County)' -> 'Lost Lake'
        names.add(base)
        for nm in names:
            words = re.sub(r"[’']", "'", nm).split()
            if not words:
                continue
            pat = r"\b" + r"\s+".join(re.escape(x) for x in words) + r"\b"
            out.append((re.compile(pat, re.I), w["id"], base))
    return out


def find(text: str, pats) -> list[dict]:
    hits = []
    for s in sentences(text):
        if not (STEELHEAD.search(s) and RELEASE.search(s)):
            continue
        ids, shown = [], []
        for p, wid, base in pats:
            if p.search(s) and wid not in ids:
                ids.append(wid)
                if base not in shown:
                    shown.append(base)
        if not ids:
            continue
        m = COUNT.search(s) or COUNT_IN.search(s)
        hits.append({"waters": "; ".join(shown), "water_ids": "; ".join(ids),
                     "ambiguous": "yes" if len(ids) > len(shown) else "",
                     "count_mentioned": m.group(1).replace(",", "") if m else "",
                     "sentence": s[:600]})
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", default="./archive")
    ap.add_argument("--waters", default="./waters.json")
    ap.add_argument("--out", default="./archive/steelhead_lake_releases.csv")
    a = ap.parse_args()

    pats = name_patterns(json.loads(Path(a.waters).read_text())["waters"])
    found = {}
    pages = sorted(Path(a.archive, "raw").glob("*/*.html"))
    for page in pages:
        snap, zone = page.parent.name, page.stem
        try:
            hits = find(page_text(page.read_text(errors="replace")), pats)
        except Exception as e:
            print(f"::warning::Could not read {page}: {e}")
            continue
        for h in hits:
            key = (zone, h["sentence"])
            if key in found:
                found[key]["last_seen"] = max(found[key]["last_seen"], snap)
                found[key]["first_seen"] = min(found[key]["first_seen"], snap)
            else:
                found[key] = {"first_seen": snap, "last_seen": snap, "zone": zone, **h}

    rows = sorted(found.values(), key=lambda r: (r["first_seen"], r["zone"]))
    cols = ["first_seen", "last_seen", "zone", "waters", "water_ids", "ambiguous",
            "count_mentioned", "sentence"]
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(pages)} archived pages -> {len(rows)} steelhead-into-lake mentions -> {a.out}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:                 # never fail the workflow over this
        print(f"::warning::steelhead_watch.py failed: {e}")
        sys.exit(0)
