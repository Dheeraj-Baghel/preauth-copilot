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

See [docs/architecture.md](docs/architecture.md) for the diagram,
[docs/decisions.md](docs/decisions.md) for the trade-offs and
[docs/security.md](docs/security.md) for security and data handling.

## Repository layout

| Folder | Contents |
|---|---|
| `backend/` | FastAPI API, case pipeline and policy engine (Python, uv) |
| `frontend/` | Next.js web app for reviewers |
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
| `PATCH /fields/{id}` | Correct a read value; the checks run again | Medical officer, supervisor |

There is no reject action. A refusal is referred to the Claims Review Committee.

### Try reading and the four checks (synthetic data only)

Install Poppler (`pdftoppm`) and Tesseract on the worker host and set the Gemini key in the
ignored `.env` file. Seed the member records and confirmed policies, then start the worker
from the backend directory with reading switched on:

```sh
uv run python -m preauth_backend.cli seed --verify-policies
SYNTHETIC_VISION_ENABLED=true uv run --locked python -m preauth_backend.cli worker
```

Upload a **synthetic** case with `POST /cases`, and its discharge documents later with
`POST /cases/{id}/submissions`. For each submission the worker:

1. renders the pages, reads word positions with Tesseract and asks Gemini for the fields and
   bill rows;
2. keeps a value only where both readers agree on the same characters in the same place;
3. builds the claim facts, taking cover details from the insurer's member record;
4. runs the four checks in code and saves each check, each deduction (code, amount, bill
   lines, policy clause, where on the page), the lane and a draft reply.

`GET /cases/{id}` returns all of it. If a needed value could not be confirmed, no amount is
proposed: the case is red and lists what to confirm. A reviewer corrects a value with
`PATCH /fields/{id}`, which runs the checks again. Nothing is approved, refused or sent by
the software.

Hosted reading sends page images to Google, so it is off by default and is for synthetic
documents only. See [evals](evals/README.md) for how it is measured and what it gets wrong.

## See it in the browser

With the model's answers for ten synthetic cases cached locally, the whole flow runs without
using any quota. Three terminals:

```sh
# 1. API (from backend/)
uv run python -m preauth_backend.cli migrate
uv run python -m preauth_backend.cli seed --verify-policies
uv run python -m preauth_backend.cli load-samples PA-007 PA-001 PA-027 PA-020 PA-014
uv run uvicorn preauth_backend.main:app --port 8000

# 2. Worker (from backend/)
SYNTHETIC_VISION_ENABLED=true VISION_CACHE_DIR=var/vision_cache \
  uv run python -m preauth_backend.cli worker

# 3. Web app (from frontend/)
npm install && npm run dev          # http://localhost:3000
```

`load-samples` uploads each case as a hospital would, so the deadline clocks start then. The
cache in `backend/var/vision_cache` is filled by `evals/case_eval.py`; without it the worker
calls the hosted model. The screens are described in [frontend/README.md](frontend/README.md).

## Deployment

Live demo: https://preauth-copilot.vercel.app (backend: https://preauth-copilot-api.onrender.com).
The backend sleeps when idle; the first page after a quiet spell can take about a minute.

| Part | Where | Notes |
|---|---|---|
| Database and uploaded files | Supabase Postgres | Files are kept as rows, because the backend host has no lasting disk |
| API and worker | Render free web service (Docker) | `render.yaml`, `deploy/Dockerfile`, `deploy/start.sh`; includes Poppler and Tesseract |
| Web app | Vercel | Root directory `frontend`, with `BACKEND_URL` set to the backend's address |

Render builds the container from this repository using `render.yaml` and asks once for the
database address and the model key; it makes up the signing secret itself. On start the
container updates the database, adds the starting records and runs the worker beside the API.
The free service sleeps after 15 minutes without visitors and takes about a minute to wake.
Before deploying the credential-based demo, set the four demo passwords in Render's environment.
See [the demo account list](docs/security.md#sign-in). The server assigns the role and issues an
expiring token only after verifying the credentials. Hosted model pages are capped per day.

## Roadmap

- [x] Phase 0: repository, backend skeleton, CI
- [x] Phase 1: verified rules and synthetic data
- [x] Phase 2: database, API, job queue and worker
- [x] Phase 3: document-reading MVP and synthetic smoke test
- [x] Phase 4: the four checks, lane routing, draft reply, reviewer corrections
- [x] Phase 5: web app (inbox, case review, policies, dashboard)
- [x] Phase 6: token sign-in on the API, security headers, structured logs, model-call log, reading check in CI (web sign-in screen still to connect)
- [x] Phase 7: deployment
