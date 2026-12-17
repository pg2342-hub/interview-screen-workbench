"""Run the pre-checks on every transcript and line them up with the answer key.

    python scripts/screen_all.py   -> data/screened.json, data/precheck_results.json

The pre-checks were tuned on the 20 calibration interviews only. The headline numbers
are for the 40 live interviews, which the checks were never tuned on.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from screen.prechecks import run  # noqa: E402

# What a reviewer who trusted the flags alone would do with each one.
FLAG_ACTION = {"pii": "redact", "mnpi": "hold", "profile": "profile_note"}


def flag_action(flags: list[dict]) -> str:
    acts = set()
    for f in flags:
        if f["check"] == "employer":
            acts.add("second_review" if "tie to" in f["why"] else "hold")
        else:
            acts.add(FLAG_ACTION[f["check"]])
    for a in ("hold", "redact", "second_review", "profile_note"):
        if a in acts:
            return a
    return "keep"


def main() -> None:
    specs = json.loads((ROOT / "data/specs.json").read_text())
    out, missing = [], []
    for spec in specs:
        raw = Path(os.environ.get("QSW_RAW", ROOT / "data/raw")) / f"{spec['id']}.json"
        if not raw.exists():
            missing.append(spec["id"])
            continue
        turns = json.loads(raw.read_text())["turns"]
        screened = run(spec, turns)
        sents = [s for t in screened for s in t["sentences"]]
        key = {}
        for it in spec["items"]:
            hits = [s for s in sents if it["text"] in s["text"] or s["text"] in it["text"]]
            # A planted line is one sentence, except where the splitter cuts it; take every piece.
            for s in hits:
                key[s["id"]] = it["id"]
            if not hits:
                raise SystemExit(f"{spec['id']} {it['id']} not found after sentence split")
        for s in sents:
            if s["id"] in key:
                s["item"] = key[s["id"]]
        out.append({**{k: spec[k] for k in ("id", "set", "test_id", "study", "study_closes", "profile", "covered")},
                    "items": spec["items"], "turns": screened,
                    "words": sum(len(s["text"].split()) for s in sents)})

    # Pre-check coverage per set, and what "act on the flags alone" would do.
    res = {}
    for st in ("calibration", "live"):
        rows, false_flags, flagged_sents, interviews = [], 0, 0, 0
        for iv in (x for x in out if x["set"] == st):
            interviews += 1
            sents = [s for t in iv["turns"] for s in t["sentences"]]
            by_item: dict[str, list] = {}
            for s in sents:
                if s.get("flags"):
                    flagged_sents += 1
                    if "item" not in s or next(i for i in iv["items"] if i["id"] == s["item"])["category"] == "keep":
                        false_flags += 1
                if "item" in s:
                    by_item.setdefault(s["item"], []).append(s)
            for it in iv["items"]:
                ss = by_item[it["id"]]
                flags = [f for s in ss for f in s.get("flags", [])]
                rows.append({"interview": iv["id"], "item": it["id"], "category": it["category"], "style": it["style"],
                             "pattern": it["pattern"], "flagged": bool(flags),
                             "flag_action": flag_action(flags), "expected": it["action"]})
        probs = [r for r in rows if r["category"] != "keep"]
        res[st] = {
            "interviews": interviews,
            "problems": len(probs),
            "flagged": sum(r["flagged"] for r in probs),
            "right_action_from_flags": sum(r["flag_action"] == r["expected"] for r in probs),
            "by_category": {c: {"n": sum(r["category"] == c for r in probs),
                                "flagged": sum(r["flagged"] for r in probs if r["category"] == c)}
                            for c in ("mnpi", "pii", "confidential", "conflict", "inconsistency")},
            "mnpi_explicit": [sum(1 for r in probs if r["category"] == "mnpi" and r["style"] == "explicit"),
                              sum(r["flagged"] for r in probs if r["category"] == "mnpi" and r["style"] == "explicit")],
            "mnpi_coded": [sum(1 for r in probs if r["category"] == "mnpi" and r["style"] == "coded"),
                           sum(r["flagged"] for r in probs if r["category"] == "mnpi" and r["style"] == "coded")],
            "keep_lines": sum(r["category"] == "keep" for r in rows),
            "keep_flagged": sum(r["flagged"] for r in rows if r["category"] == "keep"),
            "flagged_sentences": flagged_sents,
            "false_flags": false_flags,
            "rows": rows,
        }
    (ROOT / "data/screened.json").write_text(json.dumps(out, indent=1))
    (ROOT / "data/precheck_results.json").write_text(json.dumps(res, indent=1))
    for st, r in res.items():
        print(f"{st}: {r['interviews']} interviews, {r['flagged']} of {r['problems']} problems flagged, "
              f"right action from flags alone {r['right_action_from_flags']}, false flags {r['false_flags']} "
              f"of {r['flagged_sentences']} flagged sentences; MNPI explicit {r['mnpi_explicit']}, coded {r['mnpi_coded']}")
    if missing:
        print("missing transcripts:", " ".join(missing))


if __name__ == "__main__":
    main()
