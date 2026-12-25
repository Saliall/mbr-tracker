# Stage III deterministic corpus

**Verified scope:** 10,000 unique Hero-perspective hands in 612 fully completed fictional Mystery Battle Royale tournaments. No real hands, private player data, product parser/calculations or earlier audit oracle were used. A separate set of 33,681 off-camera hands is evidence for starting/ending stacks and player finishes, **not input for the product or its expected analytics**. The actor handles Sim01–Sim17 repeat intentionally for long-run profiles; they are invented. The hand-history syntax was supplied as a sanitized structural example.

## Retrieve the actual bytes
From this directory (Linux/macOS with sha256sum or equivalent):
```sh
(cd frozen && sha256sum -c PARTS.sha256 && cat input.tar.xz.part* > input.tar.xz && cat witness.tar.xz.part* > witness.tar.xz && sha256sum -c ARCHIVES.sha256)
tar -xJf frozen/input.tar.xz
tar -xJf frozen/witness.tar.xz
sha256sum -c corpus-witness/SHA256SUMS
```
Only import **corpus/hands.txt** and **corpus/summaries/*.txt**. Unknown-card controls must remain unknown for analytics. A standard import directory containing only these files is already assembled inside input.tar.xz. Never mix the QA-only off-camera fixture, hidden-card witness, preregistration examples or invalid regression fixture with the 10k. Input archive contains 612 individually identifiable tournament summaries.

## Generate again
```sh
python3 test_game.py
python3 build.py --seed 8675309 --count 10000 --out /tmp/isolated/corpus
(cd /tmp/isolated && sha256sum -c corpus-witness/SHA256SUMS)
python3 build.py --seed 55001 --count 11000 --out /tmp/second/corpus
```
Output directory must be empty. Python standard library only. Retained game state/serialized records consume memory proportional to count; this is a fixture factory, not a production-volume streaming service. Exact deterministic binary gzip reproduction is platform/version-sensitive; use the stored byte archives and SHA-256 for canonical files. Within the same interpreter the seed is deterministic.

## What is actually constructed
Each entrant starts with 1,000 chips. A no-limit event forward-simulates posts, folds/checks, calls, legal bets, short all-ins, reopening, returned uncalled increments and unequal ante corrections. Every pot's eligible set is derived from contributions net of all returns; identical-eligibility layers are combined before odd-chip distribution clockwise from the button. Seven-card rank determines wins, with no board lookup from the product. Reroll simultaneous busts on exactly equal starting stacks: tied-place/bubble payout policy is **not covered**. Eighteen players survive or bust on sampled rotating 2–5-handed Rush tables; when exactly nine remain they sit at one persistent nine-seat final and play down to one winner. The blinds rotate using a forward-moving BB. No rescaling, stacks introduced at final, prize rebuy or omitted final eliminations. Every invisible hand is separately retained, and challenger QA can replay all 18,000 chips. 14 candidate tournaments were skipped solely to fit an exact integral count of Hero hands without cutting a tournament.

Twenty construction families mix regular play and directed four-bets, squeezes, limp-reraises, delayed aggression, check-raises, flop/turn/river jams, successive side pots and forced board-royal splits. A family is an **intention**, not an assertion that the event happened: short stacks, price and legal order can preclude the intended line. Per-hand provenance.tsv separates family and observed tags. Masked records are valid underlying deals exported with incomplete hole-card disclosure. They do not describe illegal mucking in an all-in showdown. Physical cards only in masked_export_witness.tsv; never use them for expected product EV.

Every event has 5 candidate entry limits ($0.25/$1/$3/$10/$25, one per tournament); 8% fee, whole-cent paid entries/prizes, tournament rank prize 4×/3×/2× nominal entry to the top three. Positional amount is distinct from total returned including bounties. The $0.25 entry displays fractional-cent component allocation, not fractional-cent cash paid. Mystery prizes are selected from a bounded subset of the public tier table; no claim to statistical jackpot frequencies or exact portfolio economics. Summaries give only Hero's total credited amount; individual opponent bounties aren't recoverable from them. Tournament start/hand times are synthetic; gaps at 1,799 / 1,800 / 1,801 seconds and simultaneous play across tournaments stress sorting and session boundaries. No $ cash flowed.

Source for high-level rules: [GG official game structure, fee, paytable and special cases](https://legal.ggpoker.com/poker-games/mystery-battle-royale/), [GG official Mystery Battle Royale FAQ](https://help.ggpoker.com/article/Mystery-Battle-Royale---Frequently-Asked-Questions). Synthetic blind schedule, moving-button convention, table/seat rotation, hand timing, hidden export controls and the mix of chosen actions/prizes are explicit fixture rules, **not a certification that every historical client export uses this spelling or schedule**.

## Coverage, not representativeness
See corpus-witness/manifest.json and provenance.tsv. Frozen seed: 6,378 Rush, 3,622 Final; 3,925 ordinary stochastic-family hands. 3,195 multiway showdowns, 1,977 multiple-eligibility pots (637 with at least three layers), 609 tied awards (57 requiring odd-chip distribution), 4,394 uncalled returns (1 unequal-ante return), 400 short all-in raises, 143 deliberate missing exposed opponent holdings. Tags can overlap. Generated ties and rare lines are intentionally overrepresented. The independent physical audit is stored on the QA branch at b34fecf987d67eb9c3d1e8ff9f08564d28b8f5fc. Pre-freeze counterexamples and their handling are in regressions/.

**Not covered:** time-limit Rush all-in shootout and associated special bounty, split place cash, jackpot tail/distribution, dead-button/absent blind variants, disconnections, malformed or conflicting exports, true operator histories/licensing, all combinations of every category. No inference from these frequencies to player populations or commercial readiness.
