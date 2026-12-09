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
uv run uvicorn preauth_backend.main:app --reload   # http://127.0.0.1:8000/docs
uv run pytest
```

Copy `.env.example` to `.env` first if you need to change a setting.

## Roadmap

- [x] Phase 0: repository, backend skeleton, CI
- [ ] Phase 1: verified rules and synthetic data
- [ ] Phase 2: database and API
- [ ] Phase 3: document reading and extraction
- [ ] Phase 4: the four checks and lane routing
- [ ] Phase 5: web app
- [ ] Phase 6: security, monitoring, accuracy tests in CI
- [ ] Phase 7: deployment
