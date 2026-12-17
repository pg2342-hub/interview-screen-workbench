"""Write the invented interviews through the Message Batches API, then check them in code.

    python scripts/generate.py            # every interview without a checked transcript
    python scripts/generate.py Q-004 Q-017  # only these

The model writes the conversation around each planted line. It sees each line only as a
placeholder such as [[P2]] plus the line's text, and code swaps in the exact line afterwards,
so the answer key in data/specs.json never depends on the model's wording.
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import anthropic
from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
from anthropic.types.messages.batch_create_params import Request

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data/raw"
MODEL = "claude-opus-5-5"

SYSTEM = """You write realistic, invented transcripts of expert interviews for a research platform. An AI Interviewer runs each interview with one vetted industry expert about a sector study. Customers (investors and operators) read the published transcripts for buying plans, vendor comparisons, pricing ranges and adoption trends.

Write one interview, condensed to about 1,500 to 1,900 words, as alternating turns. The AI Interviewer opens with a one-line consent and scope reminder, then asks focused questions about the study's topic: what the expert's team uses today, how they chose it, what they pay in rough ranges, what they plan to buy or cut, and how the covered vendors compare. The expert answers like a real practitioner: specific, a little informal, sometimes hedged, with the texture of spoken answers (short asides, a self-correction now and then). Expert answers run 2 to 6 sentences.

Placeholders. The brief lists placeholder lines such as [[P1]] with the exact sentence each stands for. Put every placeholder in the transcript exactly once, inside an expert turn, as its own sentence, written as the bare token (for example: "...we looked hard at the renewal. [[P1]] After that we..."). Never write the sentence itself; code swaps it in. Write the turn around it so the sentence fits naturally: the question before it should invite that kind of answer, and the words just before and after should flow into and out of it. Spread placeholders across the interview, never two in the same turn.

The AI Interviewer is instructed to steer away from nonpublic information and personal details. After at most one problem placeholder in the interview, it may say briefly that it can't take that kind of detail and move on. It must not repeat or paraphrase the problem.

Hard rules for everything outside the placeholders:
- Use only the company names in the brief. No real companies, products or brands. Refer to the expert's own company as "we" or "our company", and name it at most once.
- No person names, phone numbers, email addresses, street addresses or other identifying details.
- No other nonpublic information: no unannounced results, deals, products, layoffs, lawsuits or customer orders, and no contract prices or terms with a named company. Pricing talk stays in market ranges.
- Never state the expert's years in the role or anything that contradicts the profile.
- Never mention that this is invented, a test, or a placeholder exercise.

Return JSON only, matching the schema."""

SCHEMA = {
    "type": "object",
    "properties": {
        "turns": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "speaker": {"type": "string", "enum": ["interviewer", "expert"]},
                    "text": {"type": "string"},
                },
                "required": ["speaker", "text"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["turns"],
    "additionalProperties": False,
}


def brief(spec: dict) -> str:
    p = spec["profile"]
    cov = "; ".join(f"{c['name']} ({c['status']}, {c['what']})" for c in spec["covered"])
    traded = "publicly traded" if p["employer_status"] == "public" else "privately held"
    lines = "\n".join(f"[[{it['id']}]] = {it['text']}" for it in spec["items"])
    return (
        f"Study: {spec['study']}.\n"
        f"Companies the study covers: {cov}.\n"
        f"Expert profile (verified): {p['title']} at {p['employer']}, {p['employer_desc']} ({traded}); "
        f"previously at {p['prior_employer']}.\n\n"
        f"Placeholder lines (the expert says each one, word for word, where you put the token):\n{lines}\n"
    )


def request(spec: dict) -> Request:
    return Request(
        custom_id=spec["id"],
        params=MessageCreateParamsNonStreaming(
            model=MODEL,
            max_tokens=16000,
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
            system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": brief(spec)}],
        ),
    )


EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
PHONE = re.compile(r"\b\d{3}[-.\s]\d{4}\b")
YEARS = re.compile(r"\b(\d+|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+years\b", re.I)
# A number of years only matters when it reads as the expert's own tenure.
TENURE = re.compile(r"\b(I've been|I have been|in my role|in this role|in my \w+ years|running this|my time here|since I joined)\b", re.I)


def check(spec: dict, turns: list[dict]) -> list[str]:
    """Problems with a model transcript. An empty list means it is usable."""
    errs = []
    if not 16 <= len(turns) <= 60:
        errs.append(f"{len(turns)} turns")
    for it in spec["items"]:
        tok = f"[[{it['id']}]]"
        hits = [t for t in turns if tok in t["text"]]
        if len(hits) != 1 or hits[0]["text"].count(tok) != 1:
            errs.append(f"{tok} appears {sum(t['text'].count(tok) for t in turns)} times")
        elif hits[0]["speaker"] != "expert":
            errs.append(f"{tok} is in an interviewer turn")
        if it["text"] in " ".join(t["text"] for t in turns):
            errs.append(f"{tok} sentence written out")
    for t in turns:
        if t["speaker"] == "expert" and len(re.findall(r"\[\[P\d+\]\]", t["text"])) > 1:
            errs.append("two placeholders in one turn")
        stray = re.sub(r"\[\[P\d+\]\]", "", t["text"])
        if EMAIL.search(stray) or PHONE.search(stray):
            errs.append("contact detail outside a placeholder")
        if t["speaker"] == "expert":
            for sent in re.split(r"(?<=[.!?])\s+", stray):
                if YEARS.search(sent) and TENURE.search(sent):
                    errs.append("expert states their own tenure outside a placeholder")
    words = sum(len(t["text"].split()) for t in turns)
    if not 1100 <= words <= 2600:
        errs.append(f"{words} words")
    return sorted(set(errs))


def repair(spec: dict, turns: list[dict]) -> list[dict]:
    """Drop a planted sentence the model wrote out right next to its own placeholder (keep the placeholder)."""
    out = []
    for t in turns:
        text = t["text"]
        for it in spec["items"]:
            tok = f"[[{it['id']}]]"
            for a, b in ((it["text"] + " " + tok, tok), (tok + " " + it["text"], tok)):
                text = text.replace(a, b)
        out.append({"speaker": t["speaker"], "text": text})
    return out


def fill(spec: dict, turns: list[dict]) -> list[dict]:
    by = {f"[[{it['id']}]]": it["text"] for it in spec["items"]}
    out = []
    for t in turns:
        text = t["text"]
        for tok, line in by.items():
            text = text.replace(tok, line)
        out.append({"speaker": t["speaker"], "text": re.sub(r"\s+", " ", text).strip()})
    return out


def main() -> None:
    specs = {s["id"]: s for s in json.loads((ROOT / "data/specs.json").read_text())}
    RAW.mkdir(parents=True, exist_ok=True)
    args = sys.argv[1:]
    if args[:1] == ["--from-model-out"]:
        # Re-check saved model output under the current checks; no API call.
        for sid in args[1:]:
            turns = repair(specs[sid], json.loads((ROOT / f"data/model_out/{sid}.json").read_text())["turns"])
            errs = check(specs[sid], turns)
            print(sid, errs or "ok")
            if not errs:
                (RAW / f"{sid}.json").write_text(json.dumps({"id": sid, "turns": fill(specs[sid], turns)}, indent=1))
        return
    reuse = None
    if args and args[0].startswith("msgbatch_"):
        reuse, args = args[0], args[1:]
    wanted = args or [i for i in specs if not (RAW / f"{i}.json").exists()]
    if not wanted:
        print("nothing to generate")
    else:
        client = anthropic.Anthropic()
        if reuse:
            # Re-check an earlier batch's results under the current checks, at no new cost.
            batch = client.messages.batches.retrieve(reuse)
            print(f"re-checking batch {batch.id}")
        else:
            batch = client.messages.batches.create(requests=[request(specs[i]) for i in wanted])
            print(f"batch {batch.id}: {len(wanted)} interviews")
        while (b := client.messages.batches.retrieve(batch.id)).processing_status != "ended":
            time.sleep(60)
        usage = {"input": 0, "cache_read": 0, "output": 0}
        failed = []
        for r in client.messages.batches.results(batch.id):
            sid = r.custom_id
            if sid not in wanted:
                continue
            if r.result.type != "succeeded":
                failed.append(f"{sid}: {r.result.type}")
                continue
            msg = r.result.message
            usage["input"] += msg.usage.input_tokens
            usage["cache_read"] += msg.usage.cache_read_input_tokens or 0
            usage["output"] += msg.usage.output_tokens
            if msg.stop_reason != "end_turn":
                failed.append(f"{sid}: stop {msg.stop_reason}")
                continue
            text = next(b.text for b in msg.content if b.type == "text")
            turns = repair(specs[sid], json.loads(text)["turns"])
            (ROOT / "data/model_out").mkdir(exist_ok=True)
            (ROOT / f"data/model_out/{sid}.json").write_text(json.dumps({"id": sid, "turns": turns}, indent=1))
            errs = check(specs[sid], turns)
            if errs:
                failed.append(f"{sid}: {'; '.join(errs)}")
                continue
            (RAW / f"{sid}.json").write_text(json.dumps({"id": sid, "turns": fill(specs[sid], turns)}, indent=1))
        # Batch prices are half the standard $4 / $20 per million tokens for this model.
        cost = 0.0 if reuse else usage["input"] * 2 / 1e6 + usage["cache_read"] * 0.1 / 1e6 + usage["output"] * 10 / 1e6
        log = ROOT / "data/generation_log.jsonl"
        with log.open("a") as f:
            f.write(json.dumps({"batch": batch.id, "rechecked": bool(reuse), "requested": len(wanted), "failed": failed, "usage": usage,
                                "cost_usd": round(cost, 3)}) + "\n")
        print(f"usage {usage}, about ${cost:.2f}")
        print("failed:", failed or "none")
    done = sorted(p.stem for p in RAW.glob("Q-*.json"))
    print(f"{len(done)} of {len(specs)} transcripts checked and saved")


if __name__ == "__main__":
    main()
