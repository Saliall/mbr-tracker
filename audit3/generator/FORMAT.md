# Stage III: raw file contract and independent construction
Import ONLY corpus/hands.txt (blank-line-separated hands, Hero in every hand) plus corpus/summaries/*.txt. Do not use any generator internals, provenance labels or auxiliary historical witnesses to derive expected analytics. Auxiliary witness HH are only for physical validation of unobserved table play. Tournament numbers are decimal; hand IDs have BR prefix. UTF-8 / LF. Hero is spelled Hero.
```
Poker Hand #BR700001: Tournament #901, Mystery Battle Royale $1 Hold'em No Limit - Level1(10/20(4)) - 2026/01/01 00:00:00
Table '901' 5-max Seat #1 is the button
Seat 1: FauxA (1000 in chips)
Seat 2: Hero (1000 in chips)
FauxA: posts the ante 4
Hero: posts the ante 4
FauxA: posts small blind 10
Hero: posts big blind 20
*** HOLE CARDS ***
Dealt to Hero [As Ad]
FauxA: folds
Uncalled bet (10) returned to Hero
Hero collected 28 from pot
*** SUMMARY ***
Total pot 28 | Rake 0
```
5-max Rush; 9-max Final. Standard GG street markers. Posts, folds, checks, calls N, bets N, raises D to N; optional ' and is all-in'. Shows at showdown as 'Name: shows [As Ad]'. Terminal 'Name collected N from pot' then total pot (after all uncalled returns), Board + seat lines.
```
Tournament #901, Mystery Battle Royale $1, Hold'em No Limit
Buy-in: $0.5+$0.08+$0.42
18 Players
Total Prize Pool: $9
Tournament started 2026/01/01 00:00:00
10th : Hero, $0
You finished the tournament in 10th place.
You received a total of $0.
```
Examples explain syntax only, not production balances. Planned complete 18 × 1000-chip tournaments with naturally realised 18→9 survivor Rush transition and full 9→1 final. Independent HG state, no external archives or prior oracle. Every visible stack explained by previous hand or explicitly archived auxiliary off-camera game. No reseeding stacks at final. Final button rotation and seat holes persist. Side-pots are derived by contribution thresholds; no hand rake. Currency accounting distinct from chips. US dates/times embedded as zone-unspecified synthetic timestamps. Aim for 1799/1800/1801 s adjacent hero-hand boundaries and overlapping tournaments.
