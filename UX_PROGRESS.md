# Alpha.4 recovery journal
- Confirmed starting point: dd2e7a4ac28fd5906be3ec550b1bc5a908b9df4e, [CI](https://github.com/Saliall/mbr-tracker/actions/runs/50518172349), [Windows](https://github.com/Saliall/mbr-tracker/actions/runs/50518172349/artifacts/17321831738).
- [Forward-only confirmed ref](https://github.com/Saliall/mbr-tracker/tree/dot/ux-localization-work/last-confirmed) moves only after Windows checks and an artifact. Candidate is the integration branch head when different.
- Active branch: dot/ux-localization-work/data-import. First priority: reproduce and scope BUG-01 using safe synthetic data. Next, localization, shared stats, Graphs and user workflows; no global replayer rewrite.
- Resume: fetch the named confirmed ref and start an isolated worktree; run `python tools/hardening_verify.py full` with dev requirements and Chromium. Review the current candidate separately. Don't merge or touch previous refs.
