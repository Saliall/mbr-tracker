# Stage III comparison lane (tracker side only)

Independent authors never use this code, SQL, database, app or archived data to create expectations. `feature-names.tsv` and `stat-names.tsv` alone can be shared before freeze. No tracker history/actual output is included here before the gate. Audit branches only. No live play.

## Reproduction on a fresh checkout

1. Restore the exact freeze commits listed by the coordinator. Verify the input and implementation hash manifests. Reconstruct the frozen synthetic histories and summaries according to the generator README. No witness files, old fixtures, customer archives, or SQLite database as input. Raw `.txt` files or a ZIP of only the canonical native files, as specified by the gate.
2. Build the unaltered candidate (`g++ -O3 -std=c++17 -shared -fPIC equity.cpp -o equity.so` on Linux, `npm ci && npm run build`, PySide6==6.12.1). On Windows compile the shipped native DLL as in README.md; do not substitute a fallback for equity.
3. Coordinator issues the gate: JSON object `status: AUTHORIZED`, `commits` keyed `generator,stats,math,sets,qa`, `files` relative to a frozen directory with all original SHA-256 values, `native_inputs` listing canonical import paths individually. Gate checks the hashed bytes before importing. Treat an unissued gate as CLOSED. The JSON is process evidence, not a digital signature.
4. From repository root, fresh output per run:

```sh
C=audit3/compare
python $C/capture.py --root "$FROZEN" --gate "$GATE" --product "$PRODUCT" --out "$ACTUAL"
python $C/diff.py --stats "$STATS/hand_player.csv.gz" --math "$MATH/hands.jsonl.gz" --actual "$ACTUAL" --out "$OUT/primary"
python $C/selection_diff.py --root "$FROZEN" --gate "$GATE" --product "$PRODUCT" --actual "$ACTUAL" --selections "$SETS/selections.jsonl.gz" --out "$OUT/sets"
python $C/selection_diff.py --root "$FROZEN" --gate "$GATE" --product "$PRODUCT" --actual "$ACTUAL" --selections "$EVSETS/selections.jsonl.gz" --out "$OUT/evsets"
python $C/decision_capture.py --root "$FROZEN" --gate "$GATE" --product "$PRODUCT" --actual "$ACTUAL" --stats "$STATS" --out "$OUT/decisions"
QT_QPA_PLATFORM=offscreen QTWEBENGINE_DISABLE_SANDBOX=1 python $C/qt_capture.py --root "$FROZEN" --gate "$GATE" --product "$PRODUCT" --actual "$ACTUAL" --language ru --out "$OUT/qt-ru.json"
python $C/surface_diff.py --sets "$SETS" --math "$MATH" --stats "$STATS" --actual "$ACTUAL" --qt "$OUT/qt-ru.json" --out "$OUT/surfaces"
python -m unittest discover -s $C
```

Import uses `desktop.run('import', …)` (same store path as interactive Qt after file selection, no bespoke SQL import); capture stores the transport, persisted facts and all counts separately. Fresh isolated LOCALAPPDATA, writes only to new output directories. Do not commit the temporary database. Do not overwrite pre-fix data. To investigate a discrepancy, retain the exact ID plus original and corrected values; classify definitions, model, input, product, or presentation independently. Numeric comparison uses discrete exact counts and per-hand 1e-8 chips absolute / 1e-12 relative, aggregate <=1e-7 absolute apart from actual display rounding. None is not zero. Product fallback+status is preserved, not compared as a covered EV. Canonical and alternative EV estimands must be reported separately. An absent stat with no opportunity is 0/0, not a measured zero percent. Equal aggregate stats do not substitute for matching hand/player rows. Finite tests cannot establish universal correctness.

Full-ID capture widens the LIMIT only; native control queries separately walk actual paged UI backend unmodified. `--shards N --shard i` partitions queries by fixed declaration order. The Qt capture drives the packaged local UI, reads actual DOM text, follows native pagination and opens the first real row in both stages. This is separate from backend bridge and internal comparisons. Comparison scripts return nonzero for recorded differences, and these exits do not mean the underlying cause has been established. Unsupported predicates are listed; do not report them as tested UI features.

## Restoring published evidence

From a checkout with the published part files: `python audit3/compare/restore_series.py --repo-dir audit3/compare --series release --out /new/path`. An earlier result is addressed by `baseline`, `candidate1`, or `candidate2`. This reconstructs records, **not SQLite or an importable HH archive**. The command verifies SHA-256 for each part, whole archive, extracted file and inherited file; it never runs the tracker. Use the generator archive to recreate the native database.

Use `run_checks.sh PRODUCT FROZEN ACTUAL OUT PYTHON_WITH_QT GATE` after capture to run all nine original comparison lanes. `transport.py` is a secondary native-record-to-bridge/Qt check (not the independently frozen EV). `band_union.py` adds per-BB native composite requests with calibrated delta sign without silently changing the primary queries. `filter_controls.py` distinguishes research-event all-in vs settled-stack history and validates native EV ranking including its explicit fallback. Optional `qt_capture.py --semantic-help-only --language ru|en` reads the real Qt WebEngine article titles and opens history filter help. Run the two locale probes sequentially after closing the main Qt full-pagination probe; the desktop program enforces single instance per database location. New output directories only.
