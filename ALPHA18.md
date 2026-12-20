# Alpha.18 — Acceptance fixes

Base: exact published alpha.17 `db9800adf8b50e1e77eca99369740668cde9383e`; branch `dot/alpha18`, no merge.
Only presentation, release version, regression tooling, and this report changed. No parser, schema, import, EV, filter, replay or analyzer changes.

## Accepted changes

- Both Overview stages show VPIP and PFR before RFI using the existing stat ledger and definitions. Event/opportunity counts and missing-state distinctions unchanged.
- Signed numerical results use positive green, negative red, zero/missing neutral. Graph colors, legends and series unchanged. The profile's two signed summary rates use the same presentation rule.
- Numeric statistics and placeholders have the same right edge, including clickable cells, while row labels remain left aligned. Column selection and stack boundaries are unchanged.

## Private control archive, aggregate observations only

Baseline reimport of the original 3,527 hands and 136 tournament summaries: 2,320 Rush, 1,207 Final, zero unknown stage/parse errors. Existing `explorer.observation` and `metrics`:

| Metric | Verified value and denominator |
|---|---|
| Final entry rate | 72/136 = 52.94117647% (64 confirmed Rush busts) |
| Mean carry | 117,837 / (52 + 64) = 1,015.83620690 chips; confirmed Rush busts contribute zero; missing entry stacks excluded |
| Mean entry stack | 117,837 / 52 = 2,266.09615385 chips; only inferred/usable nine-player entries |
| Mean chip share | Mean of per-entry Hero stack / sum of nine stacks × 100 = 12.58942308%; 52 entries, each table total 18,000 chips |
| Incomplete prefix | 20 of 72 Final entries; all reason "No full starting table observed" |

The first recorded Final hand had eight dealt players in 15 cases, seven in three, and six in two. The existing logic requires a continuous recorded Rush-to-Final prefix and nine valid occupied seats to infer an entry stack. The missing nine-player observation is the exact exclusion reason, not a confirmed missing tournament outcome. 17 of these 20 histories later end at zero stack, 3 have unverified ending; they are still Final entries and included in 72/136. We cannot infer why those early Final hands are absent from this export from these records alone. `incomplete` describes unusable entry/prefix evidence, not necessarily a corrupted file. No math change.

## Verification

Run the existing Python/adapter/Ruff/TS/Vite tests. The native Qt acceptance harness tests both stage ledgers, signs, zero/non-observation, right-edge alignment, RU/EN and actual packaged Windows scale factors 1/1.25/1.5. The loss fixture changes runout to a king and awards the same pot to UTG; actual result goes negative while known-card EV remains positive. Original archives stay local, and only aggregate comparison results are included. Release and real predecessor update must be verified against exact CI artifact.
