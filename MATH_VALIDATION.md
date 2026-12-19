# Math validation · 0.3.0-alpha.1

The existing C++ evaluator and the existing ICM, pot settlement, Decision
State, import, adjusted-known-card EV and SQL statistics definitions were
reused. No schema or migration changes. Candidate model: `mbr-final-0.3.0-a1`.

## Contracts and observed validation

- Validated prefix snapshots are generated from archival hands. A change to
  the actual winner did not change identical-prefix fold/call results.
  Recorded action is read only to label Decision Review (not to choose ranges).
- Complete roster and terms are explicit user assertions. Behind, committed
  and before-hand stacks are not conflated. The read-only initial ICM table
  values hand-start stacks; hypothetical alternatives settle the pot and
  preserve all chips and the relevant remaining fixed payout pool.
- Reused native `evaluate7` with existing 52-card indexing. Exact weighted
  small-space enumeration agrees with forced ties and symmetry checks;
  multiple opponents must have disjoint cards. Blockers, combination weights,
  normalization, seeded MC and cancellation were tested. MC standard error
  is of the sampled equity mean, not a model-risk bound.
- Pot odds exclude the unmatched returned excess. The two terminal branches
  use actual committed chips in the prefix and exactly the additional call.
  Sole remaining opponent must already be all-in. Existing oracle/differential
  suites cover the underlying short all-in and reopening options.
- Split knockout shares, side-pot attribution, payout/chip conservation and
  explicit odd-chip priority were tested. Existing stone-cold coverage tests
  for simultaneous bust ranks and split pots remain in `tests/test_mbr_math.py`.
- Linearity permits modeled expected immediate bounty using the profile's
  marginal mean. The full discrete probabilities and variance remain intact.
  Optional future allocation uses chip share, shown separately and excluded
  from the decision total. It is not a forecast of the real knockout process.
- Stats/Stat Detail preserve stored denominators; known class buckets only
  get cards from the explicit `Dealt to Hero` line. The Graphs split includes
  an unclassified bucket and was checked for conservation in chips and BB.

## Sources and what was not established

- [GGPoker EU official MBR rules](https://ggpoker.eu/poker-games/mystery-battle-royale/)
  checked on 2026-12-19 against the existing rule tables for $0.25, $1, $3,
  $10 and $25. It describes the Final prize table and marginal frequencies
  plus splitting by relevant pot. Historic effective dates are unknown.
- [PokerOK official MBR format FAQ](https://help.pokerok300.com/en-US/article/Are-there-sit-and-go-games-in-the-room)
  identifies the format; [PokerOK Total Kills](https://help.pokerok300.com/en-US/article/Mystery-Battle-Royale-T%D0%BEtal-Kills)
  explicitly counts non-bounty eliminations as well. Neither establishes the
  full PokerOK distribution. No imported tournament automatically receives
  the GG EU profile. A custom distribution is scenario input, not verified
  official coverage.
- No external solver parity, real/private range validation, native Windows
  interactive replay, site-specific cent splitting, uncapped ranges/trees,
  calibrated future-bounty model, or proof of historical site terms.

## Engineering hardening · a2 partial monetary EV
- Independent three-seat raw-history fixture: Hero starts at 100; a folded SB
  contributes 10 dead chips; 200-stack Villain's river shove has 100 returned
  on a short call. Fold stacks are 80/230/70; a Hero win leads to 210/100/70
  and no bounty, since Villain remains alive. A closed-form three-seat ICM
  calculation and an independently determined third-place payout verify the
  actual values. Changing the collected-winner suffix leaves the counterfactual
  output unchanged. Uses only synthetic archives.
- Dollar sampling SE is derived from the variability of sampled loss/tie/win
  *modeled expected payments*, not from percentage-point equity SE. Fold is
  deterministic in these supported scenarios, so Call and Call−Fold have
  the same sampling SE. A conservative 95% Hoeffding interval for the
  difference uses feasible modeled payout extrema (or a rule upper bound
  when an unseen tie needs an unspecified odd-chip rule). Unobserved but
  possible outcomes are not forced to have zero uncertainty.
- Exact enumeration reports no Monte Carlo interval. Independent numerical
  moment and rare-outcome checks, and seeded native preflop Monte Carlo
  with repeatable USD interval, are in tests/test_hardening_money.py.
- Labels are partial USD: prize ICM plus *expected immediate* bounty. Actual
  bounty draw risk, range sensitivity and rule uncertainty are separate.
  No PokerOK defaults added. Existing future bounty heuristic remains
  separate and optional. Ranking is not a diagnosis of a strategic error.

## Completion: independent Final oracles
The four-seat archive regression goes through import, the real decision
context API, and Final analyze. Two folds add 51 dead chips; 100 chips
return to the covering villain; 39 calls into a 251-chip contest on a
royal board. Checkout without an explicit odd-chip rule is rejected.
With clockwise priority, Hero gets 125 chips and no immediate bounty.
Fold and call prize values are independently enumerated over the 24
four-player ICM finish orders. Showdown suffix mutation leaves the saved
prefix identical; an unconfirmed roster fails closed. See tests/test_completion_math.py.

A separate two-elimination/split-pot oracle verifies two bounty obligations
shared equally between the surviving tied winners, with placement amounts
under the engine's existing seat tie-break (not an invented prize split).
Exact range coverage checks 0/100% extremes and blocked cards. No new
supported action, payout rule or PokerOK distribution was introduced.
