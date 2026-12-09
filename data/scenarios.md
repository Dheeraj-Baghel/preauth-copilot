# Synthetic case matrix

Default seed: `20261209`. 50 admissions, each with two stages. Case lanes: **18 GREEN / 13 AMBER / 19 RED**. Case lane is the more cautious of the two stage lanes, not a final insurer decision.

All truth files are in `truth/`. A check mark indicates a miniature bundle in `samples/`. Generate complete bundles with `cd datagen && uv run preauth-datagen` from the repository.

| Case | Scenario | Product | Pre-auth | Discharge | Case lane | Scan | Sample |
|---|---|---|---|---|---|---|---|
| [PA-001](truth/PA-001.json) | clean | FIC-PRIME | GREEN | GREEN | GREEN | light | ✓ |
| [PA-002](truth/PA-002.json) | clean | FIC-PLUS | GREEN | GREEN | GREEN | light |  |
| [PA-003](truth/PA-003.json) | clean | FIC-PRIME | GREEN | GREEN | GREEN | light |  |
| [PA-004](truth/PA-004.json) | clean | FIC-GROUP | GREEN | GREEN | GREEN | light |  |
| [PA-005](truth/PA-005.json) | clean; handwriting-style note | FIC-PRIME | GREEN | GREEN | GREEN | heavy | ✓ |
| [PA-006](truth/PA-006.json) | clean | FIC-PRIME | GREEN | GREEN | GREEN | light |  |
| [PA-007](truth/PA-007.json) | room proportionate | FIC-CORE | AMBER | AMBER | AMBER | light | ✓ |
| [PA-008](truth/PA-008.json) | room proportionate category | FIC-PLUS | AMBER | AMBER | AMBER | heavy |  |
| [PA-009](truth/PA-009.json) | room no differential billing | FIC-PLUS | AMBER | AMBER | AMBER | light |  |
| [PA-010](truth/PA-010.json) | consumables no rider | FIC-PLUS | AMBER | AMBER | AMBER | light |  |
| [PA-011](truth/PA-011.json) | consumables rider | FIC-PRIME | GREEN | GREEN | GREEN | light |  |
| [PA-012](truth/PA-012.json) | bundled list ii iii iv | FIC-PRIME | AMBER | AMBER | AMBER | heavy |  |
| [PA-013](truth/PA-013.json) | co pay | FIC-CORE | AMBER | AMBER | AMBER | light |  |
| [PA-014](truth/PA-014.json) | initial wait illness | FIC-PRIME | RED | RED | RED | light | ✓ |
| [PA-015](truth/PA-015.json) | initial wait accident allowed; handwriting-style note | FIC-PLUS | GREEN | GREEN | GREEN | light |  |
| [PA-016](truth/PA-016.json) | specific wait | FIC-PLUS | RED | RED | RED | heavy |  |
| [PA-017](truth/PA-017.json) | declared ped inside wait | FIC-CORE | RED | RED | RED | light |  |
| [PA-018](truth/PA-018.json) | declared ped after wait | FIC-PLUS | GREEN | GREEN | GREEN | light |  |
| [PA-019](truth/PA-019.json) | group ped from day one | FIC-GROUP | GREEN | GREEN | GREEN | light |  |
| [PA-020](truth/PA-020.json) | undeclared ped young | FIC-PRIME | RED | RED | RED | heavy | ✓ |
| [PA-021](truth/PA-021.json) | undeclared ped after moratorium | FIC-PLUS | RED | RED | RED | light |  |
| [PA-022](truth/PA-022.json) | non network | FIC-PRIME | RED | RED | RED | light |  |
| [PA-023](truth/PA-023.json) | tariff above 15 pct | FIC-PRIME | GREEN | RED | RED | heavy |  |
| [PA-024](truth/PA-024.json) | duplicate line; handwriting-style note | FIC-PRIME | GREEN | RED | RED | heavy |  |
| [PA-025](truth/PA-025.json) | missing pre auth investigation | FIC-PRIME | RED | GREEN | RED | light |  |
| [PA-026](truth/PA-026.json) | policy number mismatch | FIC-PRIME | RED | RED | RED | light |  |
| [PA-027](truth/PA-027.json) | bill totals mismatch | FIC-PRIME | GREEN | RED | RED | heavy | ✓ |
| [PA-028](truth/PA-028.json) | diagnosis estimate mismatch | FIC-PRIME | RED | GREEN | RED | light |  |
| [PA-029](truth/PA-029.json) | sum insured nearly exhausted | FIC-PRIME | RED | RED | RED | light |  |
| [PA-030](truth/PA-030.json) | investigation only | FIC-GROUP | RED | RED | RED | heavy |  |
| [PA-031](truth/PA-031.json) | cataract per eye cap | FIC-PLUS | AMBER | AMBER | AMBER | light |  |
| [PA-032](truth/PA-032.json) | icu cap only | FIC-PLUS | AMBER | AMBER | AMBER | light |  |
| [PA-033](truth/PA-033.json) | clean | FIC-PRIME | GREEN | GREEN | GREEN | heavy |  |
| [PA-034](truth/PA-034.json) | clean; handwriting-style note | FIC-GROUP | GREEN | GREEN | GREEN | light |  |
| [PA-035](truth/PA-035.json) | clean | FIC-PLUS | GREEN | GREEN | GREEN | heavy |  |
| [PA-036](truth/PA-036.json) | clean | FIC-PRIME | GREEN | GREEN | GREEN | light |  |
| [PA-037](truth/PA-037.json) | specific wait boundary allowed | FIC-PLUS | GREEN | GREEN | GREEN | light |  |
| [PA-038](truth/PA-038.json) | initial wait boundary allowed | FIC-PLUS | GREEN | GREEN | GREEN | heavy |  |
| [PA-039](truth/PA-039.json) | senior sublimit and co pay | FIC-SENIOR | AMBER | AMBER | AMBER | light |  |
| [PA-040](truth/PA-040.json) | room cap no ratio clause | FIC-GROUP | AMBER | AMBER | AMBER | light |  |
| [PA-041](truth/PA-041.json) | tariff at 15 pct allowed | FIC-PRIME | GREEN | GREEN | GREEN | light |  |
| [PA-042](truth/PA-042.json) | patient name mismatch; handwriting-style note | FIC-PLUS | RED | RED | RED | heavy |  |
| [PA-043](truth/PA-043.json) | missing discharge summary | FIC-PRIME | GREEN | RED | RED | light |  |
| [PA-044](truth/PA-044.json) | outside plan network | FIC-GROUP | RED | RED | RED | heavy |  |
| [PA-045](truth/PA-045.json) | rider does not unbundle | FIC-PRIME | AMBER | AMBER | AMBER | light |  |
| [PA-046](truth/PA-046.json) | unrelated declared ped | FIC-CORE | AMBER | AMBER | AMBER | light |  |
| [PA-047](truth/PA-047.json) | sum insured exhausted | FIC-GROUP | RED | RED | RED | heavy |  |
| [PA-048](truth/PA-048.json) | initial wait accident allowed; handwriting-style note | FIC-PLUS | GREEN | GREEN | GREEN | light |  |
| [PA-049](truth/PA-049.json) | specific wait and non network | FIC-CORE | RED | RED | RED | heavy |  |
| [PA-050](truth/PA-050.json) | senior fixed room cap | FIC-SENIOR | AMBER | AMBER | AMBER | light |  |
