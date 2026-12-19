# Recorded statistics, alpha.1

Positions, Player Profile, Stats Explorer and Stat Detail read stored
`stats` hits/opportunities for Hero under the same stage, date, stake,
position, level, seats and effective-stack scope. Multiple opportunities
in a hand are counted, not deduplicated. A drill-down lists distinct
hands and may therefore be smaller than the opportunity count.

| Stat | Numerator | Denominator / exclusions |
|---|---|---|
| VPIP / PFR | Hands with voluntary preflop chip entry / a raise | Recorded preflop choices; no-action walks are excluded. Forced posts are not voluntary entry. |
| RFI | Raise on first in | First legal opening raise in an unopened pot. Final uses its existing direct-facing-call convention; don't mix denominators across stages. |
| 3bet / 4bet | Raise | Legal raise facing one / two previous raises. An available call alone is not a raise opportunity. |
| Fold vs 3bet | Opener folds | Opener facing the corresponding third bet with outstanding chips to call. |
| Flop cbet | Preflop aggressor bets | First applicable action on unbet flop; Final requires a legal bet. |
| Fold vs flop cbet | Fold | Directly facing the c-bettor's wager. Not every flop fold. |
| WTSD | Hero remains when multiple live players run out | Hero saw the flop. Includes automatic runouts; WTSD postflop additionally requires postflop action. |
| W$SD | Collects any chips at showdown | Hit WTSD. Split shares count as collecting chips. |
| WWSF | Collects any chips | Saw flop. Not the same as net profit. |
| Aggression factor (new read-only view) | Recorded Hero bets + raises on street | Recorded Hero calls on street; no calls means unavailable, including 0/0. |
| Aggressive action share (new view) | Same | Recorded Hero bets, raises, calls, checks, folds. This is a defined archive ratio, not a claim of H2N AFq parity. |

The same input grammar and coverage limits documented in REGRESSION apply;
all numbers describe archived decisions only. Missing denominators remain
unavailable. Fold to 4bet, steal, resteal and turn/river cbet remain not
implemented as canonical tracker frequencies: a generic fold or street bet
isn't evidence of those contexts. No inferred rows or H2N parity claimed.

## Alpha.5 additions

- **Call/Fold vs open (Rush):** call/fold at a decision with chips to call against one recorded preflop raise; denominator is all such decisions. The established Final calculation already used this convention.
- **Steal:** open raises from CO, BTN, SB (including BTN/SB heads-up), divided by first legal raise opportunities in an unopened, unlimped pot from those positions.
- **Blind defense against a steal:** a blind facing that open with chips to call, before an intervening call or second raise. Numerators are fold/call/raise; raise denominator is limited to legal re-raises.
- **Turn/River C-Bet:** first legal bet on an unbet street by the prior-street continuation bettor, who must still have been the last aggressor. Hits are bets; checking is an opportunity, not a hit. Defense counts folds directly facing that bet, before a raise changes the aggressor.
- Detailed position-vs-position, missed continuation, and 4-bet/5-bet splits are not implemented. AF = (bets+raises)/calls and aggressive action share are calculated separately from observed actions. Neither zero opportunities nor unsupported definitions imply 0%.
