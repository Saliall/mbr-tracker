# Alpha.18 acceptance fixes and corrective patch alpha.18.1

Base: exact published alpha.17 `db9800adf8b50e1e77eca99369740668cde9383e`; branch `dot/alpha18`, no merge.
The initial UI-only candidate changed presentation, release version, regression tooling, and this report. The later authorized patch is documented below. No parser, schema, import, EV, filter, replay or analyzer changes.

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

The first recorded Final hand had eight dealt players in 15 cases, seven in three, and six in two. The existing logic requires a continuous recorded Rush-to-Final prefix and nine valid occupied seats to infer an entry stack. The missing nine-player observation is the exact exclusion reason, not a confirmed missing tournament outcome. 17 of these 20 histories later end at zero stack, 3 have unverified ending; they are still Final entries and included in 72/136. The absence of a nine-player observation is not proof of missing hands; the supplemented evidence and corrected classification are below. `incomplete` describes unusable entry/prefix evidence, not necessarily a corrupted file. No math change.

## Verification

Run the existing Python/adapter/Ruff/TS/Vite tests. The native Qt acceptance harness tests both stage ledgers, signs, zero/non-observation, right-edge alignment, RU/EN and actual packaged Windows scale factors 1/1.25/1.5. The loss fixture changes runout to a king and awards the same pot to UTG; actual result goes negative while known-card EV remains positive. Original archives stay local, and only aggregate comparison results are included. Release and real predecessor update must be verified against exact CI artifact.

## Supplemental acceptance fix — short-handed Final entry (alpha.18.1)

The user clarified that genuine Final starts may have less than nine occupied places. The UI-only alpha.18 had already been published while the supplement arrived; its immutable build remains available (tag `mbr-ui-v0.3.0-alpha.18`, SHA-256 `7b59885c3b69403d91d714056c3db3e506d35d7dbde39b31742bef6edf319aff`, source `ed8c4447ef623557c463829aee6f8d6532c7e6b2`, CI 50671585056, actual network update/rollback 50673569260). The correction uses the patch version 0.3.0-alpha.18.1 so installations of either alpha.17 or the earlier alpha.18 can discover it; no build is overwritten and no roadmap stage is added.

### Evidence and exact change

All 20 previously excluded entries have genuine valid *recorded* rosters: 15 × 8, 3 × 7, 2 × 6; each retains the PokerCraft 9-max header, all occupied seats distinct and positive, parsed participant count agrees with the original raw seat list, and raw seat stack total is 18,000 (as for every original 9-person entry). Hero's first observed Rush hand is Level 1 with 1,000 chips for all 72; matching 18-player tournament summary and valid finish at/below occupied count, monotonic levels and continuous positive stack prefix, including equality of last Rush after-net and first Final start, corroborate each transition. The summary starts 2–8 seconds before the first Rush record for the 20; last Rush to first Final times 50–108 seconds, within the observed 30–149 second range for nine-seat entries. No arbitrary time thresholds or hard-coded pool/count are applied in runtime.

Keep the existing partial-copy, unknown/missing stage, chronology and stack-gap vetoes. Reject conflicting known blind levels, invalid seats/stacks, mismatch of stored participant count with roster, or a verified finish worse than the recorded surviving count. Roster 2–9 allowed; for short legacy rows without Final context, validate against the exact first Final raw history, not later hands; malformed or discrepant roster remains unavailable. Existing nine-seat legacy fallback retained. No exact start marker exists in these histories; a wholly absent zero-net hand could be observationally indistinguishable, so inference remains labelled Probable start, not guaranteed proof. All accepted rows compute chip share from the actual sum of occupied stacks and rank as 1 plus the number of strictly larger stacks. No fixed 9 denominator or chip-pool assumption. No parser/schema/EV/import/filter changes.

### Original control comparison (same archive, detached DB, no migration)

| Metric | UI-only alpha.18 | Corrected alpha.18.1 |
|---|---:|---:|
| Hands | 3527 | 3527 |
| Tournaments | 136 | 136 |
| Final entries / confirmed Rush busts | 72 / 64 | 72 / 64 |
| Final rate | 52.94117647% | 52.94117647% |
| Reconstructed starts / carry sample | 52 / 116 | 72 / 136 |
| Entry chip sum | 117837 | 161854 |
| Mean carry incl. confirmed Rush busts | 1015.83620690 | 1190.10294118 |
| Mean Final starting stack | 2266.09615385 | 2247.97222222 |
| Median Final starting stack | 1960 | 1996.5 |
| Mean Final chip share | 12.58942308% | 12.48873457% |
| Mean rank | 4.34615385 | 4.30555556 |
| Incomplete prefix count | 20 | 0 |

All 72 original first Final raw seat sums independently compared, including entry share and rank, and the sum divided by 136 and 72 respectively. Chip histogram [<500, 500–999, 1000–1499, 1500–1999, 2000–2999, 3000+] = [1,8,9,18,22,14]. No historical source or user identifiers in this repository.

Regression tests include real imported synthetic starts with 6, 7, 8, 9 persons, missing Rush, mismatched stack boundary, missing player row, partial-copy marker, missing context with malformed raw, backwards level, same-raw legacy fallback, and contradictory tournament placement. Red baseline rejected legitimate 6/7/8; all targeted cases pass after correction. Native UI fixture has two short starts and a confirmed Rush bust; expected carry 684, sample 3, mean and median Final stack 1026, 2 starts, zero incomplete, two entries in the 1000–1499 bin. Existing labels/tooltips describe the revised criterion, not new UI features. This is a targeted defect correction, not an independent audit.
