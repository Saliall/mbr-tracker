# Regression reference

Reference version: v0.1.0-alpha.1, original commit
`579a55c9314eb115f9c7fc90f7f746b47bed9101`.
Chip figures are net chips, BB/100 is normalized per hand. H2N3 values
are user-reported comparison data, not assertions about the correct EV formula.

## Larger reference corpus (35,758 Rush hands)

Recorded from the earlier project comparison; neither the full input archive
nor the H2N export was revalidated in this infrastructure change. Use these
as diagnostic targets, not hard assertions.

| Metric | H2N3 | Tracker alpha.1 (previously observed) |
|---|---:|---:|
| Hands | 35,758 | 35,758 |
| Net chips | 303,312 | 303,312 |
| Adjusted net chips | 230,109 | 225,713.5 |
| BB/100 | 19.8 | 19.82 |
| EV BB/100 | 16.4 | 16.02 |

Open EV difference: -4,395.5 chips / -0.38 EV BB/100 (rounded).
Earlier H2N positional control values:

| Position | Hands | Net chips | Adjusted chips | BB/100 | EV BB/100 |
|---|---:|---:|---:|---:|---:|
| BB | 7182 | -30148 | -37642 | -9.4 | -5.6 |
| SB | 7189 | 17715 | 1936 | 13.6 | 4.6 |
| BTN | 7110 | 146333 | 125145 | 39.8 | 33.7 |
| CO | 7159 | 71639 | 64281 | 24.6 | 22.3 |
| MP | 7118 | 97773 | 76389 | 30.9 | 27.1 |

Earlier reported rates (%); denominator definitions and sample coverage need
independent validation. Do not treat agreement as proof of correctness.

| Stat | H2N3 | Tracker alpha.1 |
|---|---:|---:|
| VPIP | 38 | 36.69 |
| PFR | 30 | 27.60 |
| RFI | 44 | 44.15 |
| Fold vs 3bet | 65 | 64.89 |
| Limp | 1.3 | 1.34 |
| Squeeze | 11 | 11.38 |
| Flop cbet | 87 | 86.80 |
| Fold vs flop cbet | 54 | 53.22 |
| Flop donk | 1.9 | 3.08 |
| W$SD | 51 | 52.45 |
| WWSF | 46 | 47.80 |
| WTSD | 29 | 47.33 |

## Smaller reference corpus

User-provided H2N3 control results:

| Stage | Hands | Net chips | Adjusted chips | BB/100 | EV BB/100 |
|---|---:|---:|---:|---:|---:|
| Rush | 2319 | 26568 | 14961 | 22.6 | 15.4 |
| Final | 1207 | 72146 | 1090 | 1.7 | 6.7 |
| Unknown 2-max | 1 | — | — | — | — |

Final and 2-max are excluded from Rush reports; Final EV is not implemented.
Previous alpha.1 Rush: 2319 hands, +26568 chips, 22.6289 BB/100,
14.9236 EV BB/100 (open difference).

## Regression process

1. Run synthetic tests in CI (no private data).
2. On the same locally retained PokerCraft exports, import into an empty DB;
   record stage counts, duplicates, errors, chip results, EV coverage, raw
   hits/opportunities, and elapsed time. See `tools/profile_import.py`.
3. Compare positions, blind levels and decision situations. Resolve differences
   at hand level; preserve private inputs locally and add synthetic reproductions.
4. Save aggregate evidence here for any intended mathematical change. Treat
   unchanged hand counts/net chips as hard regression checks for the same
   input corpus; EV/stat corrections may intentionally alter prior values.

## Measured during infrastructure setup (alpha.1, unchanged engine)

Smaller original PokerCraft ZIP (136 TXT files): 3,527 imported, zero
duplicates/errors in a fresh DB: 2,319 Rush, 1,207 Final, 1 unknown.
Reproduced Rush +26,568 chips, adjusted +14,120.0776 chips, 22.628863 BB/100,
14.923573 EV BB/100, zero hands flagged unresolved/partial by the current
algorithm. H2N EV difference: -840.9224 chips and about -0.4764 EV BB/100.
A zero unresolved count does not establish mathematical correctness.

Profile on Linux x86_64, Python 3.12.16, g++ 14.2 -O3, fresh temporary
on-disk SQLite database, AMD EPYC 9V74 shared runner; one run with cProfile:

| Function | Cumulative seconds |
|---|---:|
| Complete import | 28.755 |
| EV adjusted | 25.752 |
| Native payout wrapper | 25.721 |
| Parser | 1.614 |
| SQLite connection transaction exit | 0.320 |

Native payout takes about 89% of the measured import. Times are not
Windows guarantees; profile before optimizing, primarily exact equity.
Synthetic medians on the same runner (one benchmark session): parser
62.6 µs/hand, AA vs KK preflop EV 151.7 ms/hand, 300 non-all-in synthetic
hands in fresh in-memory SQLite 85.4 ms. Do not compare the latter directly
to disk imports with all-ins. CI benchmarks have no hard timing gate yet.
