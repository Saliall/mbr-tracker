# Windows packaging validation · 0.3.0-alpha.2

This is an isolated PR build, not a release. Legacy Tk updater/version and
release manifest are untouched. Frozen Qt package keeps its native equity
DLL, WebEngine and HTML bundle, and versioned rules; it writes the
executable SHA256 and uses a versioned per-run artifact name. npm uses its
lock; top-level Python build dependencies are pinned and transitive versions
are recorded in Actions logs. Cross-run byte-reproducibility is not claimed.

## Checks
- `--package-smoke`: frozen native evaluator and packaged ICM/rule resources,
  agreement between the runtime version and package.json.
- `--qt-smoke <JSON> <PokerCraft fixture>`: real Qt window with local HTML,
  real QWebChannel and queue, import one synthetic archived hand into a
  fresh temporary catalogue and open the five-seat graphical replay,
  then exit successfully. On Windows the EXE and fixture use spaces and
  Cyrillic, the working directory is different from the EXE, TEMP/TMP point
  inside the synthetic test directory, and PATH excludes installed Python.
  Linux source offscreen run succeeded with Qt 6.12.1 and the same scenario.
- The smoke is one end-to-end automated scenario. It does not substitute
  for a manual Windows GUI pass, a tested clean machine without installed
  Python, an OS network isolation test, or a soak of Qt WebEngine.
- Actions emits `MBR_TRACKER_UI_SHA256` for the EXE and a separate ZIP digest.
  Verify the candidate commit and both job results on PR #7. Existing builds
  are immutable and can be retrieved from their own run IDs.

## Reproduction on a Windows machine, optionally later
Extract the artifact somewhere separate. Use the included checksum with
`Get-FileHash .\MBRTrackerUI.exe -Algorithm SHA256`. For both smoke flags
supply an absolute output path outside the installation directory. The explicit
Qt smoke entry point overrides LOCALAPPDATA to a temporary directory, so no
real archive is used. See MANUAL_TEST_PLAN.md for a future wider walkthrough.

## Completion checkpoint
The recovery checkpoint built at `5b76bcc5333f0790a807e7126fdefd7ecd611546`
in [run 50516220315](https://github.com/Saliall/mbr-tracker/actions/runs/50516220315)
with [Windows UI artifact](https://github.com/Saliall/mbr-tracker/actions/runs/50516220315/artifacts/17321172662).
It verified the actual Windows hardlink, detached recovery, database switch,
import, replay and clean close using the packaged Qt app. The final candidate
also gates on canceling a Final calculation. Use the forward-only confirmed
ref and the final candidate CI to distinguish them; no clean offline Windows
installation test or manual GUI test is implied.

## Final alpha.3 Windows confirmation
`dd2e7a4ac28fd5906be3ec550b1bc5a908b9df4e` · [CI #50518172349](https://github.com/Saliall/mbr-tracker/actions/runs/50518172349)
· [Windows EXE archive](https://github.com/Saliall/mbr-tracker/actions/runs/50518172349/artifacts/17321831738).
Both Windows jobs passed; 236 pytest passed, one POSIX-specific symlink test
skipped as designed. Linux full suite: 237 passed, no skips; six adapter
tests, Ruff, tsc, Vite, 1366×768 and 1920×1080 Chromium, real Qt smoke.
The Windows packaged run took 10.42 s for one onefile process with native
Qt, WebChannel, import, replay, independent recovered copy, active-base switch
and canceled Final range analysis; internal scenario 1.28 s. It ran from
a path with spaces and Cyrillic, another working directory and PATH without
Python. This is not a clean Windows machine without installed Python or an
offline OS-network-blocked test.
EXE SHA256: `314dc79166915b7e1d9c1b85919e680897f9b7c505071529fd52ef08e91f2a8f`.
ZIP SHA256: `87d7e47d3fd05ec34b489a946b07e6e4696b5518da28f0cede94981f6156b009`.
The original alpha.2, recovery and combined intermediate artifact remain
unmodified; no official release or merge. This journal postdates the binary.

Retained intermediate EXE checksums:
- Recovery run 50516220315: `792d6624cee873f21fd47e37b174285a860e8b4e318f1ac138376ff3c80482ab`.
- Combined run 50517724963: `19d0756494250030cd8f1d51a602d34ae1cdfc57e1add8946b0351b632d3b02f`.
