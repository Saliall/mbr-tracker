# Optional later handoff · Windows manual verification

These are future manual steps, not completed tests. In all repo/CI checks use
synthetic or explicitly authorized local archives only, not public uploads.

1. Keep the beta EXE and archive backup. Download the overnight CI artifact,
   compare the bundled SHA-256 with Get-FileHash, and unpack it separately.
2. Launch on Windows at 1366×768 first, then 1920×1080. Confirm version,
   database selector and desktop responsiveness. Import TXT/ZIP into a spare
   database, re-import to verify duplicates, back up and restore separately.
3. Switch between two archives containing the same BR ID with different
   cards. Confirm report, graph, replay, matrix and decision scope follow
   the active database. Check filters on switching Rush/Final.
4. Open a Final hand, navigate to the Hero decision and launch analysis.
   Check only already-dealt cards appear. Unsupported multiway/pending
   actions should state why, never show zeros. Compare Fold/Call with a
   user-owned full roster, supplied opponent range, and explicit rules.
5. Check weighting, blockers and empty/split ranges. Test cancelling a long
   calculation; change profile/range and ensure no stale score is reused.
   Compare a sensitivity range; check chip vs USD labels.
6. In Positions and Player Profile: Stats Explorer → Matrix; verify 0% vs
   no sample, pin, delayed tooltip, Esc and card coverage. On Graphs compare
   Net with showdown + non-showdown + unclassified; test chips/BB and zoom.
7. In Decision Review verify no monetary value without assumptions. Score
   only an explicitly chosen scenario and jump to a decision from the table.
   The loss column is a model comparison, not a proven mistake.

## Alpha.2 additions to the optional later walkthrough
- Keep the alpha.1 and beta downloads; check that a2 was extracted separately.
- Close while a synthetic import is running: it must not silently interrupt
  a transaction; close again after it completes. Trigger rapid filter changes
  and confirm a discarded result cannot replace the newest scope.
- Try a malformed member inside ZIP with valid hands before and after it:
  the report should name an error and import the valid hands. Never simulate
  physical power or disk exhaustion on a real archive.
- Confirm Graphs values/filters and BB/Chips did not change; switch Rush/Final.
- On a Monte Carlo comparison, check that partial monetary sampling error
  is separate from equity and does not claim PokerOK rules, future bounty
  or strategy correctness. Independently validate the configured rules.

## Later, when Windows manual testing is wanted (not required now)
Import into a temporary archive, induce a recoverable failure only on a test
copy, verify its separate restored name and unchanged original, then switch.
Run bulk Review without assumptions, pause, reopen, resume saved settings,
and verify a changed range or newly imported hand creates a different job.
Check Settings → Export diagnostics writes a local redacted JSON, then inspect
the charts and profile at 1366×768 and 1920×1080.
