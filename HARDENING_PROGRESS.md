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
