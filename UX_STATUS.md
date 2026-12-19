# MBR Tracker 0.3.0-alpha.4 — scope and validation

- **BUG-01:** parsed hands no longer disappear from import reporting; explicit audit quantifies unknown and source/hand errors. Only contextual evidence upgrades ambiguous 2-max. Reclassify on a separate checked database copy. See DATA_INTEGRITY_ALPHA4.md for constraints and the synthetic −714 case. The one historically reported unknown hand is not an authenticated original fixture.
- **LOC-01:** Russian by default, English in Settings, persisted across reload; desktop file-picker strings follow that setting. Main screens and dynamic messages are covered by the same message catalogue. Names, canonical positions, PokerCraft text, diagnostic details that have no matching known error, and advanced rules syntax are intentionally not translated.
- **UX-GLOBAL-01:** common, keyboard-focusable stat descriptions, including sample and unknown-value guidance. Technical error payloads can still contain original wording.
- **UX-GLOBAL-02:** numeric grouped metrics replace decorative reporting bars; actual data distributions and progress remain.
- **UX-GLOBAL-03:** archive hand sorting is global before page limits, with missing values last. Tournament lists sort the full filtered response before draw; no server-level pagination redesign.
- **UX-01:** contextual, pre-decision graphical table, decision chooser, 13×13 range, structured rule assumptions, comparison separated by output units. Existing mathematical boundaries remain authoritative.
- **UX-02:** resumable archive review is the primary workflow; advanced preview remains separately accessible. Explicit room/model, cumulative progress, global ordering, jump to replay and workbench. Unsupported candidates carry no invented EV.
- **UX-03 / UX-04:** common Net / All-in EV / Showdown / Non-showdown series, with an explicit unclassified bucket when needed. Shared aggregate math and filters; Overview uses grouped existing stat denominators.
- **UX-05:** compact Positions and global hand archive, cards when known, negative/positive values, native hand replay.
- **UX-06:** Rush-to-Final stages and outcomes, explicit coverage, existing starting stacks grouped as an actual distribution, and tournament drill-down.
- **Stat metrics:** no new inferred poker statistics or formula changes; existing independently validated hits/opportunities are surfaced. No unverified street or steal metrics added. A zero denominator is unavailable, not zero percent.
- **PERF-01:** use the unchanged synthetic mixed generator and identical archive for A/B; no native evaluator, schema or statistical formula rewrite. See the latest review branch and validation evidence for actual sizes. No linear extrapolation.
- **Replayer:** no global rewrite; locale and contextual entry only. Source text remains verbatim.
- **Safety boundaries:** temporary synthetic fixtures only. No official release, no merge, no change to legacy updater, published release manifest, or alpha.3.

## Verification entry point
`python tools/hardening_verify.py full` runs Python—including the existing oracle, differential and property suites—adapters, style, TypeScript, Vite, both locales and replay Chromium smoke. Windows packaging and real EXE smoke run via the existing `Windows alpha` workflow. Compare the exact run SHA with the forward-only confirmed ref in UX_PROGRESS.md.
