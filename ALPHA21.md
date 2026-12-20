# alpha.21 — Sessions Analytics

Base: alpha.20 `f928ea4ccfb26fadda5dcb5878339ef44560b01f`.
No schema migration, native math, parser, imports, existing stat formulas,
or updater changes. The financial report's existing tournament-level SQL
is factored into a common row reader and aggregation; the results are
unchanged. Session membership uses known tournament IDs in the active DB.

## Definitions

Chronology starts with all distinct tournament IDs from stored histories and
PokerCraft summaries. The dated summary start is preferred when the metadata
agree with available history. For a tournament without a trusted summary,
the earliest recorded hand is an *observed* timestamp, not verified start;
its grouping is provisional. Completely undated tournaments are counted
separately instead of assigned fictitious times. Sort by this timestamp and
ID, then split only when the adjacent difference exceeds the configured
integer threshold (default 30 min, inclusive at exactly 30 min). No midnight
split; the date group is based on the session's first timestamp. Times are
PokerCraft's original wall-clock times; Today/Yesterday labels use the
desktop's local calendar. Archive and calendar include all known dates.

Duration = last recorded hand timestamp minus first actual start **only
when all participating tournaments have verified starts and recorded,
complete timestamp evidence** and no partial-copy marker. It is an observed
duration, not actual last-hand finishing time; missing histories can remain
unobservable. When evidence is incomplete, show the available observation
and mark completeness, with no invented duration or hourly rates. Zero
duration is not an hourly denominator. Profit/hour additionally requires
complete monetary coverage. Financial totals are whole session, all stages.

The backend resolves a selected first-tournament ID and threshold against
the full chronology and restricts every stage graph, statistic and history
query with a parameterized ID set, not a time range. Global hand filters
are not applied in Sessions; the stage toggle affects hand-level stats,
BB/Chips graph and history only. History's existing local filters further
restrict its selection without moving session boundaries. USD uses the
existing financial aggregation and chart, starts at zero and is stage
independent. Known Final rates and probable entry stacks reuse existing
observed-prefix/roster logic; finishing-place denominators include all
consistent tournament summaries (including Rush exits). A finishing place
alone does not establish a Final start. Unknown results remain unknown.

## Targeted tests
Synthetic five-hand/four-tournament archive: adjacent 30 min included,
30 min + 1 second split, less than threshold included, session crosses
midnight; 31-minute threshold combines the two; selection of a later
recorded hand from an earlier session despite overlapping session dates;
financial totals, stage-specific count, ledger and graphs and coverage.
A separate missing-time/summary-only case verifies provisional grouping,
undated separation, no duration and no hourly rates. Reused the three
alpha.20 financial tests because its row reader was shared. Standard CI
and focused packaged Windows session navigation/graph/replay visual check;
no large synthetic archives, original reimports, estimator or updater runs.

## Visual acceptance correction
The first packaged Windows UI check passed functional assertions but manual
inspection found the inherited global navigation `aside` styling constrained
the session list to 70px on 1028px clients. Replaced that semantic element
with a scoped analytical panel, retained sticky/grid behaviour, and added
explicit width/overflow/visible-row assertions. Also grouped the key stats
into three columns on the available mid-width client and labelled Final
entry stacks in chips. Only the new Sessions workspace presentation changed.
