# Stage III analytical selections: pre-comparison correction 1

The original v1 expectations and their outputs were recorded at 218a83e422670fa74ea3d1a33ddd08d313869fb1. **Do not overwrite or delete them.** Subsequent verification-only commit 2edf864de259665e994a15be278f4ed8c97e7aec did not change v1 outputs. Neither the independent implementer nor QA needed any tracker output to identify this counterexample. Coordinator explicitly suspended comparisons while investigating.

## Independent raw proof
QA rederived per-player exhaustion before uncalled returns. In BR853002190074 starting Hero 468 chips, forced ante 80, BB 388 explicitly all-in, opponent folds, 188 returned. In BR853002390067 starting Hero 37 chips, ante 8, BB 29 explicitly all-in, opponent folds, 9 returned. In each, immediately after BB the Hero has precisely zero chips, even though final matched contributions are smaller. V1 tracked exhaustion on voluntary actions and tested net total paid at hand end, thus failed this case for forced posts. The preregistered interpretation includes exhausted forced posts, so this is a **proven independent oracle bug**, not evidence about the product.

## Correction
rev2/raw.py retains instantaneous exhaustion of a forced poster regardless of later returns. No statistic definition, chip result, money, position, order, EV method, cutoff or corpus changed. rev2/test_sets.py adds a handwritten mirrored-perspective regression; 9 tests pass. Rerun CLI against the same input/checksums; see the independent full v2 artifacts in ../frozen-v2 and ../frozen-ev-v2, preserving v1 siblings unmodified. v2 program code frozen first at 03e49aae00e9b2a84e89a3efb938419a431f82b5.

## Exhaustive impact
Two raw Hero rows changed only allin and hero_allin (the same two IDs above). Exactly 4 of 1,787 membership keys changed: allin:True 3335→3337; allin:False 6665→6663; hero_allin:True 1318→1320; hero_allin:False 8682→8680. Associated means and sums for those slices change from their membership, and their EV aggregate records update accordingly. Player-local own_allin corrected in 299 (hand,player) rows across 296 hands, many cases where the hand-level flag was already correct. No change in other 1,783 membership lists, EV-sensitive 94 selections, chronological EV graphs, profiles aggregates, groups, sessions, finances, tournaments or role-stack results. EXPECTED_DIFF.tsv records every affected player and individual membership exactly. Full outputs and their SHA256 manifests remain authoritative.

    python3 audit3/sets/rev2/run.py --hands <corpus>/hands.txt --summaries <corpus>/summaries --count 10000 --out /tmp/sets-v2
    python3 audit3/sets/rev2/ev_supplement.py /tmp/sets-v2 <math>/hands.jsonl.gz /tmp/sets-ev-v2
    python3 audit3/sets/rev2/verify_golden.py /tmp/sets-v2 /tmp/sets-ev-v2
