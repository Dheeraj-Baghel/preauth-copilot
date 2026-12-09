# Small, synthetic sample bundles

- `PA-001` — clean green cashless request and discharge.
- `PA-007` — room excess and proportionate adjustment with other standard deductions.
- `PA-020` — undeclared-PED clue, for review only.
- `PA-027` — stated final total deliberately differs from the bill lines.
- `PA-014` — illness inside the initial waiting period.
- `PA-005` — handwriting-style admission note (Bradley Hand Bold, not genuine handwriting).

Each sample contains all of its available PDFs, two or three resized JPEG pages and the same `truth.json` that is used in the full set. Some JPEG paths in the truth manifest thus exist only in `data/generated/`. The insurer-side `member_schedule.pdf` is reference evidence, not part of the hospital's submitted checklist. No real patient or organisation records are used. See [`datagen/README.md`](../../datagen/README.md) to regenerate.
