# PreAuth Copilot

An assistant for the people at a health insurer or TPA who approve hospital cashless requests.
It reads the hospital's documents, checks them against the policy, works out the payable amount
and recommends a decision. A human makes every final call.

> **Status:** in development. All data in this repository is synthetic; there is no real
> patient, hospital or insurer data.

## The problem

When an insured patient is admitted, the hospital asks the insurer to approve the cost before
treating them cashless. A medical officer reads a bundle of scanned forms, doctor's notes and
bills, checks a long policy document, and replies. IRDAI's 2024 Master Circular on health
insurance asks insurers to decide a cashless request within one hour, and the final
authorisation at discharge within three hours. Reading everything by hand makes that hard to
meet, and mistakes cost money in both directions.

More in [docs/problem.md](docs/problem.md).

## What it does

1. **Reads** the uploaded documents (typed, scanned or photographed) and extracts the facts.
   Every value is linked to the place on the page it came from.
2. **Runs four checks**: documents complete, patient eligible under the policy, clinical and
   fraud warnings, and the rupee deductions.
3. **Routes** the case to a green, amber or red lane and drafts the reply to the hospital.
4. **Hands over to a human**, who sees the evidence for every number and approves, edits or
   asks the hospital for more.

Three rules shape the design: the AI reads, plain code does the maths, and a person decides.

## Architecture

See [docs/architecture.md](docs/architecture.md) for the diagram and
[docs/decisions.md](docs/decisions.md) for the trade-offs.

## Repository layout

| Folder | Contents |
|---|---|
| `backend/` | FastAPI API, case pipeline and policy engine (Python, uv) |
| `frontend/` | Next.js web app for reviewers (Phase 5) |
| `datagen/` | Generator for the synthetic policies and hospital cases |
| `data/` | Reference data and a small committed sample of generated cases |
| `evals/` | Accuracy tests against known correct answers |
| `docs/` | Problem, architecture, scope, decisions, verified rules |

## Run the backend locally

```bash
cd backend
uv sync
uv run python -m preauth_backend.cli migrate                  # create the tables (SQLite file)
uv run python -m preauth_backend.cli seed --verify-policies   # dev users + the five sample policies
uv run uvicorn preauth_backend.main:app --reload              # API at http://127.0.0.1:8000/docs
uv run python -m preauth_backend.cli worker                   # in a second terminal
uv run pytest
```

Copy `.env.example` to `.env` first if you need to change a setting. Locally, requests are
made as a seeded user named in the `X-Dev-User` header (`officer@example.test`,
`supervisor@example.test`, `admin@example.test`, `desk@example.test`). This development
sign-in is refused outside local and test environments.

Upload a sample case:

```bash
curl -X POST http://127.0.0.1:8000/cases -H 'X-Dev-User: desk@example.test' \
  -F stage=PRE_AUTH -F policy_id=FIC-CORE \
  -F files=@../data/samples/PA-007/pre_auth/cashless_request.pdf \
  -F files=@../data/samples/PA-007/pre_auth/admission_note.pdf
```

### API

| Method and path | What it does | Who |
|---|---|---|
| `POST /cases` | Open a case with its first submission; the deadline clock starts | Hospital desk, staff |
| `POST /cases/{id}/submissions` | Add a later submission, such as the discharge request | Hospital desk, staff |
| `POST /submissions/{id}/documents` | Add documents, such as the reply to a query | Hospital desk, staff |
| `GET /submissions` | Work list, most urgent deadline first, with filters | Staff |
| `GET /cases/{id}` | Everything about a case | Staff |
| `GET /documents/{id}/file` | The stored file | Staff |
| `POST /submissions/{id}/decision` | Approve an amount, query the hospital, or refer | Medical officer, supervisor |
| `GET /cases/{id}/audit` | Who did what, in order | Staff |
| `GET /policies`, `GET /policies/{id}` | Policy products and their structured rules | Staff |
| `POST /policies/{id}/verify` | Confirm the rules match the wording | Supervisor, admin |

There is no reject action. A refusal is referred to the Claims Review Committee.

### Try document reading (synthetic data only)

Install Poppler (`pdftoppm`) and Tesseract on the worker host. Set the Gemini key in the
ignored project environment file. Start the worker from the backend directory with:

```sh
SYNTHETIC_VISION_ENABLED=true GEMINI_MODEL=gemini-3.1-flash-lite uv run --locked python -m preauth_backend.cli worker
```

Upload a **new synthetic** case using the API above. The worker renders pages with Poppler,
gets independent word boxes from Tesseract, and asks Gemini for candidate fields and rows.
The case detail endpoint returns review flags, page numbers, pixel-space evidence boxes and
bill reconciliation. `AUTO` means the proposed text matched independent OCR, not that the
claim was approved. An unavailable model or unmatched text is a manual-review outcome.
Production authentication and handling of real patient data are out of scope for this demo.

See [the reading evaluation](evals/README.md) for a reproducible three-document smoke test.
It does not change the regular database or require a cloud deployment.

## Roadmap

- [x] Phase 0: repository, backend skeleton, CI
- [x] Phase 1: verified rules and synthetic data
- [x] Phase 2: database, API, job queue and worker
- [x] Phase 3: document-reading MVP and synthetic smoke test
- [ ] Phase 4: the four checks and lane routing
- [ ] Phase 5: web app
- [ ] Phase 6: security, monitoring, accuracy tests in CI
- [ ] Phase 7: deployment
