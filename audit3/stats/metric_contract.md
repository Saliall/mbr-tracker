# Named metric crosswalk (frozen pre-comparison)

The following identifiers are names from the public inventory, not copied algorithms.
A decision faces a price when its live street contribution is less than the current amount to play. All "can raise/bet" denominators require (i) chips beyond the call, (ii) a nonfolded opponent with chips above the price, (iii) action not closed by an incomplete raise. Raise rights use last faced price and size of the last full raise, not simply a count of symbols. Forced ante does not count toward the live price. A mark of “first” is at most one trial of that type per actor/hand/street. Event-frequency forms count every matching decision instead. Actor-level unions are distinguished from event counts. See machine implementation for exact additional variant keys.

| Named metrics | Numerator / denominator, primary interpretation |
|---|---|
|VPIP; PFR; PFR legal|Voluntary preflop entry/dealt; any raise/dealt; any raise/at least one legal raising decision.|
|Raise; Push|Preflop raise / legal raising **decision**; all-in preflop raise / same. Also report hand-union variants.|
|RFI; Open push|First-in raise or first-in all-in raise / legal unopened raise opportunity.|
|Limp|Voluntary call of unraised BB / first voluntary preflop decision facing the BB in unraised pot, includes overlimps. Distinguish open-only and excluding an all-in undercall.|
|3bet; 4bet|At exact level, raises / legal raise decisions.|
|Iso; Squeeze; Rejam|Raise over one or more limpers in unraised pot / same legal spots; 3bet over opener and at least one caller / same legal cold spots; all-in reraise / legal reraise.|
|Call vs open; Fold vs open|First call or fold when facing a single raise classified as an open / such first decision, including players in blinds. No facing an intervening reraise. Isolating limpers is not opening an unopened pot.|
|Cold call|First voluntary call facing a raise / first opportunity with no previous voluntary investment, excluding both live blinds in primary PT3 definition. Alternative includes blinds; forced antes don't disqualify.|
|Call vs 3bet, Fold vs 3bet, Call vs 4bet, Fold vs 4bet|First direct response to the exact n-bet, including cold actors unless explicitly restricted to prior aggressor. Do not confuse call/fold opportunity with legal raise opportunity.|
|Steal|First-in raise / first-in legal raise in CO/BTN/SB.|
|3Bet vs Steal, Call vs Steal, Fold vs Steal|Corresponding blind defense / facing uninterrupted initial steal (PT3 all-facing denominator). Also legal-reraise denominator separately.|
|Call direct push; Fold direct push|Call or fold / first decision facing the all-in **current raiser**. Intervening folds and calls, not intervening raises, keep same wager active. Also compute isolated directly-facing variant (no intervening call) and strict variants excluding all-in undercall by hero as primary raise opponent.|
|Call direct push · Cover/Covered/Equal|Same numerator/denominator partitioned by hero versus shover stack at start of hand. Before-commit stack and seat effective stack are not equivalent classifications.|
|Call push|Legacy doesn't define a standard. Independently define call in a preflop decision facing raised price after any earlier all-in raise / such decisions. Differentiate direct, indirect, mere presence of a forced/short all-in caller.|
|Flop/Turn/River bet|Opening bets / unbet legal betting decisions.|
|Flop/Turn/River raise|Raises / decisions with price faced and raising legal. Alternative all-facing denominator.|
|Flop/Turn/River fold facing wager|Folds / all decisions facing positive price on street.|
|Flop/Turn/River cbet; Missed Flop cbet|Opening bet, or check instead, by current continuation leader / legal eligible decision.|
|Fold vs flop/Turn/River cbet|Fold / first direct response to unchanged opening CBet; no counting CBetter as own defender, even when price rises.|
|Flop donk|Opening OOP bet / legal opportunities to lead before last preflop aggressor, who must still be able to act.|
|Delayed Turn cbet; Turn probe|As in preregistration. Primary includes all number of active players, probe requires flop aggressor's last-position missed flop CBet; alternative restricts both to exactly two players with chips.|
|Flop/Turn/River check-raise; Check raise|Raises after checking / first legally raisable wager subsequently faced after check. Combined sums trials across streets, not one union per hand.|
|WTSD; WTSD postflop; W$SD; WWSF|Professional WTSD = reached contested showdown / saw flop. WTSD postflop here also saw flop; an explicit WTSD per dealt alternative prevents silently mapping the generic label to a legacy denominator. W$SD = collected any award / reached showdown; WWSF = collected / saw flop. A partial pot counts, even at net loss.|

No claim the product uses these exact definitions. Non-universal variants must be adjudicated against user-facing labels and compare logs, not chosen for maximum agreement. Additional game-theoretic counters (folded when faced, aggressive action share & aggression factor numerator/denominator) are supplemental.
