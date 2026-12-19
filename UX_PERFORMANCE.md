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
