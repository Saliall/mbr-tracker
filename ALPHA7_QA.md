# Alpha.7: shared hand research
Base: alpha.6 PR #11, Windows package 17350884218, source 2ced6db045e259a39bb90a9fefeddf0885b751c8. Alpha.5 and alpha.6 stay independently downloadable. No merges or official releases.

The research panel applies the same SQL scope before aggregates, ordering and pagination in Overview, Graphs, Positions, Profile, Stat Detail and hand lists. Local seat/position/stat conditions intersect that scope. Time, stack and buy-in cuts are independent; presets store basic and advanced drafts on this device. Choose zero cells to **clear** the starting-hand restriction; select all 169 cells to retain only hands with two explicitly dealt Hero cards. No use of later revelations for starting-hand class. Showdown classes never relabel unknown data. Result limits use chips and EV differences exclude unresolved and partial cases.

Action definitions:
- Opening, limp, 3-bet, 4-bet, squeeze, fold/call opportunities use the existing audited statistics ledger. A call versus an all-in means a call facing a recorded all-in, not necessarily committing Hero's full stack. Hero's preflop all-in tests prefix payments before refunds. Pot labels count one, two or exactly three recorded preflop raises.
- Postflop filters test a street that was dealt and Hero reached, recorded Hero actions, street-specific c-bet labels, or a previous Hero check followed by a raise on that street. Without a street chosen, a matching action can occur on any postflop street.
- Sole opponent position: exactly one other dealt player without a selected street; exactly one other live player entering the selected postflop street otherwise. IP/OOP requires both live players to have a recorded action on that street. Multiway and all-in runouts without decisions are not assigned a relative position.
- Tournament conversion rates are not estimated from filtered single hands. The standalone tournament archive and the Review model remain available and separate. The Graphs hand disclosure follows the global filters, not the graph's visual last-N display window.
- Legacy exact-card/text search and display-only archive filters affect the hand list, not the global stats. Presets are local to the application, not synced or exported.

Existing stored seat/action JSON, ledger indexes and hand indexes are reused. Only relevant predicates expand stored action JSON; there is no per-filter Python history parser or new schema migration. SQL cancellation and generation-key protection remain active. Complex multi-predicate filters can still scan a large archive.

## Manual acceptance
1. Open Positions → Advanced hand filters. Choose AA/AKs, two players, a street and action. Apply. Compare total, rows and Chart scope. Select and clear an individual chip; save and reload a preset.
2. Open one filtered hand. Use Previous/Next as available. Go to a supported Final decision and return to the same list. Verify filters and list sort survive that round trip.
3. In Profile or Positions drill into a stat, switch from Events to Opportunities, and inspect scope instead of expecting identical row counts.
4. Repeat in RU/EN and with an alternate database. Compare range totals including empty samples. Legacy filters and file import remain available.
