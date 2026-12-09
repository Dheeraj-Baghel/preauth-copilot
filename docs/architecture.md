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
        G2 --> G3[Check 3: clinical + fraud warnings - code]
        G3 --> G4[Check 4: deductions - code]
        G4 --> LANE[Lane: green / amber / red + draft reply]
    end

    W --> DB[(Postgres + pgvector)]
    W --> FILES[(Document storage)]
    API --> DB
```

## How a case flows

1. **Upload.** The API stores the files, records the time received and queues a job.
2. **Read.** The worker turns PDFs into page images and runs OCR that keeps each word's
   position. Gemini proposes the fields and bill rows. A value is used only if OCR read the
   same characters at the same place (under the right heading, or on the same printed row).
   Anything else is marked for a person. Bill section headings and service dates are taken
   from OCR alone.
3. **Facts.** The read values are turned into the facts the rules need. Cover facts (dates,
   declared conditions, amount already used) come from the insurer's own member record, never
   from the hospital's form. If a needed fact is not confirmed, the rules are not run: the
   case goes to the red lane with the list of what to confirm.
4. **Four checks**, all plain code:
   - *Documents and totals*: required documents for the stage; do the lines add up.
   - *Eligibility*: policy active, waiting periods, exclusions, network, identity.
   - *Warnings*: procedure does not fit the diagnosis, a medicine in the admission note that
     points to an undeclared long-standing condition, tariff above the agreed package,
     duplicate bill lines. Warnings are for a person to check; they never change the amount.
   - *Deductions*: non-payable items, room rent, proportionate deduction, sub-limits, co-pay.
     Each deduction carries a code, an amount, the bill lines and the policy clause.
5. **Lane.** Green (clean, one click), amber (standard deductions, quick review) or red (needs
   a careful look). Nothing is approved or refused by the software.
6. **Decision.** A medical officer corrects any value, which re-runs the checks, then
   approves, queries or refers. Every action goes to the audit log.

The language model's only job is reading. It does no arithmetic and applies no rule.

## Two stages

| Stage | Input | Deadline | Money step |
|---|---|---|---|
| Pre-authorisation | Request form, notes, cost **estimate** | 1 hour | Approve an amount |
| Discharge | Final **itemised bill**, discharge summary | 3 hours | Line-by-line deductions |

## Stack

| Part | Choice |
|---|---|
| Web app | Next.js on Vercel |
| API and worker | FastAPI in one Docker container on Render |
| Database and files | Supabase Postgres (files as rows) |
| Sign-in | Signed tokens issued by the API for demo accounts |
| OCR | Tesseract on CPU |
| Language model | Gemini API |
| CI | GitHub Actions |
