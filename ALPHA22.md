# Alpha.22: Behavior and context correction
Base: b9a8696be654dfe592b0b7bb93c0f852a62e034c (alpha.21).
Scope: no changes to equity, pot accounting, finances, session grouping,
import pipeline, replayer, updater or original action storage.

| Requirement | Status / verification |
|---|---|
| Cold Call | Fixed: first raise, no previous voluntary contribution, call due, another opponent after Hero before original raiser can legally re-raise. Counts hits/opps; closing calls excluded. |
| Preflop grouping | Fixed: opener axis no longer secretly applies the first-in/direct predicate. Explicit direct and sizing filters retain their narrower semantics. Separate decision-aggressor axis attributes 3bet, squeeze, 4bet and responses to prefix raise count; missing/unsupported context is unknown, never discarded. |
| Push response context | Existing direct-push ledger already excludes a third live pot claimant. New pusher position and effective starting stack come from that actor, not the table-wide max. General Call push remains multiway-capable. |
| Postflop position | Shared ordered-prefix active contexts for tactical projection and quick/advanced positional filters. Original-wager responses retain context until obligations close; subsequent trade excludes all-in players. Pot participants not redefined. |
| Fast Fold | Existing ordered action histories conform; synthetic BTN fold in unopened, opened and 3bet pots counts opportunities according to prior actions. On 3527 original histories no first-round action inversion relative to BB-clockwise order; no distinct physical click timestamps. No parser reordering. |
| Protective semantics | No forced technical checks in legal opportunity or action-share counts; free legal fold in unbet CBet sample counts opportunity and non-bet in both projections. Explicit showdown evidence or closed full river needed if multiple players remain. Unconfirmed showdown goes to unclassified, not NSD. |
| Dead Button | Not observed: zero empty dealer-button seats in 3527 original histories. No format expansion. |
| Role stack coverage | Absent role excluded, ambiguity (-3) distinct from unknown stack (-1). Relevant sample denominator and original coverage displayed. Empty cells select whole relevant scope for results graphs/history. |
| Tooltip | Shared viewport-fixed portal, pointer and keyboard support, positioning above/below, no layout change. |
| Frequency | Shared locale-aware formatter; positive below displayed precision shows a less-than value, precise zero distinct from no opportunities. |

DB analysis version 7: atomic replacement of complete ledger and Final context
from stored raw histories, no equity recomputation for v4–v6. For a populated
persistent v6 database create a verified independent sibling snapshot
`<database>.pre-alpha22-v6-<random>.sqlite3` before changing the version.
If migration or disk backup fails, no new ledger commits. Restore that snapshot
under a different name for alpha.21 rollback; alpha.21 rejects v7 in database
manager. Original v6 data remains unchanged by derivation except stats/context.
Existing older historical migrations retain their prior equity-rebuild path
where required. The original archive is private; only aggregate evidence in
the separately delivered report. No large benchmarks or expanded campaign.

Follow-up regression: a new side wager after a short all-in uses the two
still-active players, while the raise responding to the original shove retains
its three-way context. Direct-shove position/depth breakdown includes only
hands with direct-shove opportunities (not a misleading count of all archive
hands); pressure metrics keep their distinct table-wide stack band.
A three-hand financial result check proves SD + NSD + unclassified = Net
(40 chips, 2 BB); each category contains exactly one hand.
