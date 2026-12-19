# Alpha.4 recovery journal
- Confirmed starting point: dd2e7a4ac28fd5906be3ec550b1bc5a908b9df4e, [CI](https://github.com/Saliall/mbr-tracker/actions/runs/50518172349), [Windows](https://github.com/Saliall/mbr-tracker/actions/runs/50518172349/artifacts/17321831738).
- [Forward-only confirmed ref](https://github.com/Saliall/mbr-tracker/tree/dot/ux-localization-work/last-confirmed) moves only after Windows checks and an artifact. Candidate is the integration branch head when different.
- Active branch: dot/ux-localization-work/data-import. First priority: reproduce and scope BUG-01 using safe synthetic data. Next, localization, shared stats, Graphs and user workflows; no global replayer rewrite.
- Resume: fetch the named confirmed ref and start an isolated worktree; run `python tools/hardening_verify.py full` with dev requirements and Chromium. Review the current candidate separately. Don't merge or touch previous refs.

## Data stage
Baseline full gate reproduced. Synthetic tests reproduce unclassified 2-max,
then test contextual terminal Rush, contradictory Final, reversed archive
order, detached recovery, zero duplicates and accounting. See DATA_INTEGRITY_ALPHA4.md
for evidence and conservative limits; the historic user's raw hand is not
present as a test fixture. Next: verify the data checkpoint in Windows,
then finish the Russian UI without weakening the analytical limits.

## Integrated alpha.4
- The data stage passed [Windows CI](https://github.com/Saliall/mbr-tracker/actions/runs/50522712107) at `a0a73cfc6e2b7c496596879599ec4322a4527bd8`; [intermediate artifact](https://github.com/Saliall/mbr-tracker/actions/runs/50522712107/artifacts/17323422814). The forward-only confirmation ref is authoritative for newer verified builds.
- Integrated RU/EN, reporting and graph changes, tables, contextual analysis and archive review, based on the verified data stage. Local full checks: 245 pytest, 6 adapter tests, Ruff, TypeScript, Vite, English Chromium workflows at both desktop sizes, separate Russian Chromium workflows and persisted language, replayer smoke, real Qt/WebChannel on Linux with synthetic DB import/replay/recovery/database switch/cancellation.
- Candidate: head of `dot/ux-localization` when it differs from the confirmed ref. Check the CI linked to that exact commit, not a workflow with a similar version name.
- Resume with `tools/hardening_verify.py full` and `python desktop.py --qt-smoke PATH.json SYNTHETIC.txt`; see UX_STATUS.md. Do not copy production histories into Git.
- Visual verification at 1366×768 and 1920×1080 found partially clipped Russian navigation and untranslated history headings. Compact navigation, translated hand fields and table labels, accessibility text and graph help were then checked again.
- The real Linux Qt/WebEngine short soak used synthetic hands across two databases, 87 UI actions, zero JS errors and one analysis cancellation (not a long soak). Qt fixture scripts run English explicitly without changing normal Russian default.
- Measured the same synthetic 100k mixed workload before/after; results and reproduction commands: UX_PERFORMANCE.md.
- Original PokerCraft input was located and validated privately after the first UI checkpoint. Alpha.3's exact unknown classification reproduced, then recovered by matching standalone tournament summary; one stage changed, raw inputs unchanged, 3,527 duplicate-safe records. See DATA_INTEGRITY_ALPHA4.md. A still-ambiguous hand intentionally remains unknown without proof.
- Polished pre-sidecar checkpoint `21978db299ded745655358603f7e826927ae3801`: [Windows CI](https://github.com/Saliall/mbr-tracker/actions/runs/50524312134) and [intermediate artifact](https://github.com/Saliall/mbr-tracker/actions/runs/50524312134/artifacts/17323604211).
- Sidecar work branch: `dot/ux-localization-work/pokercraft-summaries`. 251 local Python tests, 6 adapters, both desktop Chromium locales, real Russian Qt end-to-end import of a synthetic hands-plus-summary ZIP. Next: confirm the new Windows build against the final candidate and record scale benchmarks.

## Verified rollout and evidence
- Sidecar checkpoint `383fd6df65b766da1470176a286d7917e84f4efe` passed [Windows CI](https://github.com/Saliall/mbr-tracker/actions/runs/50524770715), [Windows artifact](https://github.com/Saliall/mbr-tracker/actions/runs/50524770715/artifacts/17324363684). It contains the private-input-proven Rush correction. The actual packaged EXE passed the window, WebChannel, import, replay, recovery, archive switch and cancellation smoke.
- Short-screen layout candidate `38e5aa6ce7d0d24e7b09295d28dc12047b19dd95` adds a 1366×768 viewport assertion for all 169 choices; RU/EN Chromium, replayer, and native Linux Qt rerun passed. This candidate cannot overwrite a confirmed build unless its own exact Windows run and artifact succeed.
- Scope and reproduction: UX_STATUS.md, DATA_INTEGRITY_ALPHA4.md, UX_PERFORMANCE.md. Synthetic 100k and 500k measurements are saved. Next measurement: resume the same labeled mixed archive with a free-space guard, run actual 1M A/B only if the archive reaches exactly 1M.
- Independently checked literal PokerCraft headers: 161 two-seat and 191 three-seat hands both used the 9-max label. The sole literal 2-max case was already proven Rush. Sample is insufficient to promote 2-max to an unconditional rule; see FINAL_TABLE_LABEL_AUDIT.md. No runtime change.
- Confirmed current runtime: `38e5aa6ce7d0d24e7b09295d28dc12047b19dd95`; candidate is the same SHA, verified by [Windows CI](https://github.com/Saliall/mbr-tracker/actions/runs/50525219228) and [Windows artifact](https://github.com/Saliall/mbr-tracker/actions/runs/50525219228/artifacts/17324925981). The forward-only confirmation ref now points to that exact commit (not to this documentation commit).
- EXE SHA-256 `98060391b9a1e3c04b54fa8858d9f836707ee58eed826c9191ca54cad048bcbf`. Artifact ZIP `sha256:0d13a2c00ddb1098e330ba0b1a690c194ebd4645d1cc69ca92c2942918e940ab`. CI really launched the package and verified window, WebChannel, import, replay, recovery, switch and cancellation; no personal Windows device was used.
- [PR #9](https://github.com/Saliall/mbr-tracker/pull/9) ready for review, unmerged; no official release. Remaining performance measurement is independent of the verified build.
- If interrupted, restore code from `dot/ux-localization-work/last-confirmed`; use this verification branch for evidence only. Keep old baseline, builds and PRs unchanged. Next user-facing work is a read-only manual spot check on a copy, not a required step before accepting the build.
- Final performance pass completed on exactly 1,000,000 generated mixed hands. On identical inputs, all three before/after result objects matched, including classified graphs and Positions. No overall speed-up claimed. Scope, timing and restarts are in UX_PERFORMANCE.md and UX_PERFORMANCE_RAW.json. No remaining alpha.4 verification requires modifying the confirmed runtime.
