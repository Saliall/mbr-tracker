# MBR Tracker 0.3.0-alpha.20

- Actual tournament financial results from PokerCraft Tournament Summary: full participation cost including fees, total payouts, profit, weighted ROI and average profit per completed tournament.
- Overview adds signed ROI and a compact by-buy-in financial table with coverage.
- Graphs adds actual cumulative tournament profit in USD, independent of hand-stage and hand-event filters. Dates and buy-in apply at whole-tournament level.
- Existing databases remain compatible. Import the original tournament summaries again to enrich existing histories; no need to reimport hands or recompute equity.
- Missing or conflicting monetary fields are not treated as zero. The explicit total payout is not increased by a second bounty calculation.
- Existing chip/BB graphs, EV, behavioral statistics, replay, filters and updater remain unchanged.
