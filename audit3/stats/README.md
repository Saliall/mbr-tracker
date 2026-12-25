# Independent Stage III poker stats (offline synthetic only)

Python 3.11+, standard library only. From this directory:

    python -m unittest -v test_stats
    python verify_stats.py ../generator/corpus/hands.txt /tmp/audit3-stats --expect-hands 10000
    python consistency.py ../generator/corpus/hands.txt

No production modules, no database, no network and no generator metadata are read. Only input is the plain text history. Outputs are sorted deterministically within each hand, integer chips, exact integer numerators/denominators; gzip timestamp fixed to zero. The primary metric keys equal the 57 names in the names-only inventory. If a key has no opportunities across the corpus it is listed in the manifest, not replaced with a made-up percentage.

- `hand_player.csv.gz`: hand_id (verbatim BR…), raw player, metric, hits, opportunities. Sparse relation: within independently confirmed dealt hands, no row = 0 hits / 0 opportunities. Not a 0% observation; if a player did not play the hand, the relationship does not exist. Repeated decisions of the same kind can contribute more than one trial in a hand. Additional names prefixed `alt:` are explicitly non-primary variants, not post-comparison replacements. Do not silently substitute definitions.
- `dimensions.csv.gz`: canonical player-hand universe, natural seat role, identified stage from table descriptor (Rush 5-max, Final 9-max), bank-independent starting/effective stacks, time and nominal entry. HU button stored as SB. Five-handed first-in seat is HJ (also called UTG). Four-handed pre-button seat is CO. Table naming variants must be mapped explicitly. Effective is min(own, largest opponent starting stack), not necessarily the actual actor faced. Fractions use exact chips divided by BB. Holding is end-of-hand knowledge, **not** known at an earlier decision.
- `decisions.csv.gz`: exact price gap, actual cost versus stack, live and active counts, pre-decision pot, action, street, relative position in natural seat order of players with chips. Position among active is not necessarily a final position after future folds. Prior aggressor can be empty in a checked-through street.
- `totals.csv.gz`: global Hero and pooled opponent summaries by stage, position, depth, stage×depth×position, BB, nominal buy-in, table size, holding, plus overall totals per actor name. Pooling is sum(hits)/sum(opportunities); counts do not give each hand or opponent the same weight. Effective depth keys represent **exclusive** upper bounds, e.g. '10' = [8,10) BB. `NA` denominator 0 is not 0%. All-player pool can be formed by summing Hero and others; unknown opponent holdings never imputed. Additional dimensions/intersections are joined via (hand_id, player). Study-specifically no cash winnings implied by chips awarded to a hand.
- `manifest.json`: hashes of raw input and complete uncompressed-by-Git binary files, counts and unobserved metrics.

`consistency.py` checks price legality, calls, checks, under-minimum raises, folded awards, exact decomposition of cover buckets and CBet responses, and subset invariants; not an exhaustive independent cards/financial audit.

See PREREG.md and metric_contract.md for sources, applicability and ambiguous professional definitions. This is a finite verification corpus, not evidence that conventional definitions are unique.
