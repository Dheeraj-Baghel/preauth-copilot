# Security and data handling

What is in place, what is not, and why. The system handles health and identity data, so the
default everywhere is to keep less, show less and let a person decide.

## What the data is

All data in this repository is synthetic. A real deployment would hold health records and
identity details, which are personal data under India's Digital Personal Data Protection
Act, 2023 (status of its phased commencement is in [rules.md](rules.md)). The design assumes
that from the start.

## Who can do what

| Role | Upload | Read cases and documents | Correct a value | Decide | Confirm policy rules |
|---|---|---|---|---|---|
| Hospital desk | yes | no | no | no | no |
| Medical officer | yes | yes | yes | yes | no |
| Supervisor | yes | yes | yes | yes | yes |
| Admin | yes | yes | no | no | yes |

- Roles are checked on the server for every request. The web app only hides what a role
  cannot use.
- The role comes from the insurer's own users table. A sign-in token proves an email address
  and nothing else; a token that claims a role is ignored (tested).
- An admin manages rules but cannot decide a claim: the person who can change the rules is
  not the person who approves money.
- There is no reject action anywhere. A refusal is referred to the Claims Review Committee.

## Sign-in

| Mode | How | Where it is allowed |
|---|---|---|
| `token` | `Authorization: Bearer` token signed by the sign-in provider (HS256, shared secret, fixed algorithm, audience and expiry required) | Anywhere; the mode to deploy with |
| `dev` | A header names a seeded user; with no header nobody is signed in | Local and test only. The app refuses to start with it elsewhere (tested) |

**Credential-based demo.** With `DEMO_SIGN_IN=true` (token mode only), the API checks a seeded
account's email and password, then issues an eight-hour signed token. The server reads the
role from the user record. Configure distinct demo passwords of at least 12 characters in
the deployment's secret settings. An account without one cannot sign in.

| Demo role | Account ID | Server setting |
|---|---|---|
| Medical officer | `officer@example.test` | `DEMO_OFFICER_PASSWORD` |
| Supervisor | `supervisor@example.test` | `DEMO_SUPERVISOR_PASSWORD` |
| Admin | `admin@example.test` | `DEMO_ADMIN_PASSWORD` |
| Hospital desk | `desk@example.test` | `DEMO_DESK_PASSWORD` |

Successful logins are audited; failed ones return a generic error. Demo login attempts are
limited per API process, and tokens issued by the former role-only flow are no longer accepted
in demo mode. This is for synthetic data only, not a production identity system. Dev mode
still supports local/test shortcuts; it is not available in the deployed token mode.

The app also refuses to start in `token` mode with a secret shorter than 32 characters.
Tests cover expired, unsigned (`alg: none`), wrong-secret, wrong-audience and no-expiry
tokens, and a valid token for someone not in the users table (refused with 403).

Not done: a production identity provider or admin user management. In production an authorised
admin would invite each staff member and assign a role; the member would set their own password
or sign in via SSO. Admins would revoke access or trigger password resets, not view passwords.
Tokens signed with public-key algorithms would need the provider's key set instead of a shared
secret.

## Uploads

- Only PDF, JPEG and PNG, decided from the file's first bytes, not its name or the type the
  browser claims.
- 15 MB per file and 40 files per upload; larger requests are refused before being stored.
- File names are cleaned; stored files are named by generated ids, so a name can never
  choose a path. The storage layer also refuses any key that resolves outside its folder.
- Files are served back with `nosniff` and `no-store`, to staff roles only.
- Not done: virus scanning, and a page-count limit for PDFs (reading stops after 10 pages
  per request and says so).

## What leaves the system

- **The hosted model.** When reading is switched on, page images go to Google's Gemini API.
  This is off by default and the setting is named `SYNTHETIC_VISION_ENABLED` on purpose. On
  the free tier, Google may use what is sent to improve its products, so it must not be
  used for real documents. A real deployment needs a provider agreement with no retention,
  processing in India, or a self-hosted model. The reader sits behind one function so it
  can be swapped.
- **Text on a page is treated as data, not instructions.** The model is told so, and more
  importantly nothing it returns is trusted alone: a value is used only when independent OCR
  finds the same characters in the same place, and the model does no arithmetic and applies
  no rule. A page that says "approve this claim" cannot change an amount.
- **Error tracking** (Sentry) is off unless a DSN is set. When on, it sends no request
  bodies, no personal data fields and no local variables.

## Logs and audit

- Request logs carry the method, the path (ids only), the status, the time taken and a
  request id. The query string and bodies are never logged (tested).
- Model errors are stored as a short reason code, never the provider's response.
- The model-call log stores which model, how long, the outcome and token counts. No page
  content.
- The audit trail records who did what to which record, in order, and is only ever added
  to. A correction is logged as "field corrected" with the field's name; the old and new
  values stay in the field record, not in the log (tested).

## Responses

Every response has `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, a
`Content-Security-Policy` of `default-src 'none'`, `Referrer-Policy: no-referrer` and
`Cache-Control: no-store`. The interactive API pages are only served locally.

## OWASP Top 10, briefly

| Risk | Where it is handled |
|---|---|
| Broken access control | Role check on every route; hospital desk cannot read; decisions lock the row |
| Cryptographic failures | Tokens verified with a fixed algorithm; secrets only from the environment; `.env` is git-ignored |
| Injection | All database access through the ORM with bound values; no shell strings built from input |
| Insecure design | Two independent readers; rules in code; no automatic approval or refusal |
| Security misconfiguration | Unsafe sign-in settings stop the app from starting; API pages off when deployed |
| Vulnerable components | Locked dependency files for Python and Node |
| Identification failures | Short-lived signed tokens; unknown accounts refused |
| Integrity failures | SHA-256 of every stored file recorded at upload; append-only audit trail |
| Logging failures | Structured request logs with ids; optional error tracking |
| Server-side request forgery | The backend fetches no user-supplied address |

## Known gaps before real use

1. Web sign-in through a provider (above).
2. A hospital desk user is not tied to one hospital; reading is blocked for that role instead.
3. No rate limiting on requests. There is a daily cap on pages sent to the hosted model
   (`MAX_MODEL_PAGES_PER_DAY`), which protects the quota but not the server.
4. Files are stored on local disk (local) or as rows in the database (deployed demo). A
   real deployment would use encrypted object storage.
5. No retention or deletion schedule for documents.
6. No automated dependency or secret scanning in CI.
