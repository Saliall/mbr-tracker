# Mathematical baseline — 2026-12-19

Status: provisional freeze of existing production calculation code; no new
math features in the UX phase. Do not treat this as full mathematical certification.

- Mathematical oracle CI: run 50489803273 succeeded (commit c0c1c85).
- Decision oracle: corrected short opening wager minimum and reopening to
  the TDA rules 45/49 convention (https://www.pokertda.com/view-poker-tda-rules/).
- Local 13 tests passed in 9.52s, including 10,000 seeded invariant sequences
  and a separate 10,000-sequence options comparison: 63,911 preflop, 3,727 flop,
  567 turn, 62 river states, no differences in call, raise, minimum, legal actions
  or all-in availability. Local decision_state.py was an earlier archive copy;
  its _options function matches the inspected current source. CI must confirm
  the comparison against the current branch. Generator supplies price/step/acted
  to production options, so this is not a full independent replay comparison.
- Local real archive regression: core.py, final_facts.py, ev.py, store.py and
  equity.cpp verified by Git blob hashes against 24ffdac. Fresh SQLite import
  with native C++ equity compiled locally: 3527 hands, zero import errors,
  2319 Rush +26568 net / +14120.077576916525 adjusted chips,
  1207 Final +72146 net / +4105.617886425459 adjusted chips,
  1 unknown -714 net (not analyzed). Total +98000 chips.
  EV statuses: actual 3034, adjusted 461, river 31, not analyzed 1.
  Rush 22.628863 BB/100, adjusted 14.923573; Final 1.695692, adjusted 8.664743.
  Raw hands remain local. These are baseline observations, not proof of H2N parity.
- Production code unchanged. No database migration required.

Remaining limitations: full current decision replay differential on real hands,
independent verification of all-in lock policy and GGPoker-specific rules,
unequal ante / dead button edge cases, H2N EV discrepancy, approximate future
bounty, external ranges and outcome probabilities for counterfactual EV.
Do not present modeled EV as exact strategic loss. Resume mathematical work
when a concrete defect or decision-analysis feature requires it.
