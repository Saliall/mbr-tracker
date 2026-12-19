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
