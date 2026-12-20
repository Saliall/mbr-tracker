# Alpha.17 — inventory and denominator audit

All legacy persisted IDs remain unchanged (both-stage unless marked F = Final only). All rates: 100 × hits/opps, absent opportunities = unavailable; hand incidence vs decisions explicitly distinguished. Applicable axes: global archive filters (stage, date, stake, Hero position, seats, effective depth, alpha15 role/action/pot/line, chosen position), player profile positional/total, thematic template supported axes, history and known-card matrix share same query. Ordinary table can use position/depth/seat and opener where appropriate; IP/OOP and pot/size require user context, no implicit position inference. Only existing persisted keys, no renamed duplicates by display label.

| Stable IDs | Numerator | Opportunity / denominator |
|---|---|---|
| VPIP, PFR | Hand with voluntary positive preflop call/raise; hand with raise | Hand with eligible recorded preflop decision (F additionally requires tocall or legal raise); no-action walk not counted. |
| PFR legal (F) | Hand with raise | Hand with at least one legal raise, not each decision. |
| Raise (F), Push | Raise; all-in raise | Each legal preflop raise decision. |
| RFI | Raise first in | First legal raise in unopened unlimped pot; F additionally outstanding call. |
| Open push | All-in first raise | First legal unlimped opening with outstanding call, includes short all-in. Subset RFI, not independent denominator identity. |
| Limp | First call before raise | First decision facing chips before any raise; includes overlimps. |
| Iso | Raise vs limper | Any legal raise before first raise after one or more calls. |
| Cold call | First voluntary call of open | Facing one unlimped cold open with outstanding call and no voluntary prior entry; overcall permitted. |
| Call vs open, Fold vs open | Call/fold | Facing exactly one recorded raise, chips to call. May include prior limps, not necessarily pristine first-in open. |
| 3bet, 4bet | Re-raise | Legal raise after respectively one/two raises (short raise legality from parser). |
| Squeeze | Raise after open + caller(s) | Legal raise after one prior raise and at least one intervening caller. |
| Rejam | All-in re-raise | Legal raise vs clean opener, no intervening call, opener not already all-in. |
| Call vs 3bet, Fold vs 3bet | Call/fold | Original opener facing second raise with chips to call. |
| Call vs 4bet, Fold vs 4bet | Call/fold | 3-bettor facing 4-bet with chips to call. |
| Steal | First raise late (CO, BTN, SB, BTN/SB) | First legal opening decision in unopened unlimped pot, tocall positive. |
| Call vs Steal, Fold vs Steal | Call/fold | Blind direct response to late-position open, no intermediate call/raise, tocall positive. |
| 3Bet vs Steal | Re-raise | Same steal-defense context only if legal raise; not complement of calls/folds. |
| Call push | Call | Chips to call against last voluntary raiser all-in; can include multiway; distinct from direct shove. |
| Call direct push, Fold direct push | Call/fold | Chips to call against last voluntary all-in raiser, exactly two live players. Forced short post not shove. |
| Call direct push · Cover / Covered / Equal | Call | Same direct-shove context, partition by relative start stacks. Not probability of bounty. |
| Flop cbet | Preflop aggressor bets | First applicable unbet flop action, F legal bet; Rush legacy first action. |
| Turn cbet, River cbet | Continuation bet | Prior continuation bettor retained initiative, first legal bet on unbet street. |
| Fold vs flop cbet, Fold vs Turn cbet, Fold vs River cbet | Fold | Directly faces original continuation bettor, before raise changes aggressor, chips to call. |
| Missed Flop cbet | Check | First legal unbet flop decision of preflop aggressor; no betting on flop. |
| Delayed Turn cbet | Bet by preflop aggressor | Both live players checked flop, neither all-in, first legal unbet turn action. |
| Turn probe | Bet by non-aggressor | Same two-player checked flop, prior aggressor has not checked turn, legal bet. |
| Flop donk | Lead | Legal first bet before active preflop aggressor's relevant action/check; legacy F vs Rush conditions differ. |
| Check raise | Raise after check | Legal raise facing bet after own check (all streets). |
| Flop check-raise, Turn check-raise, River check-raise | Raise after check | Same event per street, aggregation weighted, not arithmetic mean. Overall Check raise useful contextual aggregate, not duplicate to delete. |
| Flop bet, Turn bet, River bet (F) | Bet | First legal bet on unbet street. |
| Flop raise, Turn raise, River raise (F) | Raise | Legal raising decision facing wager. |
| Flop fold facing wager, Turn fold facing wager, River fold facing wager (F) | Fold | Decision with chips to call. Includes but not equivalent to fold vs cbet. |
| WTSD | Reached showdown with multiple live players runout | Saw flop; not required to act. |
| WTSD postflop | Reached showdown | Saw flop AND recorded postflop decision. |
| W$SD | Collects any chips at showdown | Hit WTSD (split counts). Is not net positive count. |
| WWSF | Collects any chips | Saw flop, includes non-showdown wins. |
| AF (derived activity) | Bets+raises | Calls, undefined with no calls. |
| Aggressive action share (derived activity) | Bets+raises | All recorded postflop decisions incl fold/check/call. Not H2N AFq claim. |

Financial/volume measures: Hands = distinct Hero hands; Net chips = sum net; All-in EV chips = sum stored adjusted; BB/100 and EV BB/100 weighted per-hand / blind / N; result buckets SD, NSD, unknown partition as shared graph; chip results not monetary EV. Alpha16 stack analysis is a separate breakdown, not a new stat definition.

## Audit of 14 families
- opening (RFI / open shove): distinct legal denominator nuances and after-3bet responses kept, opens and steal overlap by position. First-entry block now correctly named First entry & isolation, not RFI.
- cold: strict cold call vs broader one-raise response intentionally not identical. Retain alternatives.
- three/ responses: 3bet, squeeze, rejam subsets and 4bet reaction across separate decisions; repetition useful contextual navigation.
- steal/blind: late open and specific direct blind response; 3bet denominator legal, can't sum with fold/call as total. Resteal does not imply shove.
- limp: first call versus isolation of another's call. Useful overlap with opening.
- push: direct shove with two live players and coverage partitions; not same as broad Call push. Rejam/Open push contextual overlap.
- cbet/vscbet/delay: old ledger barrel and fold rates retained for regression and legacy drill; new size/direct response/missed OOP blocks add mathematically explicit denominators, action drill and result samples. No inference call/raise by complement.
- checkraise: weighted overall and per street; intentional overlap.
- showdown/results: event frequencies versus net and graph buckets; keep distinct denominator, financial results context.
- All families use opportunity counts, not arbitrary colors for frequency quality. No new parallel storage; additive declarative blocks only.

Potential differences already documented by alpha8/9: stage-specific RFI, donk, legal raise opportunity; no redefinition without new proof. On original control legacy ledger all IDs and hits/opps unchanged; exact source-derived details in review archive. New dynamic registry IDs continuation.hero.frequency, continuation.hero.distribution, continuation.{hero,vs,missed}.{fold,call,raise} = event projection and mode/filter, not persisted ledger keys. Metadata in src/continuationRegistry.ts; definitions in ALPHA17.md. Existing glossary audited; intentionally retained stage distinctions and context links.
