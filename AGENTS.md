# MBR Rush Tracker development rules

## Scope and priorities
- Offline analysis after a session only. No live HUD, poker-client integration,
  cloud calculations or external LLMs. Direct PokerCraft TXT/ZIP, not PokerStars.
- Current product: Rush (5-max); retain Final and unknown hands separately.
  The converter is a separate project. Flopzilla-style, ICM and bounty engines
  are separate/future work. Anonymous population statistics are experimental
  and deferred.
- Small, testable updates. Correctness first, then import speed measured on
  comparable workloads, then UI. Do not invent benchmark/test results.
- Python 3.12, standard library + SQLite; C++17 native exact equity library;
  Tkinter Windows EXE via existing GitHub Actions / releases / updater.

## Mathematical invariants
- Preserve original hand ID, raw text, order of actions, chip amounts and stage.
  Never silently discard parse errors or conflicting duplicate IDs.
- Respect antes, blinds, stacks, returns, side pots, short all-ins, unknown
  cards, fast folds and variable table sizes. Validate chip conservation.
- Stats store `hits` and `opps` separately. Define legal opportunities explicitly;
  do not infer them from action frequency or assume all hands are opportunities.
- BB/100 = 100 * sum(net_i / bb_i) / N; not total chips / average blind.
  EV BB/100 similarly uses per-hand adjusted net; report unresolved coverage.
- Known-card all-in EV is not alternative-decision EV based on ranges.
  Document incomplete equity coverage and policy for unresolved hands.
- H2N3 is a comparison baseline, not mathematical ground truth. See REGRESSION.md.
  Investigate differences with minimal reproductions and independent math.
  Do not simply tune code to match an aggregate.

## Development and verification
- Read relevant implementation and tests before changes. Add synthetic regression
  cases for bugs, including denominators and chip/pot conservation.
- Install dev dependencies: `python -m pip install -r requirements-dev.txt`.
- Compile native equity per README.md. Run `python -m ruff check .`,
  `python -m ruff check --select E9,F tests tools`, and
  `python -m pytest --benchmark-disable` for correctness.
- For performance, run `python -m pytest --benchmark-only`; compare the same
  machine, compiler, DB mode and workload. Use `tools/profile_import.py` on
  local reference data. Do not impose noisy CI wall-time thresholds initially.
- Public repo: never commit PokerCraft exports, personal identifiers, private
  archives, SQLite databases or raw profiler input. Use synthetic fixtures only.
- Update REGRESSION.md with verified observations, commit/version, methodology
  and open discrepancies when changing import, EV or statistics.
- Keep existing Windows packaging/updater compatibility; bump the version only
  for a deliberate user-facing release. Confirm CI success separately from local
  tests; never claim an EXE was tested on Windows unless actually tested.
