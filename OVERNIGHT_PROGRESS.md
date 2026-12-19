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
