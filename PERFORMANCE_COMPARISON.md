# Engineering hardening: measured Graphs latency

## Fixture and method
Linux x86_64, Python 3.12.16, SQLite 3.55.0, GCC 14.2, 9 logical CPUs.
`python -m tools.hardening_bench --workdir /empty/path --size 100000 --profile mixed`.
Mixed builds half Rush and half Final. Seven deterministic profiles include
simple, Rush, Final, all-in-heavy, multiway-heavy, postflop-heavy and mixed.
Fixtures include no-contest, showdown, multiple streets, split, side pots,
short call, dead money, and multiple blind/buy-in/date/roster settings.
All templates are parsed and chip conservation checked by tests. These are
validation scenarios, not a population survey or a random deal generator.

One fresh archive per size, chunks of 2,000, WAL checkpoint before reads.
Identical SQLite file, filters, and connection per A/B comparison. Nine
repeats with alternating relative order, one unreported warmup for query
plan/result equivalence, then first measured call and 8 warm calls used
for median/percentile. No OS page-cache flush. Timings are backend only;
the separate JSON measure does not include Qt transport or rendering.
Threads/FD/RSS for the scheduler soak are in STABILITY_RESULTS.md.

## Data on the mixed profile
- 10,000 rows: import 4.13 s, DB 53.1 MB. Graphs median / p95 in ms:
  Rush 106 / 107 → 47 / 48; Final 155 / 171 → 49 / 64.
- 50,000 rows: import 22.86 s, DB 271.2 MB. Rush 655 / 754 → 320 / 373;
  Final 862 / 901 → 313 / 340.
- 100,000 rows: import 45.08 s, DB 545.7 MB. Rush 1,413 / 1,472 → 692 / 745;
  Final 1,944 / 2,153 → 709 / 829. Database connection open alone: 0.26 ms;
  not app startup. At 100k: scoped Final 115 ms median, Profile 529 ms,
  Stat Detail 391 ms, replay 0.88 ms, Review 100 hands unscored 53.9 ms.
- The 100k reduced Graphs JSON was ~92.5 KB Rush and ~61.6 KB Final (compact
  UTF-8 bytes). Savings are from one skipped stats join/aggregate, not transport.
- 500k and 1M mixed archives, real user histories, and frontend latency
  percentiles were not measured in this source session.

`EXPLAIN QUERY PLAN` shows the unused aggregate joins stats/players and
creates temporary trees for GROUP BY and ORDER BY. Graphs now requests
the same points, breakdown, totals, units, positions and filters without
computing the unrelated hit/opportunity matrix. Overview, Positions and
Stats Explorer still use the full response. The chart path adds no schema
migration, no result cache, and no new window/ordering semantics. Tested
old and new payloads for equality of all chart data, including
Showdown + Non-showdown + Unclassified = Net at every retained point.

## Range Engine
`python -m tools.hardening_range_timing`: fixed seed 787, nominal 3,000
samples; standalone backend calculation, not UI. Median / p95:
HU preflop Monte Carlo 20.6 / 22.0 ms; HU flop exact (14,850 deals)
47.4 / 66.7 ms; HU turn exact (484 deals) 2.06 / 2.10 ms; multiway flop
Monte Carlo 22.8 / 23.0 ms. Profiling flags sampling and tally loops;
one evaluate7 call with a reused ctypes array was ~0.31 μs, versus ~1.42 μs
with fresh marshalling (C++ + ctypes + Python loop, not FFI alone). The
sampled workloads did not justify changing the native evaluator.

## Completion: narrow desktop report and profile
The previous 100k alpha.2 report profiled at 3.62 s under cProfile, 2.27 s
inside a Final aggregation the modern workspace never read, and 0.86 s in
an unused legacy Rush summary/stats calculation. The startup workspace
now opts into the same bounded history list and active archive metadata
only. Compatibility callers still get the full report. Player Profile
requests only the same filtered h/opportunities and weighted totals
without a sorted plot, and the remaining stats joins start at scoped hands.
No alternate definitions, schema/index migration, or analysis cache.
The observed scope-first join was slower for Stat Detail; left it alone.
Reproduce backend/JSON timings: `python -m tools.completion_bench ARCHIVE`.

## Completion: resumable Decision Review workload
On the mixed 100,000 archive (50,000 Final), unscored discovery processed
50,000 hands and saved 37,500 supported decision candidates in 29.84 s,
with 0 parse rejections. An explicitly synthetic rules/range run on the
2.50 buy-in scope processed and scored 8,334/8,334 candidates in 14.57 s.
These are different workloads; the faster narrower run is not evidence
that scoring is cheaper per hand. Both runs include revision scan,
independent parsing, storage writes and the final durable checkpoint.
Only archived decision prefixes were analyzed, and score uncertainty
remains local to the stated partial model.

## Completion: actual A/B and scale checkpoints
100k mixed (50,000 Rush + 50,000 Final), same file, alternating A/B, five
samples per implementation; first excluded from median/p95. Linux backend:
- Desktop shell 2,889.89 / 2,999.38 ms → 148.15 / 158.67 ms,
  JSON 244,169 → 204,390 bytes. This is not launch/display time.
- Stage Overview 1,100.72 / 1,120.30 → 725.13 / 772.48 ms.
- Positions 1,461.25 / 1,593.52 → 1,115.44 / 1,286.07 ms.
- Player Profile 1,645.91 / 1,732.59 → 932.23 / 971.73 ms;
  payload 48,238 → 2,080 bytes. This is the profile's aggregation/summary,
  not the optional aggression panel (measured separately).
- Stat Detail measured 394 / 418 ms; the tested scope-first form was slower
  and was not integrated.

Exact 500k mixed (250k + 250k), 2,815,266,816 bytes. Connection open
0.17 ms; shell 779 / 810 ms, Overview 4,437 / 4,515 ms, Positions
6,296 / 6,422 ms, filtered explorer 765 / 795 ms, Graphs Rush 4,522 /
4,568 ms, Final 4,413 / 4,445 ms, Profile 5,371 / 5,403 ms, aggression
2,797 / 2,837 ms, Stat Detail 2,118 / 2,127 ms, replay 0.928 / 0.969 ms,
sampled Decision Review page 54.48 / 55.05 ms. Three repeats, first
reported separately by the script; p95 here is a low-sample estimate.
Mixed archive generation used the standard importer. An overlapping
synthetic generator was retired and the sequential resume verified
the exact 500,000 total; the last 76,497 hands took 91.84 s,
generator peak RSS 34,212 KiB. No claim of one clean total import time for
all 500k. Windows backend times were not measured under this workload.

### Scale and heavy-profile checkpoints
- Initial exact 100k mixed ingestion reached that milestone in 120.51 s
  (generator plus standard importer and periodic checkpoint; no hardware
  comparison to alpha.2). The reproducible code is in tools/completion_scale.py.
- Exact 1,000,000 mixed (500,000 Rush + 500,000 Final) is now committed and
  checkpointed. SQLite file: 5,668,220,928 bytes. The separately measured
  500,000→1,000,000 pass took 596.96 s (generator plus importer and
  checkpoint); generator peak RSS 34,236 KiB. No extrapolation. Snapshot
  opening alone 0.216 ms; feature query profiling is a distinct step.
- Multiway-heavy 12,000: median/p95 Final graph 94.9/104.3 ms,
  Profile 133.6/147.8 ms, Stat Detail 65.8/70.6 ms. Small-fixture
  timings aren't a baseline for million-hand responsiveness.

### Completed exact million-hand query profile
Linux, 500,000 Rush + 500,000 Final, 5,668,220,928 bytes. Three repetitions
against the same read transaction, with the first excluded from the warm
summary; only two warm observations make p95 descriptive. Median / p95:
- Workspace shell 1.491 / 1.493 s, Overview 8.119 / 8.133 s,
  Positions 12.176 / 12.236 s; filtered Stats Explorer 1.678 / 1.687 s.
- Graphs Rush 8.743 / 8.921 s; Final 8.644 / 8.733 s; Player Profile
  9.950 / 10.081 s; optional aggression 5.160 / 5.223 s;
  Stat Detail 3.982 / 4.012 s.
- Replay 0.919 / 0.958 ms; 100-archive legacy Decision Review batch
  63.98 / 67.91 ms (not a full scan). The full bulk Review is separately
  measured at 100k as above.
- First timed Overview call was 51.71 s. The OS caches were not explicitly
  flushed; do not treat it as a guaranteed cold-start benchmark.
- Bench process peak RSS 31,512 KiB, excluding OS file cache, Qt and other
  processes. Representative JSON serialization medians: shell 1.86 ms,
  Graphs Rush 2.19 ms, Positions 1.33 ms. The real Qt bridge delivery and
  DOM figures are in STABILITY_RESULTS.md and were on small fixture DBs.
