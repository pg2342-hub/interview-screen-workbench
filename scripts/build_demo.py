"""Build the demo page: docs/index.html from scripts/page.html plus the screened data.

    python scripts/build_demo.py
"""

from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from make_specs import CASES  # noqa: E402

# Public volume figures (see README for sources).
MIN_APR = 350_000          # library minutes, AlleyWatch, 2026-04-21
MIN_DEC = 1_000_000        # "1M+ minutes of AI-moderated interviews", qualitate.io, checked 2026-12-17
DAYS = (dt.date(2026, 12, 17) - dt.date(2026, 4, 21)).days
AVG_MIN = 32.5             # midpoint of "most interviews take about 25 to 40 minutes"

# Real close dates on the public experts page (2026), and how many studies closed on each.
CLOSES = {dt.date(2026, 11, 15): "Nov 15 close (3 studies)", dt.date(2026, 11, 30): "Nov 30 close",
          dt.date(2026, 12, 1): "Dec 1 close (2 studies)"}
HOLIDAYS = {dt.date(2026, 11, 26), dt.date(2026, 11, 27)}


def business_days(start: dt.date, end: dt.date) -> list[dt.date]:
    d, out = start, []
    while d <= end:
        if d.weekday() < 5 and d not in HOLIDAYS:
            out.append(d)
        d += dt.timedelta(days=1)
    return out


def calendar() -> list[dict]:
    days = business_days(dt.date(2026, 11, 2), dt.date(2026, 12, 4))
    out = [{"date": d.isoformat(), "rush": False, "close": ""} for d in days]
    for close in CLOSES:
        before = [i for i, d in enumerate(days) if d <= close]
        for i in before[-3:]:
            out[i]["rush"] = True
    # Label the last business day before each close; Nov 30 and Dec 1 share one label.
    out[[i for i, d in enumerate(days) if d <= dt.date(2026, 11, 15)][-1]]["close"] = "Nov 15 close"
    out[[i for i, d in enumerate(days) if d <= dt.date(2026, 12, 1)][-1]]["close"] = "Nov 30 + Dec 1"
    return out


def main() -> None:
    ivs = json.loads((ROOT / "data/screened.json").read_text())
    pre = json.loads((ROOT / "data/precheck_results.json").read_text())
    weeks = DAYS / 7
    per_week = (MIN_DEC - MIN_APR) / weeks / AVG_MIN
    per_bday = per_week / 5
    perday_note = (f"Public figures: the interview library grew from 350,000 minutes (April 2026) to over 1 million (December 2026), "
                   f"at least {per_week:,.0f} interviews a week at {AVG_MIN} minutes each, or about {per_bday:,.0f} a business day "
                   f"on average and rising. The plan used 150.")
    cases = [{"pattern": "Quarterly results before release", "case": CASES["results"]},
             {"pattern": "A large order a public vendor hasn't announced", "case": CASES["orders"]},
             {"pattern": "An unreleased product and its code name", "case": CASES["product"]},
             {"pattern": "A pending acquisition and its timing", "case": CASES["deal"]},
             {"pattern": "A deal date in code words", "case": CASES["deal_coded"]},
             {"pattern": "Contract prices with a named supplier (screened as confidential)", "case": CASES["supplier"]}]
    # Open on a calibration interview where one problem has a flag and another has none.
    start = ivs[0]["id"]
    rows = pre["calibration"]["rows"]
    for iv in ivs:
        if iv["set"] != "calibration":
            continue
        r = [x for x in rows if x["interview"] == iv["id"] and x["category"] != "keep"]
        if any(x["flagged"] for x in r) and any(not x["flagged"] for x in r):
            start = iv["id"]
            break
    data = {"interviews": ivs, "prechecks": pre, "cases": cases, "start": start,
            "cap": {"perday_note": perday_note, "days": calendar(),
                    "closes": "Nov 15 for 3 studies, Nov 30, Dec 1 for 2 studies"}}
    L = pre["live"]
    avg_words = round(sum(i["words"] for i in ivs) / len(ivs), -2)
    page = (ROOT / "scripts/page.html").read_text()
    page = (page.replace("__DATA__", json.dumps(data, separators=(",", ":")).replace("</", "<\\/"))
                .replace("__LIVE_FLAGGED__", str(L["flagged"]))
                .replace("__LIVE_PROBLEMS__", str(L["problems"]))
                .replace("__AVG_WORDS__", f"{avg_words:,.0f}")
                .replace("__DESCRIPTION__",
                         f"A reviewer workbench for screening expert interviews for MNPI and PII. On 40 invented live interviews, "
                         f"pre-checks pointed to {L['flagged']} of {L['problems']} planted problems; the rest needed a person reading every line."))
    out = ROOT / "docs/index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page, encoding="utf-8")
    (ROOT / "docs/.nojekyll").write_text("")
    subprocess.run([sys.executable, str(ROOT / "scripts/demo_chrome.py"), str(out), "--repo", "interview-screen-workbench"], check=True)
    print(f"wrote {out} ({out.stat().st_size:,} bytes), start {start}, {per_bday:.0f} interviews a business day from public figures")


if __name__ == "__main__":
    main()
