# Synthetic benchmark results · overnight alpha

Linux x86-64, Python 3.12.16, SQLite 3.55.0, g++ 14.2 C++17 -O3, 9 logical CPUs; ~9.7 GiB RAM.

Deterministic 98% blind walks / 2% Final HU river all-ins. SQLite WAL, one process, growing store, 5k-hand TXT chunks. Import timings exclude generation and checkpoint; they are for the delta only. First query uses a new connection, second repeats on the same connection. No OS-cache flush; these are not cold-start claims. Peak RSS belongs to this Python benchmark process and excludes UI/OS cache. No equivalent timing on Windows or real histories.

| Hands | New hands | Import delta s | Open s | DB bytes | Peak RSS KiB |
|---:|---:|---:|---:|---:|---:|
| 50,000 | 50,000 | 38.645 | 0.0007 | 178,683,904 | 38,964 |
| 100,000 | 50,000 | 38.227 | 0.0003 | 358,481,920 | 38,964 |

## 50,000 hands

| Backend operation | First s | Repeat s |
|---|---:|---:|
| rush_stats | 0.1726 | 0.16 |
| scoped_filter | 0.0059 | 0.0014 |
| graphs_breakdown | 0.4273 | 0.4159 |
| profile_final | 0.0388 | 0.0399 |
| stat_detail_final | 0.0103 | 0.0092 |
| replay | 0.0016 | 0.0007 |
| review_100 | 0.0515 | 0.0497 |
| review_scored | 0.0732 | 0.0713 |

## 100,000 hands

| Backend operation | First s | Repeat s |
|---|---:|---:|
| rush_stats | 0.3315 | 0.3408 |
| scoped_filter | 0.0053 | 0.0063 |
| graphs_breakdown | 0.9256 | 0.8764 |
| profile_final | 0.0888 | 0.0802 |
| stat_detail_final | 0.0192 | 0.0181 |
| replay | 0.001 | 0.0006 |
| review_100 | 0.075 | 0.0582 |
| review_scored | 0.0735 | 0.0728 |

This snapshot contains completed checkpoints only. Full-size targets without a completed row are not measurements. Reproduce with `python -m tools.overnight_bench` after building the existing native evaluator. The main observed cost is archive import and the largest measured read is the classified graph. No speculative indexes or schema changes were added.

Alpha.3 mixed 100k/500k measurements and the profiling runbook now live in
PERFORMANCE_COMPARISON.md; the old mostly-walk observations remain historical
and are not used to extrapolate mixed-profile results.
