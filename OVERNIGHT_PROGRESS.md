# Overnight development · 0.3.0-alpha.1

Protected baseline: `928788cca74dfb981a6b202fedd6c40319509553` (PR #5).
Only `dot/overnight-development` is writable. No changes to the beta artifact,
legacy updater or release manifest. Synthetic tests only; no private hands.

## 0 · Inventory
Reviewed repository rules, baseline, regression, decision-state and Final
contracts, math specification/sources/rules, desktop/React transport and existing
oracle, differential, property, benchmark and adapter suites. Core and SQLite
already cover Rush/Final and known-card EV. Replay shows an archive, not modeled
alternatives. Decision State provides validated prefix snapshots. The reference
ICM/settlement code is reusable; the existing proportional future-KO model and
FGS are not calibrated PokerOK decision models. Archived hands do not confirm a
complete roster or site terms. Don't use known-card EV or the actual hand suffix
to pick a range. Don't attach the Arena draft branch.

Baseline: Python 3.12.16; C++17 native library compiled; 177 pytest cases and six
adapter unittests passed; Ruff, TypeScript and Vite passed. Chromium baseline run
uses the real desktop handler and synthetic SQLite archives.

## 1 · ICM and bounty profile
Reuses Decision State, exact ICM and terminal side-pot settlement. Final-only
prefix inspection and opt-in roster validation are wired from the replay.
GGPoker EU public tables were checked as a dated snapshot (not historical terms
or PokerOK). PokerOK public help did not confirm a probability table. A custom
USD profile validates full normalized probability mass; no automatic estimate
or room substitution. Split KO shares and total prize conservation tested.
Odd-chip priority is not guessed; future value remains off by default.

## 2 · Range Engine
169 classes, 1,326 combinations; specific overrides, weights, blockers,
live and weighted counts, local named saves and editable text import/export.
Exact small weighted enumeration; collision-free Monte Carlo via whole-deal
rejection, seed, samples and sampling error. C++ evaluate7 reused. Numeric UI
is heads-up; multi-opponent equity engine tested on synthetic boards. Qt
calculation worker is bounded and cancellable; it releases the DB before compute.

## 3 · Final fold/call
Counterfactual branch support only when Hero faces a sole remaining opponent
already all-in, so neither branch requires guessed later actions. Other folded
seats can contribute dead money to valid pots. Fold settlement and uncalled
returns are resolved independently; showdown shares come from the entered
range, never the exposed opponent cards. Supports a separate sensitivity range,
explicit odd-chip/Future assumptions, and chip EV, ICM, immediate and total USD
columns. Scope is bound to the active archive ID. No push/shove trees or GTO.

## 4 · Stat audit
Reviewed the existing Hero hits/opportunities in the parser and Final adapter;
did not change formulas or reanalyze existing databases. Added auditable
recorded postflop action counts, factor and action share in Player Profile.
Definitions, sample units and withheld metrics are in STAT_DEFINITIONS.md.
Steal/resteal, fold-to-4bet and later cbet contexts are not approximated.

## 5 · Stat Detail
169-class Hero matrix through Stats Explorer in Positions and Player Profile.
Same stored hits/opportunities and filters; only cards explicitly dealt to
Hero enter the matrix. Unknown and showdown-only cards contribute to coverage
denominators only. A 12-entry per-view cache is reset across archive revisions;
request-key guard, pin, Esc close, 300 ms tooltip, 0% distinct from no sample.

## 6 · Decision Review
Page through 100 filtered Final hands at a time; candidates are only supported
terminal fold/call prefixes, with actual recorded choice stored separately.
No score without explicitly confirmed, user-supplied batch assumptions.
At most 20 scored per page; sorting is within the scanned page. UI progress,
cancellation, four-result cache on the current filter/archive revision, and
direct jumps to the exact replay moment. Research records include score and
its model inputs; no persistent database table or cross-client cache.

## 7 · Graphs and performance harness
Graph breakdown uses stored WTSD and only conclusive fold/no-contest evidence.
Uncertain cases have a separate line; both chip and BB identities tested;
legends, zoom windows and hover remain compatible with shared filters.
Synthetic scalable generator and timings are in tools/overnight_bench.py and
BENCHMARK_RESULTS.md. No schema/index change or premature optimization.

## 8 · Integration and regression
Added end-to-end synthetic Windows-UI-equivalent browser scenarios in both
desktop resolutions: archive switching with the same BR ID, source/timing,
stack controls, real profile JSON, ICM, 100%-equity calling case, Stat Detail
pin/Esc, scored/unscored review, and exact River replay jump. Preserved the
beta smoke tests. Native Windows interactive install/launch is not implied.
See MATH_VALIDATION.md and MANUAL_TEST_PLAN.md.

## 9 · Candidate build
Version 0.3.0-alpha.1 is limited to this overnight branch. CI packages
MBRTrackerUI.exe plus SHA256, includes the EU rule JSON and runs the packaged
executable in a no-GUI self-test against the native DLL and rules. The
dashboard/legacy Windows GUI is not manually certified. Final PR targets the
protected beta branch without merging or changing the old artifact.
