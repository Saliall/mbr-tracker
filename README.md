# MBR Rush Tracker

Development alpha: offline, post-session Mystery Battle Royale hand analysis. Direct PokerCraft TXT/ZIP import; no conversion, live HUD, poker client integration or remote hand data.

## Development
Python 3.12+ and a C++17 compiler. Linux: compile with g++ -O3 -std=c++17 -shared -fPIC equity.cpp -o equity.so. Windows (x64 developer prompt): cl /O2 /std:c++17 /LD equity.cpp /Fe:equity.dll. Run python -m unittest -v test_core; start python app.py.

The SQLite database lives outside the application. Do not commit any private hand histories or databases. Only synthetic tests are included.

## Alpha scope
- Native parser, original IDs and raw actions, strict chip accounting, incremental imports.
- Hero statistics and opportunity counts; effective stack filter is min(starting stack, largest opponent starting stack), not pair-specific.
- Exact known-card board enumeration with pot layers; adjusted EV is a preliminary model, not decision EV.
- 5-max Rush only; other table sizes are stored but excluded from Rush reports.
- Validation on a private reference sample: 2319 Rush hands, +26568 chips, 22.6289 BB/100. EV 14.9236 BB/100 vs H2N 15.4: discrepancy is open. Do not treat alpha statistics as fully validated.
- No ICM, bounty EV, range analysis, or real-time advice.

## Quality checks and profiling

Development-only dependencies do not ship with the EXE:
```sh
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m ruff check --select E9,F tests tools
python -m pytest --benchmark-disable
python -m pytest --benchmark-only --benchmark-json=benchmark.json
python tools/profile_import.py private/PokerCraft_hands.zip
```

Compile native equity first as described above. The profiler imports into a
fresh temporary disk database and reports aggregate counts, stats and cumulative
timings; `--output private/import.prof` optionally saves a local profile.
Synthetic benchmarks cover parsing, exact preflop EV and 300-hand in-memory
SQLite import; compare runs on equivalent hardware. GitHub Actions checks
correctness and attaches synthetic benchmark JSON before EXE packaging.
See [AGENTS.md](AGENTS.md) for development rules and
[REGRESSION.md](REGRESSION.md) for H2N3 reference results and open discrepancies.

## What's new in alpha.2

- Faster exact equity: rank-mask lookups and shared board state. No sampling
  or change to the set of enumerated cards.
- VPIP/PFR use preflop action opportunities; BB walks and other no-action
  hands are excluded. WTSD still includes preflop all-in runouts; the new
  WTSD postflop row only includes hands with a postflop action.
- Fully adjusted pots use actual integer awards to avoid odd-chip residuals.
  Multiway lock interpretation and the H2N3 EV discrepancy remain open.
- Existing Rush hands are recalculated once after updating. Wait until
  recalculation finishes; no need to import the files again. Raw histories
  and net chip results are retained. The updater keeps a pre-update DB backup.

## Alpha.2.1 candidate
- Integrates independent audit patches 01, 03 and 04 with exceptions for real PokerCraft forced blind folds, short calls and ante returns. Exact preflop suit-symmetry enumeration; no Monte Carlo. Strict alternative EV lock policy (02) intentionally remains out of production pending hand-level H2N comparison.
- Static update manifest avoids GitHub REST API rate limits. Alpha.2 users affected by 403 must install this version manually once; existing database stays outside the EXE. The stored analysis is recalculated atomically. Retain the previous executable and database backup.
