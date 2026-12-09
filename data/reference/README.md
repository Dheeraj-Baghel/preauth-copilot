# Reference fixtures

| Files | Provenance and use |
|---|---|
| `non_payables.json` | All 146 serials in the historical IRDAI 2020 Annexure I, Lists I–IV, with synthetic Indian invoice aliases. No extra illustrative items listed as official. Roman list plus `num` identifies a row. This is not a universally enforceable current deduction list; use the applicable contract and provider arrangement. |
| `icd10_subset.json` | WHO ICD-10 2019 subset, not ICD-10-CM. Verified against the [WHO English ClaML export](https://icdcdn.who.int/icd10/claml/icd102019en.xml.zip); diabetes `.9` comes from the shared modifier. The 2019 version uses A97.0 for dengue without warning signs. Clinical categories and surgical and waiting-period flags are fixture annotations. |
| `drug_conditions.json` | Indicative search clues for commonly used generics and a few real single-ingredient medicine aliases. See the source links in the file. No drug string establishes a diagnosis, its onset, its disclosure status or a treatment recommendation. |
| `hospitals.json`, `tariffs.json` | Eight invented providers in real Indian cities. Six have synthetic cashless rate cards with 15 package tariffs apiece. Policy network lists can be narrower. Prices are invented in INR; cards distinguish room-dependent rates from flat ones. |
| `policies/` | Five specimen indemnity products issued by invented insurers. `.rules.json` is the canonical set of configurable terms; each term links to a numbered clause in the corresponding eight-page generated `.pdf`. A case-level insurer schedule supplies member-specific dates, prior utilisation and disclosures. |

No real patient, insurer or hospital records are included. The clinical references and historical regulatory lists are factual reference vocabularies, not patient or policy records. See [`docs/rules.md`](../../docs/rules.md) for status and limitations.
