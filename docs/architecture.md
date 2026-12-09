# Architecture

```mermaid
flowchart TD
    H[Hospital desk / TPA staff] -->|upload documents| WEB
    MO[Medical officer] <-->|review, edit, approve| WEB

    subgraph WEB[Web app - Next.js]
        INBOX[Inbox with deadline timers]
        CASE[Case review: document viewer + evidence]
        POL[Policy library]
        DASH[Dashboard]
    end

    WEB -->|HTTPS, login + roles| API[API - FastAPI]
    API --> JOBS[(Job table)]
    JOBS --> W

    subgraph W[Worker: case pipeline]
        R1[1 Classify pages] --> R2[2 OCR with positions]
        R2 --> R3[3 Extract fields - Gemini]
        R3 --> R4[4 Verify against the page]
        R4 --> G1[Check 1: documents + clock]
        G1 --> G2[Check 2: eligibility - code]
        G2 --> G3[Check 3: clinical + fraud warnings - Gemini]
        G3 --> G4[Check 4: deductions - code]
        G4 --> LANE[Lane: green / amber / red + draft reply]
    end

    W --> DB[(Postgres + pgvector)]
    W --> FILES[(Document storage)]
    API --> DB
```

## How a case flows

1. **Upload.** The API stores the files, records the time received and queues a job.
2. **Read.** The worker turns PDFs into page images, straightens them, and runs OCR that keeps
   each word's position. Gemini extracts structured fields. Each field must match text found on
   the page; bill lines must add up to the bill total. Anything that fails is marked for a
   human.
3. **Four checks.**
   - *Documents and clock*: required documents for the stage; timestamps for the deadline.
   - *Eligibility*: policy active, cover left, waiting periods. Plain code.
   - *Clinical and fraud warnings*: does treatment fit the diagnosis, signs of an undisclosed
     illness, tariff variance, duplicates. Gemini raises warnings with citations; it does not
     decide.
   - *Deductions*: non-payable items, proportionate room rent, sub-limits, co-pay. Plain code.
     Each deduction carries a code, an amount, its source on the page and the policy clause.
4. **Lane.** Green (clean, one click), amber (standard deductions, quick review) or red (needs
   a careful look). The AI never rejects a claim.
5. **Decision.** A medical officer approves, edits or queries. Every action goes to the audit
   log.

## Two stages

| Stage | Input | Deadline | Money step |
|---|---|---|---|
| Pre-authorisation | Request form, notes, cost **estimate** | 1 hour | Approve an amount |
| Discharge | Final **itemised bill**, discharge summary | 3 hours | Line-by-line deductions |

## Stack

| Part | Choice |
|---|---|
| Web app | Next.js on Vercel |
| API and worker | FastAPI on Hugging Face Spaces |
| Database, files, login | Supabase (Postgres, pgvector, storage, auth) |
| OCR | RapidOCR / Tesseract on CPU |
| Language model | Gemini API |
| CI | GitHub Actions |
