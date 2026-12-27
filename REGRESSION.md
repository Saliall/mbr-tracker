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

## Alpha.2 (2026-12-19)

Same 3,527-hand original archive, same Linux toolchain and fresh on-disk DB.
No private hands were published. Counts, net chips, BB/100, all-in EV and
EV coverage on this sample are unchanged: 2,319 Rush, 1,207 Final, 1 unknown,
0 errors, +26,568 chips, +14,120.0776 adjusted chips, 22.628863 BB/100,
14.923573 EV BB/100. H2N EV discrepancy remains open.

| Measurement | alpha.1 | alpha.2 |
|---|---:|---:|
| Profiled complete import | 28.755 s | 16.817 s |
| Native payout cumulative | 25.721 s | 14.052 s |
| Synthetic AA vs KK preflop EV median | 151.7 ms | 88.0 ms |

The exact same board enumeration is retained: bitmask rank lookups and shared
board rank state replace repeated rank scanning. Verified identical ranks on
250,000 seeded random seven-card sets, and identical alpha.1 per-hand EV
and status on all 2,319 Rush hands before applying the independent odd-chip
fix. The latter fixes half-chip bias when all of Hero's contested winnings
are covered and actual integer split awards differ from theoretical fractions.
Synthetic multiway turn/side-pot tests compare against a five-card reference.
Mixed adjusted/unadjusted pots still use the provisional delta model.

### Opportunity semantics (smaller sample)

| Stat | alpha.1 hits / opportunities | alpha.2 hits / opportunities |
|---|---:|---:|
| VPIP | 866 / 2319 (37.34%) | 866 / 2269 (38.17%) |
| PFR | 651 / 2319 (28.07%) | 651 / 2269 (28.69%) |
| WTSD (all flop participants) | 291 / 646 (45.05%) | 291 / 646 (45.05%) |
| WTSD postflop (had actual postflop action) | — | 132 / 487 (27.10%) |

VPIP/PFR now count hands with at least one actual preflop action: BB walks and
other no-action hands are excluded. Both are hand-level frequencies, not
counts of legal raise opportunities. WTSD retains traditional runout-inclusive
definition; the additional WTSD postflop stat excludes automatic runouts
without a postflop action, not silently replacing the standard rate.
Do not compare the smaller sample percentages directly with the larger
35,758-hand report. The full larger corpus and H2N per-hand EV export were
not available for this run. A review of the smaller sample identified 18
contested contribution layers with more than one live non-all-in eligible
player at the inferred lock; the multiway lock convention needs further
independent validation. Do not tune it to the H2N aggregate without evidence.

### Existing database

Analysis version 2 recalculates derived Rush statistics and EV from stored
original histories in one SQLite transaction. Raw history, IDs, digests and
net chips are preserved. Tested migration of the actual 3,527-hand archive
from alpha.1-derived rows using the optimized evaluator (equivalence verified),
including duplicate reimport (3,527 duplicates). A synthetic failure test
verifies rollback. One-time reanalysis took 15.7 s for this corpus;
large databases will take longer. On startup it runs off the UI thread.

## Alpha.2.1 candidate: independent Arena audit integration
Patch 01 input guards and donk/push accounting, 03 exact suit symmetry and integer share accumulation, 04 payout limits, damaged headers and import exception isolation. Adapted forced all-in blind folds, short posted BB calls and ante returns based on inspection of original 3,527-hand export. Patch 02 changes the EV definition and is intentionally deferred. The full 35,758 Rush corpus must still be verified; independent audit benchmarks are not measurements of this release. Keep private histories out of the repository.

Exact candidate core.py was independently run locally against all 3,527 originals after adapting partial one-card reveals and both effective and nominal short-BB calls. Parser: 2,319 Rush (+26,568 chips), 1,207 Final (+72,146), 1 unknown (-714), zero rejected hands. This is a parser preflight, not a full database/EV benchmark.

## Final Tables prototype · analysis v4

Base: `79ff0e71e1aa1b3f71ddd355a9fbe81607b0e522` (main). Supersedes
"Final EV is not implemented" above, not the historical numbers. Linux,
Python 3.12.16, g++ 12.2.0 -O3 C++17; synthetic PokerCraft and SQLite only.
Baseline 41 passing; candidate 62 passing with `python -m pytest --benchmark-disable`.
Ruff project checks and E9,F for tests/tools passed. Three existing benchmark
cases ran separately; these are not Final throughput measurements.

* Synthetic 9-max header with 2..9 occupied seats, HU transition, dead button,
  missing SB, forced folds, call-only all-ins and a non-reopening short 3bet.
  In the latter case: VPIP 1/1, Push 0/1, Fold vs 3bet 1/1, no legal 4bet.
* Two BB walks at different levels: +26 and +36 = +62,
  110 BB/100, no VPIP opportunities. Known AA vs KK: 242 pot, 100 paid,
  +99.9805992394 adjusted. Missing cards keep actual, flagged unresolved.
* Turn all-in: 170 main (including 20 folded) + 100 side, 100 paid,
  +170 actual. Native adjusted net checked against all 42 possible rivers
  with independent best-five scoring for each eligibility set.
* Upgrade 3→4 preserves Rush report, raw, digest, net and duplicates; a corrupt
  net on the second Final hand rolls back all derived writes. 515 rows across
  the 512-row page boundary, re-open/idempotency and CLI covered.

No private corpus, H2N comparison, Windows package or CI run here. Lock timing
and mixed-pot caveats above remain. See FINAL_TABLES.md for definitions.

## Integration on Windows (base 79ff0e7)
Python 3.12.13, Zig C++17 -O2, SQLite in memory. Local ZIP import and
desktop snapshot verified 3,527 hands without errors. Rush 2,319 (+26,568),
Final 1,207 (+72,146), unknown 1 (-714). Final unresolved count was zero.
68 tests passed including the adapter and database migration. No ICM or
independent H2N comparison. Private inputs remain outside the repository.

## Analytics UX on Windows, base eb568c5
79 tests including adapter, Explorer and transitions. Qt WebEngine smoke
checked two positions, stat opportunities, raw text, tournament drilldown
and a Final BTN/SB filter. Local regression retained 2,319 Rush (+26,568),
1,207 Final (+72,146) and one unknown (-714). Graph endpoints checked
against paged hands. First observed Final stacks matched raw Seat lines
in 72 tournaments. 52 probable nine-seat starts, 20 short tables excluded.
136 tournaments, 135 known outcomes. Continuous observations to a bust
in 122 cases do not prove complete histories. No unknown stage inferred.

## Database Manager on Windows, base 7e5cab6
100 tests including both adapters' shared database operations, import locking,
rollback and conflicting analysis. Qt and Tk smoke checks used isolated copies.
An existing v4 database matched a fresh PokerCraft import (3,527, zero errors).
Copied one hand from each of 136 tournaments, then expanded to all hands.
Repeat transfer skipped 3,527 duplicates. Both directions of SQL EXCEPT
matched the original for hands, players, stats and final_context after copy
and restore. Rush +26,568, Final +72,146, unknown -714. No private inputs tracked.

Completion adds real SQLITE_FULL page quota, four-seat odd-chip payout
oracles, Qt catalogue-lock reproductions, and full-archive Review checkpoint
recovery. Retained archives, native and Chromium runs use synthetic hands
only. See COMPLETION_STATUS.md for the entire evidence and exception grid.

## Alpha.9: тематические попапы

Сводка решений, ограничения знаменателей и сценарий ручной приёмки
задокументированы в [ALPHA9_POPUPS.md](ALPHA9_POPUPS.md). Новый срез профиля,
матрица и список получают один и тот же контекст; формулы ledger из alpha.8
не изменены. В тестах есть точное восстановление опена малого блайнда без
анте, исключение промежуточного колла, пересечение глобальной и локальной
глубины и согласование результата с классификацией графика.

## Alpha.10: производительность

[ALPHA10_PERFORMANCE.md](ALPHA10_PERFORMANCE.md) описывает исходные планы, точные
области оптимизации, отмену, совместимые индексы и ручную приёмку. Кэшируемые
ответы зависят от фильтров, файла и версии наблюдаемого SQLite-снимка. Тесты
сравнивают результаты, восстановление после завершения дочернего процесса
посреди записи руки и отсутствие устаревших ответов после изменений базы.

### 0.3.0-alpha.11 — uncached analytics

Compare PR #15 `de6395c` against `9bc7dee` using `tools/cold_queries.py` from the latter on the same synthetic mixed SQLite archive. Two 500k pairs (A/B, B/A): six matching full-result digests in both orders. See OPTIMIZATION_PROGRESS.md for timings, warm-state caveats and remaining Windows acceptance. `tests/test_alpha11_cold.py` exercises indexed and fallback paths, filter changes, cache refresh after import and graph equivalence. No change to stored facts or statistics definitions.

## Alpha.17
New continuation sizing/response records derive from shared action facts; existing ledger/API, parser/import, equity, classification and storage schema are preserved. See ALPHA17.md/ALPHA17_STAT_AUDIT.md for definitions, denominator / response attribution, exact sizing endpoints and limitations. Original control 3527/136 checked independently with 16 identical legacy state/analytics fingerprints and exact aggregate ledger. New event scan validated against indexed candidate and synthetic chip-accounting controls. Full release verification and paired benchmark evidence in review archive.

## Alpha.22 — semantic regression
See ALPHA22.md and tests/test_alpha22_semantics.py. Targeted controlled
fixtures cover closing calls, pending legal re-raises, technical checks/folds,
incomplete showdown, direct shove actor, decision aggressor grouping,
multiway to HU trading versus pot count, normal-order fast fold and atomic
v6 ledger replacement without equity. Existing stack tests explicitly
distinguish absent role, ambiguity and unknown data.

## Alpha.24 targeted audit
See ALPHA24.md and tests/test_alpha24_audit.py for the mixed odd-chip
award regression in both directions, migration without equity regeneration,
canonical nominal, unavailable EV, valid hands alongside damaged summaries,
partial copies, and terminal Rush bust despite a gap.

### alpha.24.1 — mixed award ambiguity
Synthetic four-way locked main / retained side pots: 205 main chips, 147+2 retained, Hero's actual net +76. On 40 legal rivers two remaining kings and two queens defeat the aces; 36 split the main. Exact expected main = 205 × 36/80 = 92.25, fractional observed main = 102.5. Correct fallback net = 76 + 92.25 − 102.5 = 65.75 (alpha.24 incorrectly returned +76 unresolved). Scaling contribution amounts by 101 preserves ambiguity and gives +6640.75 instead of +7676. Integer-attributable mixed cases remain 71.857142857 for both actual odd-chip directions. Full correction unchanged.
Alpha.23.1 migration keeps the prior fractional EV when allocation is ambiguous; alpha.24 migration filters by unresolved status, EV=net, unequal live contributions and raw known-card mixed plan with nonunique retained award, then runs the existing exact evaluator for that candidate only. Separate per-hand diagnostic is stored atomically, copied with the hand and counted in local diagnostic export. No new coverage category, no change to EV denominators or to the exact equity engine. No full archive reimport.

### Real archive integrity follow-up (candidate on alpha.24.2)

- A supported tournament can contain a sub-cent buy-in component although the
  full nominal buy-in is an integral number of cents. Sum exact Decimal
  components before converting the total; do not extend payout precision or
  round an invalid total.
- A short transition table is not automatically Rush. Confirm its entire
  contiguous run using the prior five-seat Rush table, chronology, stake,
  Hero stack continuity, roster and official finish evidence, and either a
  zero-stack terminal elimination or a verified larger Final table afterward.
  Conflicting or missing evidence remains unknown.
- A narrowly identified return of excess mandatory ante must reduce lifetime
  contribution rather than the live preflop wager. Keep normal call validation.
  Recorded replay is consistent with the distinction.
- The additive repair marker allows one transactional, source-backed repair
  of previously unknown stages and incomplete costs; schema backup precedes
  migration. An absent rejected hand is recovered by reimporting its source,
  not by creating a hand from guesses. No bulk equity recalculation.
- Synthetic regression coverage: exact fractional costs, invalid fractional
  totals/payouts, excess-ante refund plus independently conserved pot, strict
  invalid-call rejection, positive and negative short-table evidence,
  out-of-order imports, selective migration, backup, idempotency.
- Private archive testing was performed locally only; no original histories,
  identifiers, summaries or database are included here or in CI.

### Closed beta: source-backed retrospective selections
- Matrix classes, exact-card and holding filters now use the same explicit
  two-card Hero deal. Bracket padding, tabs and long separators cannot move
  a hand into the unknown bucket or out of a drilldown. A showdown-only hand
  still counts in the total opportunities, never in a known starting class.
- A street action (including a tagged continuation bet) and its IP/OOP or
  sole-opponent filter must describe one Hero decision. In a three-way flop,
  Hero's middle-position bet is not an IP bet merely because a later fold
  leaves Hero heads-up in position for a call.
- Synthetic expected IDs cover stage, buy-in, posted BB, stack band, position,
  hits/misses/opportunities, starting class, exact cards and unknown through
  negation. A single hand may have both a successful and a missed opportunity;
  distinguish decisions from unique hands. No stored ledger or EV is rewritten.

### development/astra-ultra · from 54bbbdf (audit.3)

D5: `tests/test_completion_review.py::test_full_review_obeys_bb_and_research_and_ignores_legacy_jobs`. On the base, the full scan retained both BR9 and BR10 at BB ≥20, versus only BR9 in preview. Synthetic Final river calls, BB 10/20, AA/QQ. With scope format 3, five filter sets (including the empty intersection) produce five distinct resumable jobs whose pages agree with preview. Pre-v3 settings cannot be recovered. The money model and decision-relative stack bounds are unchanged.

### Comparison from 74ee8fd · synthetic Rush and Final

`python -m pytest --benchmark-disable tests/test_decision_trends.py` imports two sequences of 40 tournaments × four decisions. In the first, ordinary RFI goes from 28/80 to 52/80, weighted RFI from 50% to 50%. In the second, both position rates increase by 20 pp, matched RFI goes from 50% to 70%. All 40 leave-one-tournament-out values are recomputed by direct SQL to check the extremes. Tests also cover suppression, ties, date errors, exact filtered history, disjoint opportunities, stage, index and direct shove coverage (5 BB facing the shove vs 15 BB table depth). Changes to net/EV alone do not change unfiltered output.

## Experimental UX Windows · 7c36329 / beta.1-ux.2

Independent review D6 and D7 reproduced with generated inputs in
`tests/test_ux_evidence.py`. Before the patch 8 of 16 cases failed.

- Combining a partial $1 cost with a $2 payout accompanied by $0 or $0.999
  components now leaves ROI unknown in either order. The exact $0.905 +
  $0.095 control remains eligible, as does a missing field supplied elsewhere.
- For both a HU boundary and a short table before Final, a BB decrease on
  either edge leaves the candidate unknown with no Hero ledger or EV.
  Nondecreasing BB and the same continuous stack evidence retain Rush.
- An existing catalogue gets the usual snapshot before additive schema changes.
  The marker is committed with the repair. Injected failure rolls back both
  constraints and marker. Reopening retains raw histories and net chips.
  Missing legacy summary evidence cannot be reconstructed.

Python 3.12, native equity, pytest --benchmark-disable, 628 passed including
17 targeted cases. No timing comparison. Independent D1–4 and D8 remain open.

Unified platform, base 9c0934e. tests/test_night_stats.py checks physical=true against the unchanged class response and opposite outcomes for two AKs suits in the same RFI UTG scope (build_alpha242). Passed locally. No changes to opportunity predicates or EV. tests/ui/comparison.test.mjs checks reference weighting on observed suits, matched coverage and incomplete rows.
Usability · tests/test_usability.py — action vs eligible results, filtered sizing before pagination.
