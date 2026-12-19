# Stability evidence · isolated synthetic archives
Source: 0.3.0-alpha.1, PR #6. Tests in test_hardening_storage.py and existing
test_database_manager.py/test_adapter.py. No private histories or files.

| Scenario | Reproduction / assertion |
|---|---|
| Invalid UTF-8 ZIP entry between valid hands | Red on alpha.1 (later valid hand omitted). Both valid entries now commit; bad entry is reported. |
| Unsupported-only TXT / truncated BR record | Red for silently empty unknown TXT; now both reported. |
| SQLite FULL | Injected actual SQLite error class/code during the second write; prefix committed, second rolled back, third not attempted. No real full filesystem. |
| Forced child exit mid import | Real child process `os._exit` after dependent writes but before commit; integrity/foreign keys OK, retry imports exactly the missing hands. |
| Roll back managed removal | Red on alpha.1 (registered file gone). Restore the original usable file from a same-directory hardlink on ordinary rollback. |
| Child dies after unlink | Real child exit before catalogue commit; registry remains, byte-for-byte safety link remains valid; UI refuses to open missing original and points to recovery. |
| Existing regressions | Hot WAL backup excludes uncommitted changes, restore, schema version, missing active file, bad SQLite, duplicate conflicts, file permission injection, lock and analysis rechecks. |

If interrupted while removing an owned database, the recovery entry is
`.mbr-retained-<original filename>` next to original; don't delete it before
copying/validating. Copy it under a separate SQLite filename, use Open, verify
history/counts, then switch. Keep the original retained file until recovery is
verified. Filesystems without same-volume hardlinks reject managed removal
before unlink. Linux child-exit tests are not physical power-cut or Windows
filesystem durability tests. No automatic overwrite or new schema.

## Background worker load
Baseline code submitted normal operations to a single unbounded executor;
the existing analysis executor was separately bounded. Integration now
admits at most 12 normal and 2 analysis jobs including running work. A
superseded read can be removed before starting or cooperatively cancelled
during SQLite/Monte Carlo; mutations cannot be cancelled by request ID.
Window close is rejected while explicit mutations remain in flight.
In-progress migration preparation is never interrupted by SQLite's progress
handler; the shutdown wait may therefore still include migration work.

`python -m tools.hardening_soak --operations N` exercises a burst of 14
requests into one full lane: 100, 1,000 and 10,000 attempts. At 10,000:
8,572 admitted and finished (7,857 completed normally, 715 cancelled);
1,428 rejected before starting; no unfinished operations; maximum depth
12. Linux p50/p95 wait 0.977/2.083 ms, SQL execution 0.170/0.226 ms.
One worker and four descriptors during observation, with the original thread
and descriptor counts restored at exit. End RSS was ~23 MiB vs ~20 MiB
before setup; the harness retains timing samples, so this is not evidence
of leak freedom. Workload is deliberately capped synthetic SQLite reads,
not GUI, import, native package or measured real archive latency.

## Archive service soak
`python -m tools.hardening_archive_soak --rounds 675` ran 10,068 operations
after shorter 29/155/1,496-operation checkpoints. It uses the real desktop
backend with two disposable SQLite archives holding different Hero cards
under the same BR ID. Every pass validates active replay and raw data,
rejects decision data from the old active database, checks graph filters,
player action stats, detailed opportunities, review, seeded range handling
and integrity. Every tenth pass additionally re-imports, checks duplicate
counts, backs up/restores/removes a synthetic archive, and cancels Review.
Final counts and foreign keys stayed valid. Qualified Linux measurements:
replay median/p95 1.04/1.38 ms *on tiny synthetic archives*, one thread
and four descriptors at start and finish, RSS ~30.5→32.1 MB. This harness
runs backend requests serially and stores timing samples; it is not a
claim of no leaks nor a measurement of live Qt/WebEngine memory.

An additional scheduler regression cancels a real in-progress, seeded
50,000-deal Monte Carlo task at its next cancellation checkpoint and then
runs a follow-up job on the same worker. The 10k worker burst test separately
covers backpressure, pending requests and drain of writes.

## Completion: retained archive recovery
Database Manager discovers retained snapshots in its own managed directory,
including orphaned tokens. The full integrity and foreign-key gate runs while
making a detached copy. Registered source entry and active database are
unchanged; successful recovery does not remove the retained link. Verified:
interrupted remove and restore in separate child processes, duplicate label
rejection, corrupt retained bytes left intact, symlink rejection on POSIX,
second-process instance lock and reopen after release. Interrupted restore
after file publication can leave a valid but unregistered detached snapshot;
the source stays available and retry creates another unique file. No
automatic cleanup scans remove database files.

## Completion: genuine Qt soak found two lease races
In native Qt/WebEngine plus React, overlap between prefix reads, review,
switching and duplicate import reproduced otherwise-valid requests failing
because the short catalogue writer lease was occupied. A new desktop-only
bounded 350 ms SQLite busy wait happens before acquisition. No mutation is
retried after it starts. Tk/catalogue defaults and the actual instance lock
remain unchanged. Regression tests release a short lease and verify both
import and review continue; a long-held lease still rejects without writing.
`python -m tools.native_qt_soak --rounds 50 --output result.json` uses real
Qt, WebEngine, QWebChannel, React and disposable archives (PySide6 and
psutil required). The smoke and 50-round runs passed; larger results follow
in the final measured checkpoint. Queue and worker times are separate from
end-to-end DOM-ready timings.

## Completion: recorded native soak
- 5 rounds / 115 DOM actions, 2.64 s; 50 / 1,059, 23.00 s; 400 / 8,427,
  179.82 s. The large trace recorded 100 analysis cancellations,
  100 stale report cancellations and 23 stale replay cancellations, with
  zero unexpected errors, Python unhandled exceptions, JS errors or hangs.
- Large trace process-tree summed RSS (shared pages may be counted twice):
  ~352 MiB at start, ~604 midway, ~593 at end, 616 MiB max. Process split
  at finish: ~285 MiB main and ~308 MiB children. Threads main/children
  41/11 → 42/19; descriptors 41/67 → 45/79. Pattern shows warmup and no
  sustained increase in the last half of this 180 s run, not proof of no leak.
- Interactive Graphs DOM-ready median/p95 111.2/120.4 ms on tiny archives;
  explore job queue p95 0.38 ms and backend p95 2.58 ms. DOM-ready includes
  app debounce, transport, backend and rendering; it is not rendering in isolation.

Final combined review round-trip found one additional stale-view defect:
after editing decision assumptions, a completed bulk table could remain
visible with its old scores. The bulk UI now resets/cancels its view by
filter, observed action, range, profile and roster confirmation key;
stored historical checkpoints remain available through explicit resume.
The Chromium regression first failed against the old bundle, then passed.

### 10k combined Qt verification
480 rounds executed 10,108 real DOM actions in 216.82 s on Linux offscreen
Qt. There were 120 analysis cancellations, 145 stale report cancellations
and 31 stale replay cancellations, with no unexpected backend/JS/Python
errors or hangs. Sampled queue peaks: two normal, one analysis.
Explore queue/backend median 0.091/1.60 ms (p95 0.627/2.98); JSON encode
median/p95 0.023/0.138 ms; Qt delivery plus JS parse 1/5 ms, measured
with same-process host/renderer wall timestamps (ms resolution). Graphs
click-to-DOM-ready 111.5/119.4 ms including debounce; no isolated browser
paint measurement. Actual databases in this GUI trace were tiny canaries.
Separately, 24 cooperative in-flight cancellation trials at the next
Monte Carlo checkpoint showed median 0.053 ms / p95 2.974 ms from cancel
to worker callback; this isolates queue and engine, not Qt.

Summed process-tree RSS was 354 MiB initially, 585 midway and 636 at
finish, with 638 MiB peak. Main/children RSS at finish 315/322 MiB;
threads reached 41/18 and descriptor totals 46/79 from 42/67. The rise
does not establish or exclude a leak; the offscreen software renderer
and the bounded timing sampler are part of the observed processes. A
separate idle/allocator experiment is documented in the final evidence.

### Idle/allocator follow-up (opt-in harness, Linux only)
The separate 200-round run completed 4,212 DOM actions with no errors and
then idled for 30 seconds. Summed process-tree RSS fell from 613.6 MiB to
507.0 MiB before intervention, and to 504.4 MiB after Python GC and a
glibc allocator trim. Main USS was roughly 171.5 MiB before and after idle;
children USS fell from 145.1 to 107.5 MiB. Threads and descriptors were
unchanged across the idle samples. There was reclaimable memory; the
experiment neither identifies every growing allocation nor rules out a
long-term leak. The trim is not a production workaround.
Reproduce with `tools.native_qt_soak --rounds 200 --idle-seconds 30 --probe-trim`
plus the usual venv/display arguments.
