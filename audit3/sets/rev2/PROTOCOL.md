# Stage III analytical selections: pre-registration, v1

Independent program. Allowed inputs: canonical synthetic HH, its tournament summaries,
public feature *names*, independent EV and stat rows already frozen by other roles. Never
read database, SQL, analytics source, previous oracles, audit conclusions, or actual
records when developing expected values. Record inputs with SHA256. A disagreement is
initially a difference, not necessarily a tracker defect. No real histories used.

* A hand ID is the whole text ID printed after Hand #, duplicate input is an error.
  Tournament ID is the whole identifier on the header; stage must be evidenced by
  table name/header or unambiguous synthetic input grouping. Do not infer stage
  simply from number of players. Store whole tournament membership.
* Order by (timestamp, lexical raw ID), ascending or descending. Tied metrics: report
  equivalence class unless tie breaker explicitly specified. No locale dependence.
* Starting-hand category: ranks A...2; higher first, suffix s/o when not pair.
  All 169 cells are included, even empty; unreported cards have unknown cell, not a fold.
* Actual chip result = receipts incl return minus every payment incl forced ante/blinds
  and voluntary deltas (raise TO is not a delta). BB result = chip result divided by
  nominal BB of that hand; aggregate BB/100 = 100 times mean of per-hand BB, not
  total chips divided by one average blind. Null when sample is empty. Chronological
  chip/BB graph = cumulative sum incl current hand; zero starts before the first hand.
  SD requires called showdown with >1 player still contesting when cards run out;
  never infer a showdown solely from knowing a folded player's cards.
* Effective stack (heads-up): smaller starting stack before forced bets. Multiway
  covering-stack definition: min(own stack, max(other dealt-in stacks)). Biggest stack
  one can put in play with at least one opponent. Shortest-opponent and
  street/decision-specific effective stacks are separate, not silently equated.
* Position from actual button and occupied seats clockwise. HU dealer posts small
  blind (SB or BTN/SB labels); >2 BTN,SB,BB, then UTG..CO in actual order. Position
  labels may have aliases in short games; retain seat, number, and an alternative
  rank-from-button. Position in/out of position must be street-relative against still
  active opponents: distinguish players capable of acting vs all live contestants
  and 3-way 'middle' vs not-last. No street, no positional decision.
* Sessions: globally sort the player's hands by time, before partition into separate
  tournaments/stages. Gap >1800 seconds starts a session; 1800 is retained. Also
  pre-register >=1800 as a diagnostic alternate, not an expectation swapped post hoc.
  First/last timestamps, duration, count, ids, actual. Tournament participation by
  unique tournament IDs, not sum of per-session counts. Any filter-before/sessionize
  model must be distinguished from filter-within-global-sessions; cannot assume.
* Equality for discrete conditions/ordered IDs; ranges declare bounds (inclusive or
  half-open); missing values never match a numeric comparison. Enumerate under/over
  and exact edge separately. Suit/rank strings authoritative. Groups include empty
  classes where mathematically defined. Profiles are per-player/projected rows, not
  counts of unique opponents equated to counts of hands.
* Test selection composition as set intersection, union only within explicitly
  multi-selected same dimension. Reverse condition order, compare order after
  independent sorting. Include contradictory and no-condition cases. Keep expected
  records explicit enough that two rank-preserving ID swaps or one omission cannot
  hide behind equal counts/percentages. Define unknowns separately from numeric 0.
* Chip lines independent of EV model. EV-dependent results may only be merged by
  raw hand ID after the separate mathematical freeze, before actual output seen.
  A partial EV line is not a complete EV line: coverage and unknown rows preserved.
* Keep plain deterministic CLI and test vectors. Golden outputs versioned separately
  before first comparison; changes create a new amended artifact, keeping originals.
