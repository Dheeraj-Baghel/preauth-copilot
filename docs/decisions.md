# Design decisions

| # | Decision | Why | Cost |
|---|---|---|---|
| 1 | The model reads documents; code does all arithmetic and rule checks | Rupee amounts must be exact and repeatable, and a reviewer must be able to trace them | Rules have to be written and tested by hand |
| 2 | Every extracted value must match text found on the page by a separate OCR pass | Catches misreads and invented values | Two readers to run and reconcile |
| 3 | The model never rejects; it recommends approve, partial or query | A wrong refusal harms a patient, and repudiation needs human sign-off | Fewer cases are fully automatic |
| 4 | Green-lane auto-approval is a setting, off by default | An insurer would widen automation gradually | One extra click per clean case |
| 5 | Jobs are rows in Postgres, not a separate queue service | One less service to run at this scale | Would move to a workflow engine at high volume |
| 6 | Hosted model behind a small interface, OCR on CPU | Runs on free tiers; the model can be swapped for a self-hosted one | Free-tier rate limits; demo cases are pre-processed |
| 7 | Policies are converted to structured rules once and confirmed by a person | Cases then run against verified rules, not a fresh reading each time | A setup step for each new policy |
| 8 | Synthetic data only | No privacy risk, and correct answers are known exactly | Accuracy on real documents is untested |
| 9 | Money is stored as whole paise and sent as decimal strings | Floating point cannot hold rupee amounts exactly | Conversion at the edges of the API |
| 10 | A reviewer can decide before the machine has finished, or after it failed | The deadline belongs to the person; the software must never block them | The pipeline has to check it is not overwriting a decision |
| 11 | A query to the hospital does not move the deadline | No rule was found that allows a pause | Less time left after a slow reply |
| 12 | The model only reads; the clinical and fraud warnings are code too | A drug table and a date test give the same answer every time and can be tested against answer keys | Catches only patterns that were written down |
| 13 | A value is trusted only when the model and OCR independently read the same characters in the same place | One reader's mistake (the model once read a surname with an extra letter) is caught by the other | More values go to a person, especially on poor scans |
| 14 | If a needed fact is unconfirmed, the rules do not run at all | A recommended amount built on a guess looks as trustworthy as a real one | The reviewer must confirm a value before seeing an amount |
| 15 | Cover facts come from the insurer's member record, not the hospital's form | The hospital is not the source of truth for the policy | Needs the member record to exist |
| 16 | The rule engine is the same code that produced the answer keys | One definition of the rules; tests replay all 100 stage answers | Agreement shows the wiring is right, not that the rules match a real contract |
| 17 | Automatic approval of green cases is not built | Reading accuracy has only been measured on a handful of clean synthetic cases | Every case needs at least one click |
| 18 | Model calls are logged in our own table (model, time, outcome, tokens), not a hosted tracing service | No account, no page content leaves, and the numbers sit next to the cases | No trace viewer; a hosted tool could be added behind the same call |
| 19 | CI replays saved model answers instead of calling the model | No key in CI, no quota, and the same answers every run, so a failure means our code changed | Does not notice the model itself getting better or worse |
| 20 | A sign-in token proves identity only; the role is read from our users table | A token cannot grant itself access | Users must be registered with the insurer first |
| 21 | Uploaded files are rows in the database when deployed | The free backend host has no lasting disk, and one store is simpler to back up and to explain | Not suitable for volume; object storage would replace it behind the same two methods |
| 22 | The public demo signs people in by role with a signed, expiring token and no password | Reviewers of the demo should not need accounts, yet every request should still be checked the real way | Anyone with the link can be any role, so it is only for synthetic data |
| 23 | The backend runs on Render's free tier, not Hugging Face Spaces | Hugging Face began charging for Docker Spaces; the container is ordinary Docker, so moving was a config file | Sleeps after 15 minutes idle and takes about a minute to wake |
