# Evaluation

Three layers, from exact to live.

## 1. The rules, exactly (offline, in CI)

`backend/tests/test_engine.py` replays all 50 synthetic cases at both stages (100 answer
keys) through the rule engine and requires identical eligibility, warnings, deductions,
amounts and lane. `backend/tests/test_checks.py` goes one step earlier: it loads each case
as if every page had been read correctly, in the printed wording, and requires the saved
lane, amount and deductions to equal the answer key. Both pass.

What this shows: the wiring from read values to rupees is right for these policies. What it
does not show: that the rules match a real insurer's contract. The engine is the same code
that produced the answer keys.

## 2. End to end with the hosted model (live, manual)

```sh
cd backend
SYNTHETIC_VISION_ENABLED=true uv run --locked python ../evals/case_eval.py PA-001 PA-007 --verbose
```

Uploads the clean PDFs of a case as a hospital would (pre-authorisation, then discharge),
reads them with Gemini and Tesseract, runs the checks and compares lane and amount with the
answer key. Model answers are cached under `backend/var/vision_cache`, so repeat runs cost no
quota. `--degraded` uses the photographed-looking pages instead.

### Recorded run, 9 December 2026 (`gemini-flash-lite-latest`, clean PDFs)

| Set | Stages | Same lane and amount as the answer key | Held for a person, no amount | Wrong amount or lane |
|---|---:|---:|---:|---:|
| Six sample cases, used while building the matcher | 12 | 10 | 2 | 0 |
| Four cases not looked at before the run (PA-012, 017, 030, 041) | 8 | 5 | 3 | 0 |

Every stage that produced an amount produced the answer key's amount to the paise, including
a case with eleven deductions (PA-007) and the deliberate totals mismatch (PA-027). The five
held stages were all the same kind of event: the two readers disagreed on one value, so the
rules did not run.

- The model read a surname with an extra letter (PA-001).
- OCR read the final `Q` of a policy number as `0` (PA-005, PA-030).
- One estimate row could not be matched to a printed line (PA-012).

In each, a reviewer confirming that one value would let the checks run.

Limits of this result: 20 stages of 10 cases, clean typed PDFs only, one run. The matcher's
OCR-confidence floor was chosen while looking at the first six cases. Degraded scans and the
handwriting-style notes have not been run through the full pipeline, and nothing here says
anything about real hospital documents. The hosted model was also unreliable on the day:
one model timed out for minutes and returned quota errors, which is why a fallback model
and a cache were added.

## 2b. The same pipeline in CI, without the model

```sh
cd backend
uv run --locked python ../evals/case_eval.py --offline --min-agree 8 PA-001 PA-005 PA-007 PA-014 PA-020 PA-027
```

`--offline` replays the model's saved answers for the six sample cases
(`evals/fixtures/model_answers`, named by uploaded file, page, prompt and model) and never
calls the network. Everything else is real: page rendering, Tesseract, matching, facts and
the checks. CI runs this on every push. It fails if any stage proposes an amount different
from the answer key or lands in an easier lane, or if fewer than 8 of the 12 stages match
(10 match on the development Mac; the floor leaves room for OCR differences between
machines). It guards the code around the model. It says nothing about how the model would
read a new document, and a changed prompt needs fresh saved answers.

## 3. Reading only (live, manual)

`reading_smoke.py` is the earlier three-page reading check from Phase 3.

All live runs send synthetic page images to Google. Do not use real patient data.
