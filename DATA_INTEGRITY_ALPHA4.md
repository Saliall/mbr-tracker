# BUG-01: boundary-hand audit

## Reproduced on the original PokerCraft archive
Private, temporary validation used the original hand histories and their
separate tournament summaries, not the converted PokerStars/Hand2Note file.
No original hand text, player's alias or database is committed.

- Alpha.3 and alpha.4 without the sidecars: 3,527 retained, 2,319 Rush,
  1,207 Final and one unknown. The last 2-max hand was stored as −714 chips
  but outside Rush/Final EV and statistics. It was not a lost raw record.
- Cause: the terminal hand changed table labels relative to the preceding
  5-max hands; its raw hand summary did not contain tournament placement.
  The original standalone summary confirms 10th out of 18, and 734−20
  gives the 714 starting stack for the terminal hand. It ended at zero.
- Alpha.4 with both original archives, containing 136 valid tournament
  summaries: 3,527 retained, 2,320 Rush, 1,207 Final, zero Unknown, errors
  or duplicates on a fresh import. A repeat imported zero and diagnosed
  3,527 identical records as duplicates.
- Rush Net 26,568 → 25,854 chips; BB/100 22.6289 → 22.3626; known-card
  All-in EV 14,120.08 → 14,174.26 chips and EV BB/100 14.9236 → 14.9366.
  Final reports are identical, and the recovered hand has no Final
  model context. Graph decomposition was checked in both stages.
- Creating a verified copy of the pre-fix archive changed exactly one stage
  and recalculated its stats; active source and all original digests stayed
  unchanged. SQLite integrity and foreign-key checks passed.

## Classification rules and recovery
A 2-max hand requires exact stack continuity and positive Rush evidence;
neither an absent Final nor a table size or blind level suffices. The same
table can establish Rush continuity between proven hands. A terminal zero
stack plus a valid, matching standalone PokerCraft summary (18 entries,
10th–18th finish) can account for a table change, if there are no later or
contradictory Final records. Mismatching time, buy-in or placement, partial
database copies, and tied timestamps do not support guessing. An explicit
conflicting summary blocks classification. Summaries are evidence for the
operation, not new hand records or a schema change.

For a **fresh** database, pass both original archives to the same Import
action; source order does not matter. For an **already populated** database,
use Databases → Check stages in a new copy → include original PokerCraft
summaries. Pick the original summaries ZIP or TXT files when prompted. The
new copy has verified source digests and its own database identity; Review
scores are not carried over. Switch to it only after inspecting counts.
Reimport alone does not silently rewrite an existing database.

Found = detected hand blocks visited (also unsupported headers). Imported =
newly saved rows. Unknown is a saved subset, not failure. Rejected hands,
unreadable sources and recognized sidecars are reported separately. A fatal
storage error reports partial import and does not claim it visited the rest.
The historical converter error tally is not a Tracker error count.
