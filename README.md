<div align="center">

# 🏥 PreAuth Copilot

**An AI-assisted desk for health-insurance cashless approvals.**<br>
The AI reads, code does the maths, a person decides.

[Architecture](#-architecture) • [Features](#-key-features) • [Tech Stack](#-tech-stack) • [Getting Started](#-getting-started) • [Project Structure](#-project-structure) • [How It Works](#-how-it-works) • [Database](#-database) • [Deployment](#-deployment)

**Live demo:** https://preauth-copilot.vercel.app

</div>

> **Status:** in development. All data in this repository is synthetic. There is no real
> patient, hospital or insurer data.

## 🎯 The Problem

When an insured patient is admitted, the hospital asks the insurer to approve the cost before
treating them cashless. A medical officer reads a bundle of scanned forms, doctor's notes and
bills, checks a long policy document, and replies.

IRDAI's 2024 Master Circular on health insurance asks insurers to:

- decide a **cashless request within 1 hour**
- give the **final authorisation at discharge within 3 hours**

Reading everything by hand makes that hard to meet, and mistakes cost money in both directions.

PreAuth Copilot reads the documents, links every value to the place on the page it came from,
runs the policy checks in plain code, and shows the case to a person with the evidence for
every number. More in [docs/problem.md](docs/problem.md).

## ✨ Key Features

| Feature | What it does |
|---|---|
| 📄 **Two-reader extraction** | Gemini proposes each value. Tesseract OCR must find the same characters in the same place before it is trusted. |
| 🔍 **Evidence on the page** | Every value and bill line is linked to its page and position, and drawn as a box on the document. |
| 🧮 **Rules in plain code** | Eligibility, warnings and deductions are ordinary Python. The model does no arithmetic. |
| 🚦 **Green, amber, red lanes** | Each case is sorted by how much attention it needs, with the reasons and a draft reply. |
| ⏱️ **Deadline clocks** | 1 hour for pre-authorisation, 3 hours for discharge. The inbox shows the most urgent first. |
| 🧑‍⚕️ **A person decides** | Approve, query or refer. There is no reject button. |
| ✏️ **Corrections re-run the checks** | Fix a value that was read wrongly and the checks run again. |
| 📜 **Confirmed policy rules** | Each policy is turned into structured rules once, then confirmed by a supervisor. |
| 🧾 **Audit trail** | Every upload, check, correction and decision is recorded in order. |

## 🧱 Architecture

### System overview

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 340}}}%%
flowchart TB
    desk(["Hospital desk"])
    officer(["Medical officer / Supervisor"])
    web["Web app · Next.js on Vercel<br/>Upload, Inbox, Case review,<br/>Policies, Dashboard"]

    subgraph BACKEND["Backend container · Docker on Render"]
        direction TB
        api["API · FastAPI<br/>sign-in, roles, upload checks"]
        jobs[("Jobs table")]
        worker["Worker<br/>reads documents,<br/>runs the four checks"]
        api -->|queues a job| jobs
        jobs -->|next job| worker
    end

    db[("Database<br/>Supabase Postgres")]
    gemini["Gemini API<br/>reads pages only"]

    desk -->|uploads documents| web
    officer <-->|reviews and decides| web
    web -->|HTTPS, signed token| api
    api <-->|cases, results| db
    worker <-->|files, results| db
    worker <-.->|page images,<br/>synthetic only| gemini
```

### Three rules that shape the design

1. **The AI reads.** Gemini proposes values, and a separate OCR pass must confirm them on the page.
2. **Code does the maths.** The rule engine is plain Python working in whole paise. The same code produced the answer keys it is tested against.
3. **A person decides.** The software never approves, refuses or sends anything on its own.

### Code layers

| Layer | Where | What it does |
|---|---|---|
| **Screens** | `frontend/app` | Inbox, upload, case review, policies, dashboard |
| **API** | `backend/.../api`, `auth.py`, `uploads.py` | Routes, sign-in and roles, file checks |
| **Pipeline** | `worker.py`, `pipeline.py`, `reading.py`, `extraction.py`, `facts.py`, `checks.py` | Reads documents, builds facts, runs and saves the checks |
| **Rules** | `engine.py` | Eligibility, warnings, deductions and lane. No database, no model |
| **Data** | `models.py`, `db.py`, `storage.py`, `reference.py` | Tables, file storage, policy and tariff reference data |

More detail: [docs/architecture.md](docs/architecture.md), the trade-offs in
[docs/decisions.md](docs/decisions.md), and security in [docs/security.md](docs/security.md).

## 🧰 Tech Stack

| Part | Technology | Used for |
|---|---|---|
| **Web app** | Next.js 16, React 19, TypeScript | Reviewer and hospital-desk screens |
| **Styling** | Tailwind CSS 4, Motion, three.js | Layout, dark mode, homepage animation |
| **API** | FastAPI, Pydantic | REST API and validation |
| **Worker** | Python 3.12 | Reads documents and runs checks in the background |
| **Database** | SQLAlchemy 2, Alembic | SQLite locally, Postgres when deployed |
| **OCR** | Tesseract, Poppler | Page images and word positions, on CPU |
| **Language model** | Gemini | Proposes values and bill rows. Reading only |
| **Sign-in** | PyJWT | Signed, expiring tokens. Roles come from the users table |
| **Tooling** | uv, Ruff, pytest, ESLint | Install, lint and tests |
| **CI** | GitHub Actions | Tests on SQLite and Postgres, migration check |
| **Hosting** | Vercel, Render, Supabase | Web app, backend, database |

## 🚀 Getting Started

### Prerequisites

- Python 3.12+ and [uv](https://docs.astral.sh/uv/)
- Node.js 20+
- Poppler (`pdftoppm`) and Tesseract, only needed for document reading
- A Gemini API key, only for reading **synthetic** documents with the hosted model

### Run the backend

```bash
cd backend
uv sync
uv run python -m preauth_backend.cli migrate                  # create the tables (SQLite file)
uv run python -m preauth_backend.cli seed --verify-policies   # dev users + five sample policies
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

### See it in the browser

With the model's answers for ten synthetic cases cached locally, the whole flow runs without
using any model quota. Use three terminals:

```bash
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
cache in `backend/var/vision_cache` is filled by `evals/case_eval.py`. Without it the worker
calls the hosted model. The screens are described in [frontend/README.md](frontend/README.md).

### Main settings

| Variable | Default | What it does |
|---|---|---|
| `DATABASE_URL` | SQLite file | Postgres address when deployed |
| `STORAGE_BACKEND` | `local` | Keep files in a folder, or in the database |
| `AUTH_MODE` | `dev` | Header sign-in locally, `token` when deployed |
| `SYNTHETIC_VISION_ENABLED` | `false` | Send page images to Gemini. Synthetic documents only |
| `GEMINI_API_KEY` | empty | Needed for document reading |
| `MAX_MODEL_PAGES_PER_DAY` | `0` | Daily cap on pages sent to the model. 0 means no cap |

The full list is in [.env.example](.env.example).

## 📁 Project Structure

```text
preauth-copilot/
├── backend/                        API, worker and rule engine (Python, uv)
│   ├── alembic/versions/           Database migrations
│   ├── src/preauth_backend/
│   │   ├── main.py                 FastAPI app entry point
│   │   ├── config.py               Settings from environment variables
│   │   ├── api/
│   │   │   ├── cases.py            Cases, submissions, documents, decisions
│   │   │   ├── policies.py         Policy products and their rules
│   │   │   ├── system.py           Sign-in, page images, dashboard numbers
│   │   │   └── deps.py             Shared request dependencies
│   │   ├── auth.py                 Sign-in and role checks
│   │   ├── uploads.py              File type and size checks
│   │   ├── cases.py                Receive submissions, record decisions
│   │   ├── jobs.py                 Job queue kept in the database
│   │   ├── worker.py               Background worker loop
│   │   ├── pipeline.py             What the worker does for each job
│   │   ├── reading.py              Page render, OCR, Gemini, evidence matching
│   │   ├── extraction.py           Read a submission and save what was found
│   │   ├── facts.py                Confirmed values become facts for the rules
│   │   ├── checks.py               Run the four checks, save lane and draft reply
│   │   ├── engine.py               Rule engine: eligibility, warnings, deductions
│   │   ├── document_stages.py      Which documents belong to which stage
│   │   ├── models.py               Database tables
│   │   ├── schemas.py              API request and response shapes
│   │   ├── storage.py              Files on disk or in the database
│   │   ├── reference.py            Loads data/reference
│   │   ├── audit.py                Audit trail
│   │   ├── observability.py        Logs, request ids, error tracking
│   │   ├── seed.py                 Dev users and sample policies
│   │   └── cli.py                  migrate, seed, worker, load-samples
│   └── tests/                      API, checks, engine, decisions, jobs, security
│
├── frontend/                       Next.js web app
│   ├── app/
│   │   ├── page.tsx                Homepage
│   │   ├── login/                  Sign-in
│   │   ├── inbox/                  Open requests, most urgent first
│   │   ├── upload/                 New request (hospital desk)
│   │   ├── cases/[id]/             Case screen, progress, decision panel
│   │   ├── policies/               Policy terms with clause numbers
│   │   └── dashboard/              Counts and timings
│   ├── components/                 Shell, page viewer, upload checklist
│   └── lib/                        API client, hooks, formatting
│
├── datagen/                        Generator for synthetic policies and cases
├── data/
│   ├── reference/                  Policies, tariffs, ICD-10 codes, members
│   ├── samples/                    A few committed sample cases
│   └── scenarios.md                What each synthetic case is designed to test
│
├── evals/                          Accuracy runs against known correct answers
├── docs/                           Problem, architecture, rules, decisions, security
├── deploy/                         Dockerfile and start script
├── render.yaml                     Render blueprint for the backend
└── .github/workflows/ci.yml        CI
```

## 🔄 How It Works

### The whole journey

```mermaid
sequenceDiagram
    autonumber
    actor Desk as Hospital desk
    participant App as Web app + API
    participant Worker
    participant Gemini
    actor MO as Medical officer

    Desk->>App: Upload documents
    Note over App: Files saved, deadline clock starts
    App->>Worker: Job queued
    loop Each page
        Worker->>Gemini: Page image
        Gemini-->>Worker: Proposed values
        Note over Worker: OCR must confirm each value
    end
    Note over Worker: Four checks, lane, draft reply
    Worker-->>App: Results saved
    MO->>App: Open the case
    App-->>MO: Values, evidence, deductions, lane
    MO->>App: Approve, query or refer
    Note over App: Decision and audit entry saved
```

### 1. Reading: two readers must agree

```mermaid
flowchart TB
    page["Page image"]
    ocr["Tesseract OCR<br/>every word and where it sits"]
    model["Gemini<br/>proposes values and bill rows"]
    agree{"Same characters<br/>in the same place?"}
    auto["Trusted value<br/>with an evidence box on the page"]
    review["Needs review<br/>a person confirms it"]
    page --> ocr --> agree
    page --> model --> agree
    agree -->|Yes| auto
    agree -->|No| review
    classDef good fill:#dafbe1,stroke:#1a7f37,color:#0f5323
    classDef warn fill:#fff8c5,stroke:#9a6700,color:#633c01
    class auto good
    class review warn
```

### 2. Facts

The values that were read become the facts the rules need. Cover facts, such as policy dates,
declared conditions and the amount already used, come from the insurer's own member record,
never from the hospital's form.

If a needed fact is not confirmed, the rules are not run. The case goes to the red lane with a
list of what to confirm.

### 3. The four checks

| # | Check | What it looks at |
|---|---|---|
| 1 | **Documents and totals** | Are the required documents there? Do the bill lines add up? |
| 2 | **Eligibility** | Policy active, waiting periods, exclusions, hospital network, identity |
| 3 | **Warnings** | Procedure does not fit the diagnosis, a medicine that points to an undeclared condition, tariff above the agreed package, duplicate bill lines |
| 4 | **Deductions** | Non-payable items, room rent, ICU limits, sub-limits, co-pay. Each has a code, an amount and a policy clause |

Warnings are for a person to check. They never change the amount.

### 4. Lanes

| Lane | Meaning | When |
|---|---|---|
| 🟢&nbsp;**Green** | One&nbsp;click | Everything passes and there are no deductions |
| 🟡&nbsp;**Amber** | Quick&nbsp;review | Only standard deductions: non-payable items, room rent, ICU limits, sub-limits, co-pay |
| 🔴&nbsp;**Red** | Careful&nbsp;review | Anything else: a missing document, totals that do not add up, not eligible, outside the network, a warning, an unconfirmed value, or the sum insured used up |

No lane is a refusal. Every case needs at least one click from a person.

```mermaid
flowchart TB
    start(["Values read from the documents"])
    q1["Is every needed value confirmed?"]
    q2["Documents, totals, eligibility,<br/>network and warnings all clear?"]
    q3["Are there any deductions?"]
    q4["Are they all standard deductions?"]
    red["RED · careful review"]
    amber["AMBER · quick review"]
    green["GREEN · one click"]
    start --> q1
    q1 -->|No| red
    q1 -->|Yes| q2
    q2 -->|No| red
    q2 -->|Yes| q3
    q3 -->|No| green
    q3 -->|Yes| q4
    q4 -->|Yes| amber
    q4 -->|No| red
    classDef red fill:#ffebe9,stroke:#cf222e,color:#82071e
    classDef amber fill:#fff8c5,stroke:#9a6700,color:#633c01
    classDef green fill:#dafbe1,stroke:#1a7f37,color:#0f5323
    class red red
    class amber amber
    class green green
```

### 5. Decision

A medical officer can correct any value, which runs the checks again, and then approves,
queries the hospital or refers the case to the Claims Review Committee.

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: hospital uploads
    RECEIVED --> PROCESSING: worker starts
    PROCESSING --> READY_FOR_REVIEW: read and checked
    PROCESSING --> FAILED: reading gave up
    READY_FOR_REVIEW --> APPROVED: approve
    READY_FOR_REVIEW --> REFERRED: refer
    READY_FOR_REVIEW --> QUERY_RAISED: query
    QUERY_RAISED --> RECEIVED: hospital adds documents
```

A reviewer can also decide before the reading has finished, or after it failed. The deadline
belongs to the person, so the software never blocks them.

### Two stages

| Stage | What the hospital sends | Deadline | Money step |
|---|---|---|---|
| **Pre-authorisation** | Request form, notes, cost estimate | 1 hour | Approve an amount |
| **Discharge** | Final itemised bill, discharge summary | 3 hours | Line-by-line deductions |

## 💾 Database

```mermaid
erDiagram
    policies ||--o{ members : covers
    policies ||--o{ cases : "applies to"
    cases ||--|{ submissions : has
    submissions ||--|{ documents : contains
    documents ||--o{ extracted_fields : "read into"
    submissions ||--o{ bill_lines : lists
    submissions ||--o{ check_results : "checked by"
    submissions ||--o{ deductions : "priced with"
    submissions ||--o{ decisions : "decided by"
    users ||--o{ decisions : makes
```

| Table | What it holds |
|---|---|
| `users` | People and their role: hospital desk, medical officer, supervisor, admin |
| `policies` | Policy products and their structured rules, with who confirmed them |
| `members` | The insurer's record of each member: cover dates, declared conditions, amount used |
| `cases` | One hospital admission |
| `submissions` | One stage of a case, with its deadline, status, lane and recommended amount |
| `documents` | Each uploaded file |
| `extracted_fields` | Each value read from a document, its position on the page, and any correction |
| `bill_lines` | Each line of the estimate or bill |
| `check_results` | The outcome of each of the four checks |
| `deductions` | Each deduction: code, amount, bill lines, policy clause |
| `decisions` | What the reviewer decided, and who |
| `jobs`, `audit_events`, `model_calls`, `stored_files` | Job queue, audit trail, model usage log, uploaded file contents |

Money is stored as whole paise and sent over the API as decimal strings such as `"115000.00"`.
Times are stored in UTC.

## 🔌 API

| Method and path | What it does | Who |
|---|---|---|
| `POST /cases` | Open a case with its first submission. The deadline clock starts | Hospital desk, staff |
| `POST /cases/{id}/submissions` | Add a later submission, such as the discharge request | Hospital desk, staff |
| `POST /submissions/{id}/documents` | Add documents, such as the reply to a query | Hospital desk, staff |
| `GET /submissions` | Work list, most urgent deadline first | Staff |
| `GET /cases/{id}` | Everything about a case | Staff |
| `GET /documents/{id}/file` | The stored file | Staff |
| `PATCH /fields/{id}` | Correct a value. The checks run again | Medical officer, supervisor |
| `POST /submissions/{id}/decision` | Approve an amount, query the hospital, or refer | Medical officer, supervisor |
| `POST /cases/{id}/close` | Close a case | Medical officer, supervisor |
| `DELETE /cases/{id}` | Hide a case. Its records and audit trail are kept | Medical officer, supervisor |
| `GET /cases/{id}/audit` | Who did what, in order | Staff |
| `GET /policies`, `GET /policies/{id}` | Policy products and their rules | Staff |
| `POST /policies/{id}/verify` | Confirm the rules match the wording | Supervisor, admin |

There is no reject action. A refusal is referred to the Claims Review Committee. Interactive
API docs are at `/docs` when the API is running.

## 🧪 Testing and Evaluation

| Test | What it checks |
|---|---|
| **Rule engine** | Replays 50 synthetic cases at both stages (100 answer keys) and requires identical results |
| **Checks** | Loads each case as if every page was read correctly. Lane, amount and deductions must match the answer key |
| **End to end** | Uploads real PDFs, reads them with Gemini and Tesseract, compares with the answer key |
| **CI replay** | The same pipeline using saved model answers, so it needs no key and gives the same result every run |

Recorded run on 9 December 2026, on clean PDFs, covering 20 stages of 10 cases:

| Result | Stages |
|---|---:|
| Same lane and amount as the answer key | 15 |
| Held for a person because the two readers disagreed on one value | 5 |
| Wrong amount or lane | 0 |

This is a small test on clean, typed, synthetic documents. See [evals/README.md](evals/README.md)
for its limits.

## 🌐 Deployment

```mermaid
flowchart LR
    browser(["Browser"]) --> vercel["Vercel<br/>Next.js web app"]
    vercel -->|/api proxy| render["Render · Docker<br/>API + worker"]
    render --> supabase[("Supabase Postgres<br/>data + uploaded files")]
    render -.->|page images| gemini["Gemini API"]
```

| Part | Where | Notes |
|---|---|---|
| **Web app** | Vercel | Root directory `frontend`, with `BACKEND_URL` set to the backend's address |
| **API and worker** | Render free web service (Docker) | `render.yaml`, `deploy/Dockerfile`, `deploy/start.sh`. Includes Poppler and Tesseract |
| **Database and files** | Supabase Postgres | Files are kept as rows, because the backend host has no lasting disk |

Live demo: https://preauth-copilot.vercel.app (backend: https://preauth-copilot-api.onrender.com).
The free backend sleeps after 15 minutes without visitors and takes about a minute to wake.

Render builds the container from this repository using `render.yaml` and asks once for the
database address and the model key. It makes up the signing secret itself. On start the
container updates the database, adds the starting records and runs the worker beside the API.

Before deploying the demo, set the four demo passwords in Render's environment. See
[the demo account list](docs/security.md#sign-in). The server assigns the role and issues an
expiring token only after checking the credentials. Pages sent to the hosted model are capped
per day.

## 🧭 Roadmap

- [x] Phase 0: repository, backend skeleton, CI
- [x] Phase 1: verified rules and synthetic data
- [x] Phase 2: database, API, job queue and worker
- [x] Phase 3: document-reading MVP and synthetic smoke test
- [x] Phase 4: the four checks, lane routing, draft reply, reviewer corrections
- [x] Phase 5: web app (inbox, case review, policies, dashboard)
- [x] Phase 6: token sign-in, security headers, structured logs, model-call log, reading check in CI
- [x] Phase 7: deployment
