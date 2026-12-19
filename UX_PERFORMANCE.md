# Alpha.4 performance evidence

Measurements are backend-only on a generated, mixed Rush/Final SQLite archive
(50,000 + 50,000 hands, 545,714,176 bytes; SQLite 3.55.0, Linux x86_64).
The synthetic archive was generated in 111.602 s. Nothing here measures a
production database, Windows rendering, or warm capacity of a real machine.

`python -m tools.completion_bench ARCHIVE --repeats 6 --baseline-explorer BASE.py`
was used with `git show dd2e7a4:explorer.py > BASE.py`. Each timed block has
one first call plus five warm samples; paired scopes alternate old/new order.
Median and p95 in milliseconds:

- Overview common query, same scope/response: 811.7 / 862.9 → 787.3 / 902.0.
- Positions, same scope/response: 1107.3 / 1168.8 → 1069.5 / 1255.6.
- Filtered reports, same scope/response: 134.8 / 164.4 → 133.4 / 146.0.
- Alpha.4 four-line Graphs: Rush 762.5 / 827.9; Final 791.1 / 857.9.
- Alpha.4 reduced Player Profile request: 963.8 / 1048.0, 2080 bytes.
- Alpha.4 Stat Detail 471.2 / 528.5; replay 1.3 / 1.6 ms.
- The harness can also contrast full legacy snapshots with projected shell or
  profile responses. Those scopes were already different in alpha.3, so those
  numbers are not attributed to changes in alpha.4.

Comparable results do not establish an overall speed-up; in particular, the
two full reports have a higher observed p95 and should be rechecked at scale
rather than treated as a demonstrated regression from a five-sample tail.
No SQLite indexes or query optimizations were added without measurement.
Global sorting and additional card fields add a new hand-list workload.

To grow the known synthetic workload without creating a second database:
`python -m tools.completion_scale --workdir SYNTHETIC_DIR --size 500000 --profile mixed`.
Then run the same benchmark at that exact cut before extending to 1000000.
Do not use the historic alpha.3 1M benchmarks as alpha.4 observations.

## 500,000 mixed hands
250,000 Rush + 250,000 Final, archived SQLite size 2,815,266,816 bytes.
Adding 400,000 hands to the existing synthetic cut took 470.46 s.
Cloud host exposed 9 CPUs (AMD EPYC 9V74), with Python 3.12 and SQLite
3.55.0; this is not desktop end-to-end rendering latency. The same
archive was used for both revisions. Four repetitions: first plus
three warm samples. Do not treat a three-sample p95 as a stable SLA.

- Overview common query, median/p95: alpha.3 4.50/4.85 s, alpha.4 4.33/4.49 s.
- Positions, median/p95: 6.54/6.63 s → 6.24/6.50 s.
- Filtered reports, median/p95: 735/764 ms → 719/739 ms.
- Graphs alpha.4: Rush 4.14/4.15 s; Final 3.81/3.86 s.
- Final Profile projected API: 4.72/4.73 s; Stat Detail 2.13/2.13 s;
  single replay 0.91/1.05 ms; old-mode review fetch/analysis 64/65 ms.
- Hand list by date 1.30/1.33 s (alpha.3 2.01/2.21 s); additional
  global sorts: Net 1.33/1.37 s, EV 1.36/1.40 s, effective stack
  1.46/1.47 s, position 1.58/1.60 s, with 100 rows per page.
  New date tie ordering and payload (24,195 vs 16,710 bytes, adding
  cards/board/effective stack) differ; independent clock variation and
  SQLite warm-up prevent attributing the result solely to a code change.
- `python -m tools.ux_hand_bench ARCHIVE --repeats 4 --baseline-explorer BASE.py`
  captured the plans. SQLite used the existing player/name and hand-ID
  indexes with primary-key seat counts. Date/stack/position still use
  temporary sort trees. No new indexes on production archives; expensive
  full Positions and Profile requests are primary targets for a future pass.

## 1,000,000 mixed hands
Actual SQLite archive: 5,668,220,928 bytes, 500,000 Rush + 500,000 Final.
Growth from 500,000 took 573.223 s without crossing the
950 MiB disk guard. The same three request shapes ran four alternating
alpha.3/alpha.4 pairs on the same connection: one first-touch call then three
warm samples. Each returned result was exactly equal in every pair.
First-touch measurements are archived and are not directly comparable
with an already warmed request. This is backend Python/SQLite latency,
not a Windows screenshot, WebChannel or full app response.

- Final Graphs, median/p95: 8.93/9.02 s → 9.21/9.34 s.
- Overview (classified graph scope), median/p95: 14.58/14.81 s → 13.99/14.21 s.
- Positions, median/p95: 13.53/13.82 s → 13.40/13.46 s.

No demonstrated overall speed-up at this scale. This workload still relies
on full aggregation for large scopes; the tiny differences on warm samples
are not a reason to change mathematical logic or add risky schema changes.
`python -m tools.ux_scale_pair ARCHIVE BASE.py --expected-count 1000000`
reproduces the same exact-result check and the same measured request shapes.
Raw JSON with timings and query plans: `UX_PERFORMANCE_RAW.json`.
