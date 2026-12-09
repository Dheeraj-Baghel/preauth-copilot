# PreAuth Copilot fixture generator

Python 3.12, `uv` and Poppler (`pdftoppm` and `pdftotext`); Tesseract with `eng` is needed only for the optional OCR check. No service, token, model, Docker or backend packages. The generator rasterises one page at a time. From `datagen/`:

```sh
uv run --locked preauth-datagen
uv run --locked pytest -q
uv run --locked preauth-verify --ocr
```

The default seed is **20261209**. The first command renders the five wordings from the clause-linked source JSONs, derives synthetic tariff cards, and builds all 50 admissions and their degraded images into `data/generated/cases/`. It refreshes `data/scenarios.md`, all 50 compact `data/truth/*.json` files and the six bundles in `data/samples/`. It doesn't touch `data/handwritten/`. Fixed page metadata and per-case/page seeds control reproducibility. For byte-identical PDF/JPEG checks, use the same Python/uv lock, Poppler build and fonts: the six imitation handwritten notes use the installed macOS **Bradley Hand Bold** font, with a labelled `Times-Italic` fallback elsewhere. Different Poppler or font versions can change pixel output.

For a quick preview that leaves the committed fixtures alone, use `uv run --locked preauth-datagen --case PA-007 --case PA-020 --pdf-only`. Omit `--pdf-only` to include photo simulations. A different full-build `--seed` writes to `data/generated/seed-<seed>/`, not the default artifacts; it varies dates, names, rates of incidentals and capture defects without changing the scenario intents.

## Add a scenario

1. Give it a new `PA-NNN` key in [`scenarios.py`](src/preauth_datagen/scenarios.py), with the product, provider, clinical profile, modifications and **independent expected lane per stage**. Clinical profiles, the finite diagnosis/procedure compatibility map and tariffs' base amounts are in [`clinical.py`](src/preauth_datagen/clinical.py). Seed keys use the case ID, not matrix order.
2. Use a focused variation in [`fixtures.py`](src/preauth_datagen/fixtures.py) if new document facts are needed. To change a contract, edit the product's `.rules.json`; the policy PDF is generated from it. Keep clause numbers tied to the numbered section and make sure every affected fixture still tests what it claims to test. Do not pass scenario tags to the adjudicator.
3. Add hand-worked assertions for new money logic, run the full build and verify the resulting truth and a representative render. Extend the second-report/handwriting/heavy sets only when those changes are useful.

## Truth and reference API

- `documents` is keyed by path relative to the case directory. `page_count` and `fields.<key>.page` are 1-based; `value` is typed, `printed` is the display string (or cells of a lab row). `raster: true` marks the fields only on the fake ID image. The schedule is an **insurer reference**, not a hospital submission or mandatory document.
- `pre_auth_estimate.lines` and `bill.lines` are ordered accounting rows with stable `E…`/`L…` IDs, charge category, quantity, rate, amount and page citation. `room_sensitive` is an adjudication annotation, not a literal PDF field. Estimates are separate quotes, not final bills. Consolidated estimates use the admission posting date internally even though only the final bill prints a service-date column.
- `facts` holds derived/structured annotations used for the fixture oracle (e.g. documented pre-policy medication clues or clinical compatibility). `clock` holds receipt and expected deadlines in ISO 8601, with a query timestamp where applicable. `degradation.pages` maps each PDF page to the full-set JPEG; a published sample contains only two or three of those JPEGs. `truth.json` and `data/truth/PA-NNN.json` otherwise have the same bytes.
- `adjudication.PRE_AUTH` scores the quote; `adjudication.DISCHARGE` scores the final bill. The top-level `expected_lane` is the worse of the two. `pricing_status` distinguishes `PROVISIONAL` (priced, not authorised), `EXCLUDED` (zero on known terms), and `HELD` (untrusted or missing evidence, `payable_amount: null`). Money in exported JSON is a number of rupees; parse as Decimal or convert to paise, not binary-float arithmetic. Deductions have code, clause, calculation, total amount and allocation to cited bill/estimate rows.
- To call the oracle in Python, import `Claim`, `Cover`, `BillLine`, `item_index` and `adjudicate` from `preauth_datagen.adjudicate`, load the applicable policy JSON and call `adjudicate(policy, claim, item_index(items))`. Build `Claim` from interpreted facts, not raw OCR; `item_index` matches normalised entire item names or aliases. `verify.py` is an example of rebuilding inputs from the published truth schema.

## Deliberate fixture conventions

- The request form is inspired by IRDAI's [revised Part C specimen](https://policyholder.gov.in/documents/37343/365525/Modification+of+existing+format+for+%E2%80%9CRequest+for+Cashless+Hospitalization+f.pdf/4006c458-334a-b89b-b793-b822c93f4458), 27 May 2019. It is not the filing form or an insurer's actual paperwork.
- Stage completeness is independent. A missing pre-auth report can hold the quote even if all discharge documents later arrive. Identity conflicts with the insurer record remain unresolved unless corrected. A wrong proposal that is corrected on discharge is a stage-specific warning.
- Priced cases apply separately billed List I–IV removals (rider exceptions first), daily room/ICU caps, the room ratio on defined differential-billed charges only, the package correction, procedure sub-limit, co-pay and finally the available sum insured. Rates and bounds come from policy JSON and provider references. Use the actual ward room charge/eligible room charge; ICU is independent, and medication, diagnostics and devices are protected from the room ratio. Rounds half-up to paise. In a real cashless invoice, a bundled cost disallowed as a separate line is not necessarily owed by the member.
- The synthetic tariff is not a regulation: compare the gross in-scope heads with the agreed rate. Trigger review and clip the remaining in-scope base only when it exceeds the negotiated tolerance (15% in these contracts); no double counting or deduction for at/below. A partial or exhausted annual balance is RED because SI restrictions are not in the brief's amber list. An ICU accommodation cap is treated as a standard room deduction.
- Duplicate and diagnosis/procedure warnings do not remove money. A non-network provider may still have a provisional reimbursement basis, but cannot be green. A PED clue is not proof of fraud, before or after the moratorium; the post-moratorium case still routes to human review, with no deduction or contest on that ground. No real coverage extensions, enhancement ledgers, portability adjudication, claims settlement, CRC sign-off or real clinical assessment are implemented.
- Nothing here makes an insurer decision. See the source review in [`docs/rules.md`](../docs/rules.md).
