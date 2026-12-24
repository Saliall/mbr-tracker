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
