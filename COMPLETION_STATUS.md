# Completion acceptance ledger

Unless explicitly stated, tests used synthetic databases, Windows GitHub
runners or Linux offscreen Qt, not a manually operated Windows installation.

1. **Progress protection:** Integration and isolated work refs begin at
   the verified alpha.2 SHA or the later recovery checkpoint. Protected
   refs, PRs and old artifacts were not modified. The forward-only
   `last-confirmed` ref distinguishes a checked binary from a newer journal.
2. **Baseline / architecture:** Alpha.2 reproduced via the existing full
   gate (214 pytest, adapter, Ruff, tsc, Vite and both Chromium scripts).
   No app-wide rewrite or new schema/index on originals.
3. **Storage:** Existing ZIP isolation, import rollback and dedup retained.
   New separate-name verified restore of retained hardlinks; tests cover
   corrupt source, duplicate name, process death after unlink and after
   publishing restore, cross-process instance lock and reopen, genuine
   SQLITE_FULL under a page quota, legacy archive rules, base switches and
   locked catalogue. Raw user datasets and physical disk filling/power cuts
   excluded. A detached file may remain after a forced restore crash; no
   automatic file deletion or promotion takes place.
4. **Native Qt soak:** Linux with real Qt, actual WebEngine subprocesses,
   QWebChannel and React. 115, 1,059, 8,427 and 10,108 visual actions after narrow
   lease contention fixes; child and parent RSS, counts, timings and
   expected cancellations recorded. The smoke packaged on Windows is a
   different shorter scenario. Not a proof that there are no leaks.
5. **Optimization:** Same mixed 100k archive for A/B. Shell avoids unused
   legacy aggregates; narrow Player Profile keeps hits/opportunities and
   weighted rates; scopes precede the stats aggregate. Stat Detail
   alternate join was slower and not shipped. Positions, Overview and
   Stats Explorer integer counts and scope preserved.
6. **Scale:** Actual mixed 100k, 500k and 1,000,000 snapshots and a
   12k multiway-heavy control. Query/JSON and import timings measured,
   with UI/queue/transport separately on small real Qt canaries. At 1M
   Positions, Profile and Graphs are still multi-second; this is not
   a claim of fast interactive Windows rendering on a million hands.
   Reproduction: `python -m tools.completion_scale --workdir /dedicated/bench --size 1000000`;
   then `python -m tools.completion_bench /dedicated/bench/scale.sqlite3 --repeats 3`.
7. **Math:** Four-seat archive short-call/split/odd-chip oracle; independent
   24 ICM orders, simultaneous bounty attribution and range blockers;
   no future data or inferred PokerOK defaults. Partial modeled money and
   sampling uncertainty remain separate from any strategic claim.
8. **Decision Review:** Persistent derived SQLite, keyset work, stable
   archive/revision/settings identity, safe cancellation/crash restart and
   global paged rank; unscored and unsupported marked. Proven on synthetic
   100k, not a real archive. See tests and measured separate candidate and
   explicit modeled scopes. No disabling the legacy scan path.
9. **Diagnostics:** bounded local logs and explicit JSON export; no telemetry
   and no raw private input. Redaction and logger failure tests included.
10. **Windows and final regression:** Recovery checkpoint has verified
    Windows artifact and real Qt smoke from Unicode path, separate cwd, and
    PATH excluding Python. Final validated SHA also checked cancellation; Windows
    without Python installed, network-disabled clean machine and manual GUI
    are not claimed. Neither previous packages nor legacy updater changed.
