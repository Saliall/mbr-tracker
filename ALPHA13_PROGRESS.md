# Alpha.13 — import investigation and checkpoints
Base alpha.12: 54ecb511f4dcaec67399d7d7e800eed6f84e3b64, PR #17. Do not change main/legacy updater, schema or maths. Use private original archive only locally.
- Baseline cProfile on 10,000 mixed hands, Linux (instrumented): 30.77s overall, parse 15.75s cumulative, SQLite executemany 5.72s, connection transaction exit 3.14s, execute 1.42s, EV 1.17s. Prioritize a bounded ordered parallel parser with one SQLite writer and small durable batches, rather than weakening synchronous or WAL. Actual 50,003-hand synthetic archive and 3,527 originals paired with the baseline separately.

- Implemented bounded ordered parse workers, savepoint-protected 64-hand commits, committed-count progress and cancellation. The desktop import remains on its original worker; pinned query-only WAL snapshots allow navigation and safe reads in parallel without catalog mutations. The new strip is nonmodal and reports real counts with no invented total.
