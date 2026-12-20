# alpha.14 UI & UX refinement

Base: 4296d8dcfa8b804611115492e99a5fd64f3962e0 (PR #18). Independent branch dot/alpha14, no main merge.
- [ ] Baseline and comparison screenshots.
- [ ] Secondary navigation, non-showdown BB/100 from existing BB graph snapshot, compact profile.
- [ ] Replay presentation: split visible bets/antes and collected pot without double counting; preserve original total, display recorded returns/awards/layers; fit actual viewport, preserve filters and controls.
- [ ] Regression and visual tests (RU/EN, three sizes, effective scaled clients); inspect screenshots.
- [ ] Native Windows EXE / update rollback / release gates; consolidated review ZIP.
No changes to storage, import, maths, statistics definitions, or legacy updater.

- Exact base confirmed PR #18 and local source SHA. Baseline Python 325 passed (one pre-existing concurrent catalogue warning); Vite built.
- Independent original archive regression: 3,527 hands (2,320 Rush / 1,207 Final), 136 summaries, zero errors, quick_check ok. All 17 table/overview/profile/graph/filter/popup/matrix fingerprints identical; no private data committed. Non-showdown BB/100 on full archive: Rush +2.2752514368; Final -4.1049433858.
- Native Linux Qt layout iteration demonstrated baseline controls below viewport and new fixed controls. Effective 150% viewport still showed table clipping; refined compact controls rail for short clients. Final verification pending.
- Restored the existing title/accessibility contract on secondary navigation links after native regression smoke identified the missing Decision Analysis title selector. No bypass of previous tests.
- Linux source Qt native regression passed (import, backup recovery, database switch, replay and analysis return, ICM test, graph slice, profile popup round trip, RU switch; 22.572 sec). 82 native Qt screenshots and viewport/partition checks passed; 125%/150% equivalent logical views checked. Linux baseline native Qt reported playback at y=726..763 on a 656px client; candidate controls remain inside the client. Standalone Chromium launch unavailable in this container; native QWebEngine was used instead.
- Full Python 327 passed before the final layer-specific test was added; focused hand replay suite 15/15 passed (3 new regression tests). Adapter 6/6, Ruff, TypeScript, Vite and localization passed before the version label correction.
- UI version is now read from package.json, avoiding stale version text in Settings.
- Visual comparison at the same 1342×704 logical client revealed the original short-height 22px rows could be denser than an unconditional 29px target. Use 22px when no sample and 26px when counts need two lines; retain 13px values. Widen postflop area, label RFI/open shove/limp/iso as “Entering pot & isolation” without changing grouping or definitions.
