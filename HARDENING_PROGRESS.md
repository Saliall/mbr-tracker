# Engineering Hardening Completion · alpha.3

## Authoritative checkpoint
- The advancing, non-forced [last-confirmed ref](https://github.com/Saliall/mbr-tracker/tree/dot/hardening-completion-work/last-confirmed) points to the exact latest successful integration SHA. It only advances after both Windows jobs succeed and the artifact is present. It does not point to a later journal commit.
- Confirmed at the time of this journal edit: `dd2e7a4ac28fd5906be3ec550b1bc5a908b9df4e` (final alpha.3), [green Windows CI](https://github.com/Saliall/mbr-tracker/actions/runs/50518172349), [Windows artifact](https://github.com/Saliall/mbr-tracker/actions/runs/50518172349/artifacts/17321831738). This runtime SHA and the last-confirmed ref agree; the post-verification journal's commit is not a new binary candidate.
- Candidate: HEAD of `dot/engineering-hardening-completion` if different from the last-confirmed ref. Before resuming compare them, then read the exact SHA's [PR #8 checks](https://github.com/Saliall/mbr-tracker/pull/8/checks), and keep verified versus candidate artifacts separate.
- Active branch: `dot/hardening-completion-work/integration`. Separate reviewable checkpoints: baseline, recovery, native-soak, reports, math-regression, resumable-review and diagnostics.
- Current combined work has independent synthetic unit and UI verification; see COMPLETION_STATUS.md and the measurements. The packages are not declared confirmed until Windows CI succeeds for the candidate SHA.
- Restoration: fetch both refs; create a new worktree at the last-confirmed ref, use documented dev requirements and run `python tools/hardening_verify.py full`. To inspect unfinished work check out the integration work ref separately. Do not force-push any existing branch.
- Next: use the confirmed SHA if follow-up is authorized. Re-profile million-hand Positions (12.18 s median) and distinguish preserved allocator memory from a steady long-term slope using a longer Windows Qt soak. No outstanding binary candidate.

---

# Engineering hardening · 0.3.0-alpha.2
Starting SHA: `7b21304aa9b43accb8ab4ccda7cdee86c1da8f54` (PR #6).
Last confirmed runnable checkpoint: that same SHA, [Windows CI](https://github.com/Saliall/mbr-tracker/actions/runs/50508715161).
Integration: `dot/engineering-hardening`; active work: `dot/hardening-work/baseline`.
Stage: 0 (baseline); baseline reproduction pending. This is a recovery-only checkpoint.
No runtime edits, no database writes outside synthetic fixtures. Original PRs and artifacts are protected.

Resume by fetching both refs, inspecting `git log` and this file on the active
work ref, then making an isolated worktree. Compare the integration SHA against
Actions before treating it as runnable. Pinned dependencies: `npm ci`,
`python -m pip install -r requirements-dev.txt`; compile the native library per
README. Then run Ruff, adapter and pytest suites, TypeScript, Vite, and both
Chromium smoke scripts. Next: capture reproduced baseline and inspect SQLite
paths, write transactions and fault handling before changing runtime code.

## Stage 0–1 · Baseline and architecture
Source PR and Windows CI verified. Python 3.12.16, SQLite 3.55.0, Node 24.24.0,
GCC 14.2, Linux x86_64 / 9 logical CPUs; pinned npm lock, pytest 9.2.0,
Hypothesis 6.177.1, Ruff 0.17.8. Reproduced 192 pytest + six adapter tests,
Ruff, TypeScript, Vite and both Chromium smoke scripts. The source Windows
native package smoke was green; not a manual GUI check. This change only
adds docs and an opt-in verifier (no runtime change).
Quick/full/long: `python tools/hardening_verify.py quick|full|long`.
Browser tests use Playwright installed separately and synthetic archives.
Next work branch: `dot/hardening-work/data-safety`. First reproduce a bad
ZIP member hiding a later valid member, then force a worker exit during a
SQLite transaction. See ARCHITECTURE_AUDIT.md for boundaries and hypotheses.

## Stage 2 · Data safety (WIP, tests first)
Branch `dot/hardening-work/data-safety`; baseline accepted for unchanged
runtime. Reproducers: corrupt ZIP member between valid hands, unknown/partial
TXT, injected SQLITE_FULL, child exits during SQLite transaction, and catalog
rollback after managed removal. No real archives used. Next: isolate archive
members, stop writes on fatal storage failure, and retain a recovery hardlink
until the catalog commits. Do not integrate this red-test checkpoint.
- WIP: ZIP member errors now stay local, unsupported-only text is reported,
  and fatal SQLite errors stop the batch at the last committed hand. Targeted
  import/crash tests passed; the catalogue-removal rollback test is still red
  on this branch. Next: implement recoverable managed removal.
- Recovery hardlink before unlink; catalogue rollback restores the original,
  and a process exit leaves a validated safety copy with explicit recovery
  message. Existing delete confirmation and external-file protection stay.
  Stage 2 details in STABILITY_RESULTS.md; next: full gate, then promote the
  checked tree and wait for CI before the next stage.
- Full gate reproduced a race in the replay-only browser fixture: Overview
  could render before navigation but the fake bridge replied to explore with
  the wrong contract. Fixed the fixture's response, not the assertions;
  real-backend Chromium coverage is unchanged.

## Stage 3 · Background work (WIP)
Last confirmed integration: `1edc11baacd622c898346a78448cafb74fd2080f`,
[Windows CI run 50512969126](https://github.com/Saliall/mbr-tracker/actions/runs/50512969126).
Stage 2 has green Windows build/package smoke and verified Linux full gate.
Working branch `dot/hardening-work/queues`: added a bounded FIFO with cooperative
read cancellation and uncancellable durable writes. Three standalone tests
pass. It is not connected to Qt yet. Next: connect the Qt bridge and React
read effects and run the complete gate. No production data was used.
- Connected the bounded workers to Qt and browser request lifecycles. Full
  Linux gate: 202 pytest, six adapter checks, Ruff, tsc, Vite and both
  Chromium smoke suites at 1366×768 and 1920×1080.
- SQLite recursive query interrupted and the same connection recovered;
  queued/running cancellation, write drain and exceptions covered. Synthetic
  scheduler soak held depth at 12 and resolved all accepted operations at
  100 / 1,000 / 10,000 attempts. See STABILITY_RESULTS.md.
- Next: confirm this integration candidate in Windows CI, then independently
  validate modeled monetary outcomes and Monte Carlo uncertainty. A native
  Qt end-to-end fixture is still pending; Chromium alone is not that check.

## Stage 7 priority subset · Monetary validation (WIP)
Last confirmed integration: `12e8035e409f3370f6d81283f61750b17ec0c679`,
[Windows CI run 50513510992](https://github.com/Saliall/mbr-tracker/actions/runs/50513510992).
This checkpoint includes stage 3 and has passed Windows build/package smoke.
Active branch `dot/hardening-work/money-validation`. Added independent
terminal fold/call ledger and sampling controls; local oracle tests passed.
Candidate still requires full UI/regression and Windows checks before it is
a confirmed checkpoint. Next: verify end-to-end UI labels, promote, then
isolate the Graphs-only optimization on a representative archive.
## Stage 4–5 · Representative data and Graphs (independent work)
This work started from the confirmed queue SHA
`12e8035e409f3370f6d81283f61750b17ec0c679` while the money candidate was
awaiting CI. Branch `dot/hardening-work/graphs`; data and exact chart
equivalence tests checked on synthetic fixtures only. Same-environment
A/B benchmark 10k/50k/100k; on 100k Final graph median 1.94 s to 0.71 s.
See PERFORMANCE_COMPARISON.md for methodology and remaining measurements.
Next: recheck on the confirmed money snapshot before integrating.

## Stage 9 / 11 · Packaging checkpoint (independent work)
`dot/hardening-work/windows-package` starts from the confirmed queue
checkpoint while other candidates run CI. Target UI version 0.3.0-alpha.2,
with packaged native math smoke and an additional real Qt scenario.
Standalone local full gate and Linux Qt source smoke passed. Windows
Unicode/cwd/PATH behavior remains a candidate until Actions finishes.
Next: validate this snapshot together with confirmed mathematical and
Graphs changes, then check both Windows jobs and retain the new artifact.

## Alpha.2 integration candidate
Last confirmed Windows CI integration before this candidate:
`35d1904eb551856bf6caa9d42fc5a5d8ca6740c2`,
[Windows CI run 50513924789](https://github.com/Saliall/mbr-tracker/actions/runs/50513924789).
It includes data safety, bounded work and monetary validation. Both
independent Graphs and versioned packaging stages are now combined on
`dot/hardening-work/alpha2-integration` for one complete final gate.
The standalone stage snapshots are preserved at
`1178bde2915ef2c98d34dd709d0086243918aa96` (Graphs) and
`7e80a64d857534ecd2de06c657d206028cf921a4` (packaging).
No protected branch, release or beta artifact was changed.

To resume: `git fetch origin dot/engineering-hardening`, verify the exact
candidate SHA and both Windows jobs on [PR #7](https://github.com/Saliall/mbr-tracker/pull/7),
then `git worktree add -b dot/hardening-work/next ../mbr-next origin/dot/engineering-hardening`.
If the newest run is not green, replace the last argument with the last
confirmed SHA above. Install pinned dependencies, run the full verifier,
then reproduce the hot Profile/Positions reads on a synthetic mixed 100k
archive. Do not start global Decision Review storage without a tested
per-database identity/version and safe invalidation design.
- Combined gate locally green: 213 pytest, six adapter checks, Ruff,
  TypeScript, Vite, 1366×768 and 1920×1080 Chromium, replay browser suite,
  and real Qt source import/replay/exit on a disposable archive.
- Windows frozen GUI smoke is an explicit new CI gate, distinct from the
  existing DLL/rule package check and from Chromium. If it fails, do not
  present this candidate as the last confirmed build.
- Final additional soak: 10,068 archive-service operations including
  repeated backup/restore, duplicate import, same ID in two databases,
  range/review/stat queries and stale decision rejection, with intact
  final counts, integrity and foreign keys. Monte Carlo now has a
  dedicated in-flight worker cancellation regression.

## Completion: verified recovery checkpoint
A native Database Manager path verifies and restores retained copies under
a new name without switching or deleting anything. Linux packaged-source Qt
smoke really imported, replayed, recovered and switched. Portable tests cover
child exit after unlink, interruption after publishing a restored file,
second-instance exclusion, invalid token, corrupt data and duplicate name.
Next: validate Windows hardlinks through the real packaged CI smoke, then run
native Qt soak and measure report computations separately.

The integrated Windows smoke already passed true import, replay, recovery,
base switch and analysis cancellation. A later Chromium check found
displayed bulk results needed clearing when analyst assumptions were changed;
the next candidate adds that scope guard. The 10k native run is recorded in
STABILITY_RESULTS.md. Continue to verify the newest candidate SHA separately.

## Completion measurement checkpoint
The exact 1,000,000 mixed archive is loaded, WAL checkpointed, and query
benchmark is running against this actual snapshot. Generation progress,
file bytes and import timings are in PERFORMANCE_COMPARISON.md. The measured
500k snapshot remains a separate datum. The 200-round idle/allocator
follow-up is recorded in STABILITY_RESULTS.md; it does not claim no leaks.
The candidate after UI assumption invalidation is undergoing its own Windows
CI. Use the authoritative last-confirmed ref, not this journal's own SHA.

## Completion acceptance
The final Windows and Linux test gates passed and the 100k, 500k and exact
1M benchmarks completed. All results, residual gaps and the next task are
in COMPLETION_STATUS.md and PERFORMANCE_COMPARISON.md. The stable pointer
ref and HARDENING_CHECKPOINT.json identify the packaged runtime; this
later documentation commit does not masquerade as a newly tested binary.
