# Alpha.6: archived-hand replayer
Base and rollback: alpha.5 PR #10 at 1d719fd02faa8ab213e3443dcfb762dc47680738.
The existing alpha.5 artifact is independent of this branch. No merge or release publication.
No user database, saved archive, or schema change in alpha.6.

- Replayer: fixed bottom Hero, 2–9 recorded seats, four consistent suits, street jumps, timer playback (0.5×–2×), Home/End/Left/Right/Space outside interactive controls. Track pot, bets, public showdown and recorded returns/collections; distinguish combined pot from pre-award calculated layer totals. No guessed pot-to-winner mapping. Rewind renders detached historical frames.
- Pre-action analytics: only validated Hero anchor actions. Display heads-up pot odds after return of unmatched excess as chip break-even price; hide if multiway is ambiguous. SPR is current effective chips behind / current pot with exactly two remaining. Action size is actual new chips / pot before action, not the raise-to amount.
- Shown-hand equity uses both explicitly shown hands, only on the final replay frame, with exact native postflop all-in lock board. No inferred cards or preflop/multiway known-card equity in the replayer. Separate user-entered Final range in the existing Decision Analyzer, with its normal ICM/bounty safeguards; no archive suffix passed to calculations.
- From the history table, Previous/Next traverse the full sorted/filtered request, including page boundaries; bare hand-ID lookups do not invent a selection. Return from Analysis restores the replay anchor. Source Positions / Profile / Hands are kept mounted while inspecting, until filters or database change.
- A complete but engine-incompatible history may use recorded-only playback; missing/unreconcilable accounting is an error, not a fictional replay.

## Manual acceptance
1. Open a Rush hand from a sorted history page. Toggle chips/BB and take two steps; rewind to start and verify that payments and known cards disappear with the frame. Play at 2× and pause.
2. Open short-handed Final from its list. Jump to the river and scrub toward a return, multiple recorded collections or a split. No hole cards of opponents should be shown before the archive's final reveal step.
3. On a supported Final hand choose the marked decision, open Analyzer, enter your own range, then go back. Verify the street/action and return to the original filtered list. Try the navigation across a history page boundary. An unsupported hand should give a reason; no rule table is guessed.
4. Switch databases with the same BR ID and then switch the interface language. Verify no information from the preceding archive leaks.
