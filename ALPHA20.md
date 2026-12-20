# alpha.20 — Financial Analytics

Base: alpha.19 `9e6c48fb01a8782dfa63afdaa7b64d7143dc8abe`.
Actual results, not a financial decision model. The total participation cost is
the sum of the explicitly labelled USD Buy-in components, including fees and
bounty contribution. The payout is the explicit "You received a total of" field;
no additional bounty is added. A missing, ambiguous or non-USD monetary field
is unavailable; a stated $0 payout is valid. Conflicting known money values
per tournament ID veto financial inclusion. Missing fields can be enriched.

The additive SQLite table stores integer cents, keeps the legacy four-element
finish evidence unchanged, and does not change ANALYSIS_VERSION. Existing
databases lacking the table open normally; it is created idempotently; reimport
the summary files only to enrich them. Full DB backups preserve the table;
whole-tournament copy preserves the summary and financial evidence without
duplicates. Single-hand copies deliberately do not bring in whole-tournament
payouts. The original classification code and stored hand metrics are untouched.

The financial universe is the union of known nonempty hand tournament IDs and
summary IDs (including summaries without hands). Summary date is the start date;
earliest hand date is the fallback for coverage only. Dates are inclusive start,
exclusive end, consistent with the existing UI. Buy-in filtering is numeric
on the tournament's nominal limit. Groups use full cost. Missing or conflicting
financial data are excluded from financial totals, but included in coverage
where the date/limit is known. The money aggregate computes integer-cent
totals and decimal ROI and mean before presentation; no averaging of ROI by limit.
The chart starts at zero and samples accumulated actual profit by completed
tournament start time (ID breaks ties), always retaining the last point. No
monetary EV, showdown or non-showdown decomposition. The financial section
ignores stage and other hand-specific filters.

## Independent original summary audit (private, local)
136 distinct tournament summary files; each full buy-in = $1.00. All 136
"You received a total of" values matched the Hero monetary finish row; 100
explicit zero payouts. The files give total received, not a bounty breakdown.
Independent raw-text Decimal total: cost $136.00, payout $151.13, profit
+$15.13, ROI +11.125%, profit per tournament $0.11125. Tracker matches
all aggregates, 136/136 coverage; 0 → 136 cumulative points end at +$15.13;
re-import identical, integrity_check ok. No original files uploaded to GitHub.

Targeted synthetic tests cover multi-limit weighted ROI, missing and zero
payouts, repeated import, legacy schema enrichment and conflicting values,
date/limit isolation, whole-copy and backup. Standard CI plus a focused packaged
Windows overview/USD chart screenshot check; no large benchmarks, additional
equity or updater campaigns.
