# Alpha.12 — Windows update checkpoints
Base: alpha.11 PR #16, 101803ee2f65f7b13951bfd0b8677da8249e82b7. Keep main, alpha.11, legacy Tk updater and all existing artifacts untouched.

1. Release trust boundary and streaming download: pin the public repository, explicit channel and asset, use GitHub REST-hosted SHA-256 over verified HTTPS, fail closed. No token in the app.
2. Installation: stage beside the EXE, use a separate helper process, atomic replacement and retained previous binary; gate database writes at confirmation and shutdown. Confirm real Qt startup before keeping the new binary.
3. Settings: compact UI, asynchronous checks outside database workers, persistent application profile independent of PyInstaller paths. SQLite, catalog and analysis formats unchanged.
4. Test isolated packaged Windows EXEs, then publish an Alpha prerelease only from the dedicated release ref after all mandatory jobs pass. One audit ZIP, EXE link separately.

- Phase 1: Release discovery, size/digest checks and staged download verified (4 cases). Repository is public; no client credentials.

- Phase 2: atomic binary replacement, interrupted journal recovery, retained backup, and worker gating verified (7 cases total).

- Phase 3: integrated nonblocking Qt bridge, explicit confirmation, restart readiness and stable storage. Linux Qt real smoke, TypeScript and Vite passed.

- Phase 4: CI fixture drives packaged predecessor, replacement, recovery and release branch publication gates. Windows verification must be green before publishing.

- Phase 5: low-space refusal and scoped cleanup (only updater-owned files) are tested. Windows CI validates the real old/new EXEs; Linux Qt additionally checks persistent profile.

- Phase 6: a real HTTP truncated-response exception now lands in the retryable download-error state. 10 updater tests passed locally.

- Phase 7: legacy wide Windows Qt smoke timed out before producing diagnostics. Restore its isolated ephemeral profile, record native milestones, and keep the real persistent profile under the separate updater E2E test.

- Phase 8: Windows packaged replacement and restart reached the data check. The test originally compared the Windows CRLF-imported fixture with its LF Python literal. It now compares the database raw bytes and schema before and after, and exercises the manual rollback button separately.
