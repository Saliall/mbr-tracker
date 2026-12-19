# Offline MBR math
Use evaluate_state(snapshot, actions, complete=True, profile="GG-EU") on a
Decision State Final snapshot only after confirming complete seating and
applicable rules. See tests/test_math_bridge.py for synthetic examples.
Branch.paid and Branch.scores here are mappings by player name. Include
every seat, including folds. None means a declared fold, never an unknown
score. Higher scores win. Provide odd_order by name when needed.
The lower-level evaluate API takes sequences in clockwise seat order.
Branches are hypothetical terminal contributions from the start of the hand.
Weights must sum to one per action. The caller owns response probabilities,
action sequences and the provenance of scores. Do not feed actual runouts.
The adapter validates the prefix and payment bounds, not a full betting tree.

ICM exhaustively sums finishing orders within the model using float64.
chip_ev and prize_delta_usd are changes from hand start. immediate_usd
uses published mean rewards for qualified knockouts. future_usd and
total_modeled_usd include a chip-proportional approximation. Neither is
a guaranteed payout. Transition KO eligibility requires explicit input.
See SOURCES.md and SPEC.md for assumptions and regional limitations.
