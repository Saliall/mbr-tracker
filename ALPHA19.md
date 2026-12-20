# Alpha.19 — Visual Polish

Base: exact published alpha.18.1 commit `632c3add77d59a4cf2c7ceb1b109980d80796479`. No merge.

A narrowly scoped presentation layer defines the requested palette for analytical screens. Existing chart series, plotted values and graph layout, replay stylesheet, hand matrices, statistics definitions, filters, ranges, positions/stacks data, parser, database schema, imports, EV and updater source are unchanged. Only the release version, frontend styles/presentation markup and the focused visual CI harness change.

- Global filter strip, applied/draft state, local filters, navigation selection, panels and textual hierarchy use consistent surface and text tokens. Sign colors remain green/red/neutral; chart line colors are unchanged.
- Table headers, alternating rows, hover, totals and aligned tabular numbers have higher visual contrast. Position and stack column dividers follow visible semantic groups, including user-selected columns; no change to sorting or drilldown.
- Profile keeps its two columns and 14 buttons in the original stage-specific order; the labels Preflop, Postflop and Results distinguish the existing groups without changing popup IDs or controls. Popups use distinct headers, filters, tabs and totals.
- Rush → Final uses existing values and exact same display order, grouped into transition, carry/start stacks and coverage. Responsive six-column/three-column layout uses width more efficiently. No change to the alpha.18.1 entry-recovery rule.

## Verification scope
Same five-hand synthetic fixture and a five-hand short-Final fixture captured before/after using actual local Qt/WebEngine at a 1366-class logical size. Focused visual inspection covers both stages, overview, positions, profile, three popup groups, active filter, Rush → Final and both localizations on Flow. Existing Windows CI runs unchanged standard checks and a small actual packaged visual pass at 100% and 150%. The alpha.18-only large import, updater, paired benchmarks and extensive layout checks are not enabled for alpha.19. No real archives used, no additional mathematical fingerprints, load benchmarks, upgrade or recovery campaigns. Published artifact must come directly from the green alpha.19 CI (no rebuilding or overwriting).

Visual QA on the first packaged candidate revealed a legacy 901–1100px sidebar rule hiding all h3 headings, including analytical group titles. Narrow scoped display override restores only the targeted headings; the focused visual checks assert they remain visible. Release only the reverified candidate.
