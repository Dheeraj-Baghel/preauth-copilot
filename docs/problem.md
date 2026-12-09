# Problem

## Who has the problem

A health insurer, or the third-party administrator (TPA) that processes claims for it. The
user is the medical officer who reviews hospital requests.

## What happens today

1. A patient with cashless cover is admitted. The hospital's insurance desk sends a
   pre-authorisation request: a form, doctor's notes, test reports and a cost estimate.
2. The medical officer checks, by hand:
   - Is the policy active, and is there cover left?
   - Is the illness covered, or inside a waiting period or exclusion?
   - Does the room and the treatment fit the policy's limits?
   - Is the cost in line with the hospital's agreed tariff?
   - Is any document missing?
3. They reply: approve an amount, ask for more documents, or recommend refusal.
4. At discharge the hospital sends the final itemised bill, and the officer works out what is
   payable line by line.

## Why it hurts

- **Deadlines.** IRDAI's Master Circular on Health Insurance Business (29 May 2024) asks for a
  decision on a cashless request within one hour and final authorisation within three hours of
  the discharge request. If the discharge authorisation is late, the insurer bears the extra
  hospital charges.
- **Volume and reading load.** Each request is many pages, often scanned or photographed, some
  handwritten, checked against a long policy document.
- **Errors cost money both ways.** Paying what the policy excludes is leakage. Refusing what it
  covers harms a patient and brings complaints.

## What success looks like

| Measure | Why it matters |
|---|---|
| Time from upload to recommendation | Leaves the reviewer most of the hour |
| Bill line-item accuracy | One misread digit changes the payout |
| Wrong approvals on the test set | Must be zero for rule-breaking claims |
| Share of cases a reviewer clears in one click | Reviewer time saved |

The exact rules this project relies on, with their sources, are in [rules.md](rules.md).
