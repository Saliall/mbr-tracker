# alpha.23 — Experimental Leak Tracker
Base: 1f7cdb37c401f40394d7a49a7255211bf280c0e3 (alpha.22).
No change to alpha.22 ledger semantics or core history/EV/finance/session/import
engines. The statistics cell adapters serialize existing canonical predicates,
rather than defining a new poker-statistic engine.

* leak_tracker.py: format v1 and alpha.22 semantic revision, catalogue table
  keyed by durable AUTOINCREMENT database ID + registered path, fixed baseline,
  source dates and permanent game conditions independently retained. Exact
  canonical ledger counts; derived continuation metrics reuse existing
  facts, matches and prefilter (not reconstructed actions). Preview must
  agree with visible numerator/denominator; create recomputes and rejects a
  changed baseline. Catalogue writes are transactional under existing lease.
* Date cutoff: local wall-clock PokerCraft convention, max(actual creation time,
  latest already stored valid hand timestamp) to avoid counting already-known
  future-dated records as new. Subsequent samples strictly after cutoff, never
  import time. Last N selects stage hands after cutoff and archived upper bound
  ordered by played/id, then intersects all saved game filters. Custom period
  inclusive calendar dates, clipped by cutoff; boundary hands and denominator
  reported. Missing timestamps excluded. Baseline frozen even on late import.
* Archive records a terminal played-time bound, retains goal, baseline, settings
  and time-series reconstruction; a late import whose played date is within
  that archived period can make the archive more complete. Restore resumes
  tracking from the same boundary. Context editing intentionally not offered;
  create a new goal from a different cell. Name, note, target, direction and
  pin editable without rebasing. New definitions are blocked from comparison
  if format or semantic/analysis version differs.
* Profile, Overview, position/stack rows and totals, contextual popup rows,
  frequency matrices, and eligible derived CBet frequency/size/reaction cells
  use canonical source query descriptors. Decorative/result cells, session-only
  fixed tournament cohorts and unknown nonreproducible metrics are not targets.
* One lazy selected detail; Overview batches at most four pinned active goals
  per page, uses existing archive revision cache; no background recalculation
  and no equity. Chart uses existing SVG visual language; daily or monthly
  weighted sums, explicit gaps, fixed baseline/target, interval counts.
* Sample guidance is descriptive only: smoothed variation scale and size of
  observed change in opportunity counts, not a significance test, not a
  universal sample-size threshold, not an optimal stat. Session clustering
  and dependencies violate independence assumptions. Help identifies common,
  tactical, and rare contexts without prescribing target frequencies.

Windows visual acceptance found and corrected a real notebook layout issue:
the legacy absolute-positioned plot class is inappropriate for the in-flow
tracker SVG. The new scoped chart stays in document flow (including pointer
tooltips); detail/header density reduced, history scroll internal. Explicit
chart bounds and visible points are checked rather than hiding overflow.
