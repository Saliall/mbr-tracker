# MBR Tracker 0.3.0-beta.1-rc.1 (closed beta candidate)

## Product acceptance gates
- Offline post-session analysis; `statistic → matrix → exact hand IDs → floating replayer → return` preserves the selected scope, including Rush/Final, positions, stack, buy-in/BB and filters. Frequency, opportunities and missed-action results are distinct; absence of observations is not 0%.
- Tournament financial results have their own scope and coverage, not a stage-specific hand winrate or an account-wallet total. Never invent absent bounty amounts or imply EV is counterfactual decision advice.
- Import, database catalogue, verified copies and recovery must be safe and understandable. Stable Alpha updater must never downgrade a private RC. No changes to stable channels.
- A candidate is not an approval by a poker operator; consult the applicable room rules before importing or converting histories. [GG Network Security Ecology Policy](https://legal.ggpoker.com/network/security-ecology-policy/). [GG rules for MBR](https://ggpoker.com/poker-games/mystery-battle-royale/) describe bounty on the last Rush hand; this is not a sufficient stage classifier.

## Baseline and integration
Final alpha.25 `b44cd71283768554fe2058c9d09669b918c78218`; independent real archive fix `3ef5900fb159fce96ff7ad1c325df4613f453460` (PR #34). Merge checkpoint `304bd8980bc4f38a0371ed5fad868d7268d68b14`. Analytics `b27e2c95f049119c3868ebf896af58ed64c7d114`; performance `6b8f19b779d66cd88f6ac01dfd09c0790fb5a7f4`, combined `c124c4fe54d5335de53cc96aba8c3b26b41403b7`.

## Real archived-data verification (independent QA, local, no source histories published)
- Small archive: 3527 unique hands, 136 tournament summaries; independent raw-derived ID, stage, per-hand net matched; costs $136, payouts $151.13. RFI BTN Rush 154/215, Final 68/123. 169 matrix classes, 72 ID selections, 23 replayer opens. In original global `Flop + Hero bets + IP` 136 vs true 135 Rush and 36 vs true 35 Final. Patched exact sets 135/59 (IP/OOP Rush), 35/16 Final.
- Large clean import of combined baseline: 104937/104937, 69449 Rush, 35488 Final, 0 unknown/rejected/duplicate, 4006 summaries; 83 short-stage hands (37 toward Final, 46 confirmed bust). Raw independent individual net, tournament membership, stage and ID set match. Costs $4005.25, payouts $4490.16, net +$484.91 based on summaries, not wallet balance. Real nominal counts $1: 104920; $0.25: 17; remaining supported denominations verified with synthetic controls only.
- Correct event correlation for flop bet and IP/OOP: baseline included 12/3 false Rush IP/OOP and 11/1 false Final IP/OOP; corrected exact sets Rush IP 3847, OOP 1484; Final IP 1213, OOP 470, no missing or extra IDs. The issue occurred when a later decision had a different position; bind state and action at the same event.
- RFI BTN Rush 4144/6239, Final 1812/3158; BB120–600, effective stack ≥10BB, $1.00 Final 1335/2053. 72 exact ID selections, 61 replayer presentations. These are sample evidence, not proof all future histories are valid.
- Synthetic card formatting `[ As Kd ]` now goes through a shared holding normalization; test exact identity of matrix and drilldown. Stage-specific support for $0.25/$1/$3/$10/$25 and arbitrary $7.50 tested synthetically.
- Performance: 9 warm samples on same machine Linux SQLite 3.55: metadata overview 95.412→12.030 ms; compact Rush shell including overview 97.993→12.472 ms; repeated normalization 4.151→0.007 ms; one-time index build 79.645 ms. Output equality including matrix cells, ordered IDs, actions and amounts across six drilldowns. Not a Windows end-to-end speed measurement.

## Packaging and known limits
Private RC, no Alpha auto-update or public beta release. Keep a backup of data before beta; manual install. No new decision calculator, solver, real-time HUD, commercialisation or licensing. Remaining limitations and packaged acceptance are recorded separately from local checks; no claim of general release readiness before user acceptance.

### Compatibility and safe recovery
- Actual legacy alpha.25 subset encompassing all affected tournaments: 4832 source hands, 132 summaries. Prior import 4831 stored and 79 unknown. Backup checked row-by-row plus integrity_check; migration assigned 79 previously unknown stages, recovered the exact $0.25 summary (financial rows 131→132), preserved stored IDs/raw/net and existing EV, and was idempotent. Explicit archive reimport (not migration inventing a missing hand) added exactly 1 Final, 4831 duplicates, 0 errors; matched clean integrated import.
- Real small archive registered external→standalone copy→restored under a new name: all 3527 ID/digest/stage/net/EV/status entries matched, 136 place and 136 financial records; integrity/FK checks OK and active Main remained unchanged. New synthetic fault tests cover actual os._exit before catalogue commit, rollback on failure and unavailable drive; no silent blank database.

### Integrated implementation
- Operational branch `882716af25c4c038f65363b5ce86a9aa83106ae7`, merged `18c411b21fa9cc6e0a9a36db7adb8fe8565b1dec`: safer catalogue copies and fault recovery, explanatory import/database/upgrade states, RU/EN and updated setup guide. RC manual updates only, without modifying Alpha feed.
- UX: actual pointer activation (not only JavaScript synthetic click) previously could be intercepted by the hover bubble; place the preview outside the originating trigger. Empty-cell hover no longer reuses prior hands, stale queries cannot replace pinned detail, zero-valued known opportunities remain selectable. Scope-specific badges, hand list/preview and replayer refinements verified in real local UI context.

- UI integrated `d1260e718e54103ceaa912154974f39ddff78b51`; independent pointer test identified a second overlay conflict with the pinned matrix. Follow-up fix `755699cea641abbcc3e80f3102d96f89451e1615` restricts hover geometry and delays cancellably; 4688 placement combinations had no overlap. Actual pointer regression is a required independent acceptance step, not inferred from geometry alone.
