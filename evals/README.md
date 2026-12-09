# Document-reading evaluation

The live smoke test uploads three **bundled synthetic** documents through the API and runs the real worker in a temporary SQLite database: a clean pre-auth form (PA-001), a discharge bill with a deliberately wrong total (PA-027), and a degraded handwriting-style note (PA-005). It compares selected grounded fields and exact bill rows with the committed answer keys. It reports counts, timings and review flags, not the key or document contents.

Run from the backend directory shown below. Install Poppler and Tesseract on the **worker host** (Homebrew or the Linux package manager). Add the key to your ignored project environment file, not to GitHub or terminal history. This sends synthetic page images to Google; do not submit real patient data.

```sh
cd /Users/dheeraj/Documents/Designer/first/preauth-copilot/backend
SYNTHETIC_VISION_ENABLED=true GEMINI_MODEL=gemini-3.1-flash-lite uv run --locked python ../evals/reading_smoke.py
```

This is a three-page diagnostic, not an accuracy estimate across the 50-case dataset or evidence of handwriting accuracy on real records. The note uses a script-style font. A service error means extraction was not evaluated on that page. The offline backend tests use mocked vision responses and do not require a key or call Google.

## Recorded smoke run (9 December 2026)

| Fixture | Result | Local end-to-end time |
| --- | --- | ---: |
| PA-001, clean pre-auth | 3/3 selected identity fields matched the answer key and had independent OCR evidence. The estimate matched its extracted rows. | 17.07 s |
| PA-027, clean discharge bill | 15/15 rows matched by description, quantity, rate, and amount. The stated ₹63,170.00 did not match the ₹60,700.00 line sum, as intended. | 8.17 s |
| PA-005, degraded handwriting-style note | Seven candidates required manual review; none was automatically corroborated. | 2.30 s |

The worker checks at most 10 pages per submission in this demo and reports omitted pages. It preserves the source page orientation; deskew and perspective correction have not been implemented. A reconciliation match is an arithmetic check, not proof that the bill is complete or payable.
