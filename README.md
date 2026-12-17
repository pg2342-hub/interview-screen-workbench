# Interview Screen Workbench

A working reviewer workbench for screening expert interviews for MNPI and PII before publication, with planted-item calibration and a review-capacity model.

Demo page: https://pranavgudise.dev/interview-screen-workbench/

Before an expert interview is published, someone has to check it for material nonpublic information (MNPI), personal information (PII), confidential contract terms, conflicts and claims that contradict the expert's verified profile. This repo is a working version of that screen:

- **Four pre-checks** run on every sentence the expert says: PII patterns, MNPI phrases, an employer check and a profile check. A flag points a reviewer to a sentence. It never decides anything.
- **A workbench** where a reviewer reads the interview, marks sentences (keep, redact, hold as MNPI, second review, profile note) and decides the interview: publish, publish with redactions, or hold.
- **Calibration** on 20 interviews with a known answer. A reviewer passes by catching every MNPI and PII item with at most one wrong hold.
- **A live queue** of 40 interviews, 4 of them planted test interviews with a test ID that can never be published, and a weekly readout: escapes, planted items caught, redactions an audit would reverse, holds.
- **A capacity model** that turns interview volume, interview length and reading speed into the reviewer hours a day needs, with the real study close dates from November 2026.

## Results

On the 40 live interviews, which the pre-checks were never tuned on:

| Planted problem | Flagged by a pre-check |
|---|---|
| MNPI said outright ("between us", "hasn't been announced") | 12 of 12 |
| MNPI said in plain or coded words (a booked "flight" before a deal) | 1 of 14 |
| PII | 9 of 16 |
| Confidential contract terms | 0 of 14 |
| Conflicts | 3 of 3 |
| Profile mismatches | 2 of 2 |
| **All** | **27 of 61** |

2 of the 29 flagged sentences had nothing wrong with them. A reviewer who acted only on the flags would have published 18 planted problems across the 40 interviews, which is why every sentence still gets read.

Capacity: at a 32-minute interview, about 140 spoken words a minute and a careful read at 200 words a minute, one review takes about 25 minutes, not the 10 the original plan assumed. At 150 interviews a business day that is about 64 reviewer hours a day, against the plan's 25.

## How the data was made

- `scripts/make_specs.py` writes `data/specs.json`: 60 interviews across the six sector studies on Qualitate's public experts page, each with an invented expert profile and the exact problem sentences planted in it. This file is the answer key.
- `scripts/generate.py` asks Claude (Opus 5.5, Message Batches API) to write each interview around placeholder tokens; code swaps the exact sentences in, so the answer key never depends on the model's wording. Code then checks every transcript (each placeholder exactly once, in an expert turn, no stray contact details or tenure claims). Total cost: $2.67 (`data/generation_log.jsonl`).
- `scripts/screen_all.py` runs the pre-checks and lines them up with the answer key.
- `scripts/build_demo.py` builds `docs/index.html`.

The MNPI sentences are invented but follow patterns from public SEC complaints: SEC v. Longoria et al. (2011), an expert network insider trading case, and an SEC complaint filed in 2026 (D. Mass. No. 1:26-cv-12068) in which tippers used "flights" as code for deal dates. Every company and person in the interviews is invented.

Volume figures: "1M+ minutes of AI-moderated interviews" and "thousands of interviews each month" (qualitate.io, checked 2026-12-17); a 350,000-minute library in April 2026 (AlleyWatch, 2026-04-21); "most interviews take about 25 to 40 minutes" (qualitate.io/experts).

## Run it yourself

```
python3 scripts/make_specs.py
python3 scripts/screen_all.py
python3 -m unittest
python3 scripts/build_demo.py
```

Regenerating transcripts needs `pip install anthropic` and an `ANTHROPIC_API_KEY`; the `Generate transcripts` workflow does it in GitHub Actions.

## Limits

- Transcripts are condensed to about 1,650 words; real interviews run 25 to 40 minutes.
- The pre-checks are simple patterns tuned on the 20 calibration interviews. A real deployment would tune on a sample of real published interviews and measure on a fresh one.
- What counts as MNPI is a legal judgment; compliance owns the decision guide.
- The capacity model uses public figures and stated assumptions, not real reviewer times.
