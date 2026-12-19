# MBR Tracker UI (alpha.2.1 integration)

A second, optional desktop client. It does not replace `app.py`: the Tk client stays
the packaged release target and the only program that self-updates. This UI reuses the
unchanged parser (`core.py`), storage and statistics (`store.py`), native equity
(`equity.cpp` / `ev.py`) and the release manifest lookup (`updater.py`). No engine,
parser, SQL or EV semantics are modified by this directory.

Layout: `desktop.py` (PySide6 host), `src/` (React UI compiled to a single local
`dist/index.html`), `test_adapter.py` (adapter checks), `screens.cjs` (browser smoke
test), `package.json` / `vite.config.ts` / `tsconfig.json` / `index.html` (build).

## Build and run

Requirements: Python 3.12 x64, Node.js 22, npm, a C++17 compiler. Network is needed to
install dependencies, not to analyse hands.

```sh
npm ci
npm run build          # emits dist/index.html (single file, inlined font/CSS/JS)
# native equity, from the repository root
#   Windows (x64 tools prompt): cl /nologo /O2 /std:c++17 /LD equity.cpp /Fe:equity.dll
#   Linux: g++ -O3 -std=c++17 -shared -fPIC equity.cpp -o equity.so
python -m pip install PySide6==6.12.1
python -m unittest -v test_adapter
python desktop.py
```

`desktop.py` opens a local window on `dist/index.html#desktop`. There is no HTTP server,
open port or remote asset. The database is the existing `store.db_path()` location.
Back it up before first use, and close the previous client before importing.

Packaging (optional, additive; the release job is untouched):

```sh
python -m pip install pyinstaller==6.11.1
python -m PyInstaller --noconfirm --clean --onefile --windowed --name MBRTrackerUI \
  --add-binary "equity.dll;." --add-data "dist/index.html;." desktop.py
```

CI: the `ui` job in `.github/workflows/windows.yml` builds the bundle, runs the adapter
tests and uploads `MBRTrackerUI.exe` as an artifact. It never publishes a release and
never touches `MBRTracker.exe`, `update.json` or updater asset names.

## Commands over Qt WebChannel

The UI calls `tracker.send(JSON.stringify([id, command, payload]))`; results return on
the `result` signal as `[id, value, error]`, progress events on `progress`. Commands:
`status` (totals, buy-ins, path, pending schema migration), `report` (aggregates,
graph, latest 1,000 hands), `import` (paths are chosen by the native dialog, never by
JS), `replay` (original archive, ordered seats and timeline frames for one hand in any
stored stage), `check` (informational
release lookup; this build never calls `updater.install`). One worker executes commands
sequentially; each uses its own `store.connect()` and closes it.

Import runs `store.import_paths`, which recalculates first and reports per-file errors
without aborting the batch. alpha.2.1 raises `ANALYSIS_VERSION`; when the stored schema
is older, `store.rebuild_analysis` runs once on the worker thread and progress is shown
in the UI. Original histories, IDs and chip results are preserved, and reports stay
unavailable until it finishes.

## Display rules

- Frequencies are `hits / opps`; no opportunities renders as an em dash.
- BB/100 and EV BB/100 come from `store.report`; never total chips divided by an average blind.
- The cumulative chart is the engine's sampled `store.graph` output; the range selector
  restricts the visible span and does not recompute KPI cards.
- Known-card all-in EV is preliminary and is not alternative-decision EV. Unresolved
  counts are shown, never substituted.
- Final Tables shows totals by position across all Final hands. Decision Analysis is unavailable; no ICM, bounty EV, range
  analysis or live advice is simulated.
- The browser preview (`npm run dev`, or opening `dist/index.html`) uses synthetic data
  marked as demo and cannot import hands. Only the Qt host talks to SQLite.
- Open a Rush hand from **Hands**, or enter the original BR hand ID in
  **Replayer → Archived hand ID** (including a stored Final hand). Use the four
  step controls, action log or slider to seek, and Chips/BB to change all amounts.
- `hand_replay.py` projects the Decision State Engine's archived actions and
  checks pre-action snapshots when the engine can validate them. Hands accepted
  by the import parser without strict decision snapshots are marked recorded-only.
  The pot is the amount still on the table; collection and any recorded rake
  reduce it. A seat's bet is the street contribution (no ante). Cards appear
  only at the recorded street; show cards are disclosed at the settled frame,
  never retroactively. Nothing runs against a live client.
- Browser demo summaries aren't recorded hands, so they don't get fake action
  timelines. With Playwright and its Chromium installed, run
  `node scripts/replay-smoke.cjs` after building to exercise the UI against
  synthetic archive fixtures produced by the real Python adapter. The test
  substitutes only the Qt transport.

## Databases
Both Windows clients share one active database and allow one running instance.
Main references the original tracker.sqlite3. Close older clients and external
writers first. Use trusted local files. Backup saves one verified SQLite snapshot
to a new filename. Restore makes a separate managed copy. Open registers the
original file in place, so switching to it may upgrade it. Back it up first.
Remove unregisters external files and permanently deletes managed files after
name confirmation. Main and the active database are protected.

Select the destination before copying from the active database. Sources retain
their hands. Whole tournaments include all hands available in the source.
Individual copies mark affected tournaments incomplete for transition analytics.
Copy the whole tournament from a complete source to reconcile. Conflicting
stored results abort the copy. Existing version migrations are separate.

## Desktop workspaces

Rush / Final and the applied hand filters are shared across analytical tabs;
draft filter edits are kept separately until Apply. Graphs uses the existing
filtered Explorer query for either stage and either display unit. Positions
uses backend totals and the existing events/opportunities counts; unavailable
totals stay blank rather than being estimated from the visible rows. Its Stats
Explorer still opens a matching hand list. Player Profile keeps the original
stat matrices and event/opportunity drill-down.

Tournaments and Rush → Final are cross-stage, using period and buy-in only.
The latter reports known-outcome final rate and probable-start coverage
separately. Both Rush and Final hands open in the graphical Replayer. The
archive ID still opens the raw history where it did before; use the adjacent
Replay action for the table view. The complete timeline is offline only.

Switching or renaming the active database invalidates archive views without
reloading the app. The applied filters, draft filters and chosen game stage
remain, while result pages and any selected hand reload from the new archive.

Run `node screens.cjs` after the production build and native equity compile
(Playwright/Chromium installed; Python test dependencies available). It exercises
the built app through the real desktop command handler and temporary SQLite at
1366×768 and 1920×1080, replacing the Qt transport and native file chooser only.
All captures use synthetic archive fixtures, not a customer's database. Use
`UI_SCREENSHOTS` to choose a screenshot directory.
