# MBR Tracker Desktop 0.3.0-alpha.2 — Engineering hardening candidate

Based strictly on PR #6 alpha.1 at `7b21304aa9b43accb8ab4ccda7cdee86c1da8f54`.
In the new [draft PR #7](https://github.com/Saliall/mbr-tracker/pull/7),
with separately preserved data-safety, queue, math, Graphs and packaging
snapshots. No official release, schema migration or legacy updater change.

- See HARDENING_PROGRESS.md for continuation and confirmed checkpoints.
- See STABILITY_RESULTS.md, MATH_VALIDATION.md and PERFORMANCE_COMPARISON.md
  for results and evidence boundaries; Windows results are linked from
  WINDOWS_VALIDATION.md and PR checks.
- KNOWN_LIMITATIONS.md and HARDENING_BACKLOG.md distinguish deferred work
  from implemented safeguards. Decision Review still intentionally pages.
- Production archives and a human-operated Windows GUI were not used.

---

# MBR Tracker Desktop 0.2.0-beta.1

Beta candidate for review. Base: `integration/prototype` at `ec790c9`. This
branch does not change the SQLite schema, the core parser, native equity or the
formulas used by statistics or Decision State. The legacy Tk client, its release
manifest and its updater remain on the existing track.

## Branch and pull request inventory

| Development | State when this candidate was started |
| --- | --- |
| [PR #1](https://github.com/Saliall/mbr-tracker/pull/1) / `audit-alpha2-1` | Historical alpha audit and updater work; its branch is an ancestor of integration. |
| [PR #2](https://github.com/Saliall/mbr-tracker/pull/2) / `integration/prototype` | Open into main; already the candidate's base. Contains Final analysis, database manager, profile and coverage, Decision State and mathematical reference tests. |
| [PR #3](https://github.com/Saliall/mbr-tracker/pull/3) / `dot/hand-replayer` | Open separately at `e974346`; included in this branch with merge ancestry. |
| [PR #4](https://github.com/Saliall/mbr-tracker/pull/4) / `dot/ui-rework` | Open separately at `8d91a0c`; included in this branch with its commits. |
| `arena/analytics-draft` | Separate reference branch at `2f8f3dc`; contains draft explorer/transition modules from a different base. Not loaded or merged. |
| Reported `qwen/ui-rework` experiment | No such remote branch or PR was present in the inspected repository. No code pulled from a session archive. |

## Included and ready for beta testing

- Offline PokerCraft TXT/ZIP import, duplicate records checked by ID/digest,
  Rush/Final reporting with coverage, and original raw hand histories.
- Database Manager: create/open/restore/backup/switch and copy selected hands
  or tournaments under the existing protections. Use the existing backup
  before first use with a production archive.
- Horizontal navigation, a shared stage and filters, large graphs, sortable
  positions with totals, Stats Explorer, Player Profile, Tournaments and
  Rush → Final coverage views. Cross-stage tournament reports use period
  and buy-in only.
- Archived graphical replay on 2–9 seats: direct links from the Rush and
  Final hand lists, tournament lists and drill-downs. Steps, street reveals,
  current pot, stacks, returns, recorded collections and chips/BB. Missing
  cards remain unknown; shown cards are presented at the settled frame.
- Active archive switch, rename, successful import, refresh, applied filters
  and stage changes invalidate the affected views. The application preserves
  the stage and filter edits when switching archives but clears the selected hand
  and re-reads the newly active database. No migration of old databases is added.
- Windows Actions: the candidate UI is packaged in `MBRTrackerUI-beta-windows`.
  It contains one `MBRTrackerUI.exe` and its SHA-256 file. This is a PR artifact,
  not a new release, and does not replace the legacy Tk app or its updater.

## Existing limits / deliberately unfinished

- Hand-history quality limits what can be reconstructed. If strict Decision
  State snapshots are unavailable for an otherwise importable hand, replay
  shows recorded actions only and labels that mode. It is not a live HUD or
  an optimizer. The UI does not accept or guess unsupported archives.
- Known-card all-in EV is not decision EV. Partial/unresolved coverage remains
  visible; unrecorded stats are not computed. Final qualification rate uses
  known outcomes, and first-seen stacks need not be opening stacks; probable
  starts report their own sample and coverage.
- Reference ICM/Mystery mathematics and the Decision State module remain
  separate from production decision advice. Decision Analysis is still
  explicitly unavailable. No range solver, bounty model, live workflow or
  automatic beta updater was introduced.
- Browser checks exercise the production bundle through the real Python
  desktop handler and two temporary SQLite archives at 1366×768 and
  1920×1080; native Qt transport/chooser are substituted for this test only.
  Windows packaging is verified by CI separately from manually launching
  the EXE on a Windows machine.

## Reproduce the checks

Compile native equity as described in README. Install Python dev dependencies,
run Ruff and `python -m unittest -v test_adapter`, then
`python -m pytest --benchmark-disable`. Run `npm ci`,
`npm run typecheck` and `npm run build`. With Playwright and Chromium
installed, execute `node screens.cjs` and `node scripts/replay-smoke.cjs`
from the repository root. Set `UI_SCREENSHOTS` for screenshots. Fixtures are
synthetic; no private hands, customer SQLite, or raw profiles are committed.

## 0.3.0-alpha.1 · overnight branch (supersedes beta feature status)

The beta above remains unchanged. This branch adds the read-only Final
Decision Workbench and terminal fold/call model using explicit opponent ranges
and explicit complete-roster/rules assumptions. It adds a weighted 169-class
range editor, scoped Hero Stat Detail, recorded-aggression diagnostics,
Decision Review with a bounded 100-hand page and 20 scored decisions per page,
and Showdown/Non-showdown/Unclassified graph components. The alpha Windows
candidate is a separate CI artifact with an EXE checksum; no release or merge.

The prior note that Decision Analysis is unavailable applies to beta, not to
this bounded alpha laboratory. No automatic PokerOK profile, calibrated future
bounty, multiway money EV, response tree, or GTO solver. The existing
ICM/settlement math is reused rather than being presented as a verified
real-world predictor. Reported loss is relative to an assumed range, not a
finding that the player made a mistake. Review assumes user-selected inputs,
does not persist across desktop sessions, and does not search beyond the
currently scanned pages by itself.

References: [progress](OVERNIGHT_PROGRESS.md), [math verification](MATH_VALIDATION.md),
[performance](BENCHMARK_RESULTS.md), [stat definitions](STAT_DEFINITIONS.md),
[manual test sequence](MANUAL_TEST_PLAN.md).

## 0.3.0-alpha.3 hardening completion
See COMPLETION_STATUS.md and the advancing verified checkpoint in
HARDENING_PROGRESS.md. Databases can recover a retained copy without
overwriting, full archive Review can resume checkpointed work, and local
diagnostics are opt-in export only. Existing updater and release remain unchanged.
