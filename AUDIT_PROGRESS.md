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
