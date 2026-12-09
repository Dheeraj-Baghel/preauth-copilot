# Scope

## In scope

- Synthetic data: policies, hospital tariffs, a non-payable items list, about 50 cases at the
  pre-authorisation and discharge stages, in clean and degraded versions with correct answers.
- Document reading with every value checked against the page, and a bill-totals check.
- The four checks, with deduction codes and policy-clause citations.
- Green, amber and red lanes, with a switch for automatic green approvals (off by default).
- Web app: inbox with deadline timers, case review screen, policy library, dashboard.
- Login with roles, and an audit log.
- Accuracy tests in CI, error tracking, tracing of model calls.
- A deployed instance with a public link.

## Stretch

- Export of a case as NHCX FHIR `Claim` / `ClaimResponse` resources.
- Email to the hospital.

## Out of scope

- Integration with a real insurer's core system.
- Real patient data.
- A mobile app.
- Training or fine-tuning models.
- Automatic rejection of any claim.
