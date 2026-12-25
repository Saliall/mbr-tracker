# Independent critical referee (Stage III)

From a checkout with the published synthetic and independent artifacts materialized:

```sh
python -m unittest discover -s audit3/qa -v
python audit3/qa/validate.py --hands corpus/hands.txt --summaries corpus/summaries --witness corpus-witness/off_camera.txt.gz --masked corpus-witness/masked_export_witness.tsv --expected 10000 --out validation.json
python audit3/qa/spot_math.py --hands corpus/hands.txt --out qa-ev.json
python audit3/qa/crosscheck.py --corpus corpus --math audit3/math/frozen --stats audit3/stats/expected --sets audit3/sets/frozen-v2 --spots qa-ev.json --out crosscheck.json
python audit3/qa/spot_sets.py --hands corpus/hands.txt --sets audit3/sets/frozen-v2/selections.jsonl.gz --out qa-sets.json
python audit3/qa/spot_series.py --hands corpus/hands.txt --sets audit3/sets/frozen-v2 --out qa-series.json
```

All validation/spot processes use stdlib only. The separate physical witness option is **never** passed into expectation builders. To regenerate fresh source inputs: `python audit3/generator/build.py --seed 8675309 --count 10000 --out /tmp/your-run/corpus`. Use a new directory. Use an unpacked raw directory rather than the entire checkout for --summaries.

* `PREREGISTER.md`: rules prior to first corpus.
* `full4-validation.json`: raw 10,000 + 33,681 witnesses/612 summaries/143 masked holdings. Natural unshown and intentionally redacted showdown holdings are not interchangeable. The search for a witness proves physical existence, not recoverability or a hidden equity value.
* `ORACLE_REVIEW.md`, `full4-crosscheck.json`: 494,873 independent judgments across sampled exact equity and broad stats/financial/base sets. Original problematic QA sample preserved separately in `full4-math-spots.json`; corrected classifier in `full4-math-spots-v2.json`.
* `full4-sets-spot.json`, `full4-series-spot.json`: untouched initial extra QA findings on V1. `sets_counterexample_blind_refund.txt` gives the two visible BB-all-in walks missed in filters. After proof, V2 independently passed in `full4-sets-spot-v2.json` and `full4-series-spot-v2.json`: 1,424 memberships/order; 47,311 player rows (7 fields each); 40,000 chronological graph points; all sessions under both threshold conventions. 299 changed own_allin entries across 296 hands correspond to actual exhaustion, not a balance measured after refunds. Event truth does not imply a contested all-in pot or enough information for adjusted EV.
* `alternate-42424.json`: independently validated 250 synthetic hands on a different seed as a fast smoke run. This and the primary repeated-seed run are not the application comparison.
* `mutate_compare.py`: run **only** on an independently frozen real product capture. You need --compare audit3/compare --actual <capture directory> --math audit3/math/frozen --stats audit3/stats/expected --out mutations.json. Perturbations live only in a temporary directory, not in immutable baseline records. A mutant kills only when a designated discrepancy family appears on controls previously in full agreement, not merely when an already-red pipeline stays red.
* A non-green result or truncated/sparse evidence is a reason to investigate, not to change the expected result without proof. Raw terms/definitions and unverified domains in ORACLE_REVIEW.md.
