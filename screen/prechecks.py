"""The four automatic pre-checks from the plan. They run when an interview closes.

A flag points a reviewer to a sentence. It never approves or rejects an interview.
The checks read only the transcript, the expert's verified profile and the study's company list.
They never read the answer key.
"""

from __future__ import annotations

import re

# 1. PII patterns ------------------------------------------------------------
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?:\(\d{3}\)\s?|\b\d{3}[-.\s])?\b\d{3}[-.\s]\d{4}\b")
# A short list of common US first names; a capitalised word after one reads as a person's name.
FIRST_NAMES = set("""
aaron adam alan alex alice amy ana andrea andrew angela ann anna anthony ashley barbara ben beth betty bill bob brad
brandon brian bruce carl carlos carol catherine chad charles chris christine cindy claire craig dan dana daniel david
deborah dennis diane donald donna doug dylan ed edward elena elizabeth emily emma eric erin frank gary george grace greg
hannah harold heather helen henry ian jack jacob james jamie jan jane janet jason jeff jennifer jeremy jessica jim joan
joe john jon jonathan jordan jose joseph josh joshua joyce juan judy julia julian julie justin karen kate katherine
kathy keith kelly ken kevin kim kyle larry laura lauren linda lisa luis maria marie mark martha mary matt matthew megan
melissa michael michelle mike nancy nathan neil nicole nick omar owen pam pat patricia patrick paul peter priya rachel
ralph randy raymond rebecca renata richard rick rob robert roger ron ronald rose russell ruth ryan sam samantha sandra
sara sarah scott sean sharon stephanie stephen steve steven susan tara teresa theo thomas tim timothy tina todd tom
tony tyler victor vincent walter wayne william
""".split())
NAME = re.compile(r"\b([A-Z][a-z]+)\s+([A-Z][a-z]+(?:-[A-Z][a-z]+)?)\b")

# 2. MNPI phrases: wording that often comes just before nonpublic news ---------
MNPI_PHRASES = [
    "between us", "between you and me", "off the record", "don't quote me", "not public", "isn't public",
    "hasn't been announced", "haven't announced", "not announced", "hasn't said anything publicly", "not out yet",
    "until the earnings call", "before earnings", "ahead of earnings", "the board votes", "board vote", "in talks",
    "buying us", "being acquired", "acquiring us", "done deal", "code name", "codename", "reduction in force",
    "layoffs", "confidential", "under nda", "not supposed to", "nobody knows yet",
]
FIN_WORDS = re.compile(r"\b(revenue|margin|quarter|guidance|orders?|bookings|backlog|earnings|forecast)\b", re.I)
AFFIL = re.compile(r"\b(advise|advisor|adviser|advisory|board|consult(?:ing|ant)?)\b", re.I)

# 4. Profile check -------------------------------------------------------------
WORDNUM = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                      "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
YEARS = re.compile(r"\b(\d+|" + "|".join(WORDNUM) + r")\s+years?\b", re.I)
TENURE_CUES = re.compile(r"\b(here|in this role|running|in my role|at this company|this function)\b", re.I)

SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'])")


def sentences(text: str) -> list[str]:
    return [s for s in SENT.split(text) if s.strip()]


def check_sentence(s: str, profile: dict, companies: list[str], public_people: set[str]) -> list[dict]:
    flags = []
    low = s.lower()
    # 1. PII patterns
    if EMAIL.search(s):
        flags.append({"check": "pii", "why": "email address"})
    if PHONE.search(s):
        flags.append({"check": "pii", "why": "phone number"})
    for first, last in NAME.findall(s):
        full = f"{first} {last}"
        if first.lower() in FIRST_NAMES and full not in public_people and not any(full in c for c in companies):
            flags.append({"check": "pii", "why": f"a person's name that is not a public executive ({full})"})
    # 2. MNPI phrases
    hit = [p for p in MNPI_PHRASES if p in low]
    if hit:
        flags.append({"check": "mnpi", "why": "wording that often comes before nonpublic news: " + ", ".join(f'"{h}"' for h in hit)})
    # 3. Employer check: the expert's own company and its numbers, or a tie to a covered company
    own = profile["employer"].lower() in low or re.search(r"\b(we|our|us)\b", low)
    if own and FIN_WORDS.search(s) and re.search(r"\d", s):
        flags.append({"check": "employer", "why": "numbers about the expert's own company"})
    for c in companies:
        if c.lower() in low and AFFIL.search(s):
            flags.append({"check": "employer", "why": f"a possible tie to {c}, a company the study covers"})
    # 4. Profile check
    if TENURE_CUES.search(s):
        for m in YEARS.finditer(s):
            v = m.group(1).lower()
            n = int(v) if v.isdigit() else WORDNUM[v]
            if abs(n - profile["years"]) > 1:
                flags.append({"check": "profile", "why": f"says {n} years; verified profile shows {profile['years']}"})
    return flags


def run(spec: dict, turns: list[dict]) -> list[dict]:
    """Split expert turns into sentences and attach flags. Interviewer turns are shown but not checked."""
    companies = [c["name"] for c in spec["covered"]] + [spec["profile"]["employer"], spec["profile"]["prior_employer"]]
    public_people = set(spec["public_execs"].values())
    out = []
    for ti, t in enumerate(turns):
        sents = []
        for si, s in enumerate(sentences(t["text"])):
            row = {"id": f"t{ti}s{si}", "text": s}
            if t["speaker"] == "expert":
                f = check_sentence(s, spec["profile"], companies, public_people)
                if f:
                    row["flags"] = f
            sents.append(row)
        out.append({"speaker": t["speaker"], "sentences": sents})
    return out
