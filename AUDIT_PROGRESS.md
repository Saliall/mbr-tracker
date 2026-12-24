# AUDIT_PROGRESS — Commercial audit

- Baseline: UIUX.2, release `mbr-ui-v0.3.0-beta.1-uiux.2`, exact commit `c8a84b72e12cf5b5ae8e3be547e4583052aeff12`. Verified branch and tag match. Stable and UIUX branches are not modified.
- Master task: [AUDIT_TASK.md](AUDIT_TASK.md), verbatim user task. Integration branch `dot/commercial-audit`; no merge.
- Assigned model for all six: GPT-6.2 Astra, ultra. Separate branch per auditor below. Checkpoint findings, synthetic evidence, tests and patches directly in each branch. No raw real archives, player IDs, DBs or private data in Git; report only aggregates/hashes and reproducible commands.
- Initial state: not yet audited against this baseline. Baseline CI does not establish commercial readiness.
- Coordinator: inventory/integration, independent triage, cross-review, specification, PDF, Windows build and acceptance.
| # | area | branch | status |
|---|---|---|---|
| 1 | Poker semantics | dot/audit-poker | Pending |
| 2 | Math/oracle | dot/audit-math | Pending |
| 3 | Filters/IDs | dot/audit-filters | Pending |
| 4 | UX/replay workflows | dot/audit-ux | Pending |
| 5 | Data/stress | dot/audit-data | Pending |
| 6 | Independent acceptance | dot/audit-qa | Pending |

## Resume
Read master and this file; inspect six branches and each `audit/<role>/` report/test sources. Start from latest saved commits. Do not recalculate already verified checks without reason. Coordinate shared-file modifications before integration; pending findings remain explicitly unresolved. No public raw data.

## Checkpoint 2026-12-24 (independent first round)
All six exact Astra 6.2 Ultra were launched. Separate inventories already checkpointed remotely:
- poker: f521774 — domain definitions and sources.
- math: 93aa63eabd02607c1516c4f3abf5c7ad360e9490 — independent oracle plan/registry.
- filters: dbe8b729570618a1701677585739446951df05dc — filter inventory.
- ux: 6ac7aa64 — 18 native workflow scenarios.
- data: cbf1786d39b8 — input/storage registry.
- qa: 2ed4d853f0803541152c248837ae347aadd8f02a — independent critical registry.
Coordinator inventory: [STAT_REGISTER.tsv](audit/STAT_REGISTER.tsv) has 57 distinct UI stat keys matching the 57 observed in the small baseline DB. This is coverage discovery, NOT mathematical verification. [FEATURE_REGISTER.tsv](audit/FEATURE_REGISTER.tsv) enumerates 273 source-surface/filter/option rows, pending evidence. Some rows intentionally represent families rather than finite Cartesian products.
Baseline test environment: Linux Python 3.12.16, Qt/PySide6 6.12.1, SQLite from Python, dev pytest 9.2.0, Node 24, native compiled g++ -O3 -std=c++17 -shared -fPIC equity.cpp. Small original archive imported 3,527 hands (2,320 Rush + 1,207 Final) without errors; large original SHA256 946aa6e1b803a9d8be5e342e7d50642637ca3d244e60fc7ba90a3a7ce6f68825, import running. Data never committed. Commands to reproduce: `python -m pip install -r requirements-dev.txt PySide6`, `npm ci && npm run build`, native compile above. Import using existing local authorized originals: `store.import_paths(c, paths, batch_size=2000)` in isolated LOCALAPPDATA, close DB. Use hashes/aggregate results only.
Shared ownership locked: data: store._reclassify_unknown/migrate_real_integrity/_import_paths; math: store.report/explorer.profile_projection & summary; filters: explorer.scope/page/filter routing; poker: core/pro_stats/cbet/decision_state; UX: src/**. Others coordinate before modifying shared functions. First reports remain independent until cross-review.

## Checkpoint: first reproducible findings (20:45 UTC)
- Large baseline imported 104,937 hands (69,449 Rush, 35,488 Final), zero import errors; 163.39s local elapsed, not a performance benchmark. No raw inputs in Git.
- Coordinator independent cross-surface transport: small private archive, all 57 stat keys × two stages = 114 stat-stage scopes; independent raw dealt-card labelling, ledger-sourced expected counts/IDs, 1,317 assertions and 1,726 pages, zero mismatches; [script](audit/coordinator/check_ledger_paths.py), [baseline evidence](audit/coordinator/BASELINE_LEDGER_PATHS.json). This verifies transport/canonical order, NOT semantic correctness of stored hits/opportunities. Mutation checks running.
- #1 raw independent oracle over 104,937 source hands: 76 per-hand discrepancies in direct Fold to CBet responses (75 flop including 21 false hits and 75 excess opportunities, one turn extra opportunity; Rush 66/Final 10). Targeted correction and additive ledger migration in progress.
- #2 math branch aa9113214513766398280c836a7cbd369f4784c4: empty sample rates null rather than false zero, selective river-only unknown-hole EV coverage; targeted RED→GREEN 37 assertions inc. regression neighbours; needs integrated migration hook from #5.
- #3 filters branch 57d07e95632e9888767d1fde1c064fc2984c3dda: confirmed invalid EV gap list inclusions and returned forced ante interpreted as voluntary action; six RED controls before, 38 targeted tests after. Exact real selection oracle continuing.
- #4 UX branch 0739ae1f: confirmed hidden local action when street cleared, impossible interval looks empty, ambiguous cold-call and first raise labels; fixes pending. Exact raw-derived synthetic and real cohort tests underway.
- #5 data: three failing staged versus monolithic import controls, inferred short Rush stage can remain stale after contradictory later evidence; correction/migration underway.
- #6 independent QA 9c79b855: 3,527 source IDs match, 30 raw-derived VPIP/PFR/WTSD/W$SD/WWSF hit/missed/opp sets and 10 matrices/profiles (one ambiguous stage excluded explicitly). Independently reproduced false zero on no-data API. More raw/mutation testing underway.
No claim of commercial clearance; restrictions of room operator, licensing and actual professional pilot separate.

## Checkpoint: 20:49 UTC
- Controlled matrix-bucket defect and count-preserving page ID substitution both detected by coordinator gate (see `audit/coordinator/MUTANT_*.json`).
- Legacy Leak Tracker frozen baseline lacks original membership; preserve historical goal, flag incompatible instead of comparing it with corrected scope/ledger. New semantic epoch `commercial-audit-v8`. RED reproduced previously compatible result; GREEN 6/6 leak tests incl. new regression.
- Poker: after isolated correction, 971 candidate real hands, 412 all-seat changed, 76 Hero discrepancies corrected; 0 remaining independent raw-oracle mismatches for 57 Hero frequencies. Repair idempotent and source/financial data invariant by SQL EXCEPT. Integration of shared migrations remains pending.
- Math: independent standalone exact enumerator verified 1,382 real closed HU adjusted hands, 82,953,112 equally probable boards; maximum stored EV difference 9.1e-13 chips. This is not exhaustive multiway/side-pot validation.
- UX: seven native cases passed including actual 3,527 hands; confirmed another hidden local/global conflicting position filter, corrected alongside hidden street filter and interval validation. Replay preserves exact cohort and cursor; cross-review ongoing.
- Filters: small real source exact membership oracle 269/269 predicates and sort/page chains, no missing/extra. Large archive verification ongoing.

## Integrated candidate and independent acceptance
- Six original branches integrated, all reports and cross-review files preserved under audit/{poker,math,filters,ux,data,qa}. Frozen production runtime 1723ddbc6559d142636164797b19d0a4775b4d65, tree 2efbd9b466f2e05e17ba575d70979c96b66012b7 (remote equivalent candidate dd47043f35e6ae79609df2dc7e1bba9459425951). Later test/doc commits do not modify product runtime.
- 57/57 observed Hero ledger keys independently checked, 76 real hands incorrect before → 0 after. 412 affected hands counting all seats. Actual regression on old display: 16/100 required flop hands after hidden street switch → 100/100. One real forced-ante pseudo-limp fixed; synthetic fallback delta and missing EV status corrections. Stage late evidence, duplicate CRLF/LF, structurally impossible new headers fixed; legacy already damaged header screen remains a limitation. See six reports for exact coverage.
- On integrated private migrated small DB coordinator gate repeated 114 stat-stage scopes, 1317 assertions and 1726 pages, 0 mismatches (not an independent ledger oracle by itself). [Final JSON](audit/coordinator/FINAL_LEDGER_PATHS.json).
- QA independent final runtime: 82 targeted tests, separate Qt build in RU/EN, attached data invariants on 3527 and 104937, raw oracle confirmed all 57 pairs no remaining differences, final report audit/qa/FINAL.md. No raw personal data in Git.
- Full first integrated run 518 passed +16 subtests. Final first full run detected 2 old synthetic fixtures declaring 2-max while seating 5 players; new import deliberately rejects that invalid input. Kept all original assertions; substituted physically legitimate isolated 2-max unknown fixture with distinct tournament, preserving intended unknown-stage separation. Directed 5/5 after correction. Full final rerun and Windows CI pending.
- Permanent specification [ANALYTICS_SPEC.md](ANALYTICS_SPEC.md); stat register all 57; feature register 273 itemized: 100 directed checked, 2 sampled only, 171 partial (not individually independently exhaustive). A checked status does not mean every combination or operator supported. Actual professional player acceptance, unsupported historical formats and operator permission remain open.
- Linux final tree with all existing assertions retained: `python -m pytest --benchmark-disable -q` 527 passed +16 subtests, 60.16 s; UI typecheck, 14 Node tests, native build passed. Stable RC 74d82b2953e30e168c3fd6d940fa5d5fc1e69d3d and original UIUX.2 c8a84b72 unchanged by verified remote refs. Windows CI first attempt 51665355546 confirmed precisely the two invalid synthetic fixture failures (524 passed, 1 POSIX symlink skip); corrected fixture run 51665544813 in progress. Original accepted analytical runtime unchanged.

## Итог — техническая экспериментальная сборка (21:03 UTC)
- Windows CI 51665544813 success (UI + Release). 526 passed, 1 skipped POSIX symlink, 16 subtests, Node14; bundled EXE native package and Qt smoke, profile interaction and replay list passed. Original product runtime unchanged after independent QA, only valid test fixture and documents added. Exact release target 1a10367ddeb0caa709aa6d6268c4ff0a0e9120bc. Release job SHA256 check OK before upload.
- [Release and EXE](https://github.com/Saliall/mbr-tracker/releases/tag/mbr-ui-v0.3.0-beta.1-audit.1) • [CI](https://github.com/Saliall/mbr-tracker/actions/runs/51665544813); evidence artifact 17801655731, reserve Windows artifact 17799594297. Exact remote tag verified. Stable RC/UIUX.2 unchanged.
- Single consolidated Russian PDF source: audit/coordinator/REPORT_SUMMARY.md, render_report.py; six full substantive reports and cross-review appended. Reproduce `python audit/coordinator/render_report.py . /tmp/MBR_Tracker_Audit.pdf audit/coordinator/REPORT_SUMMARY.md`. Full real user/paid commercial acceptance remains unconfirmed. See 171 partial and 2 sampled-only registry rows, scope and model limits; no claim of blanket correctness. No original archives or IDs uploaded.
- Direct Release EXE downloaded again 226,390,726 bytes; SHA256 matched separately downloaded published checksum `7c6acb05c44073fda4abcf82e68d54414d0228a3c40b92b73b8824def8d47880`. 
