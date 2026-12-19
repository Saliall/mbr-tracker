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

## Confirmed artifact record (work branch; does not alter the built commit)
- SHA `dcf006098312256fa228ad427cb18e4ef0d1ac83`, [run 50514545473](https://github.com/Saliall/mbr-tracker/actions/runs/50514545473),
  Windows build and UI jobs succeeded. Windows pytest: 214 passed.
- [Windows alpha.2](https://github.com/Saliall/mbr-tracker/actions/runs/50514545473/artifacts/17321050298)
  ZIP 223,860,856 bytes; runner scheduled removal on 2027-03-19.
- EXE SHA256: `301fe7672ea93dae418b0e0b8903d7292dc4484caa5d95205446022e83fc4fe0`.
- ZIP SHA256 (GitHub artifact metadata):
  `3132f99c118dff7e04046be1d61260d2ced4fd6a3e97aeba0ca1a27f8a2d8a4c`.
- Verified DLL, rules/model and equity; real packaged Qt fixture passed
  from the Cyrillic path with another CWD and PATH excluding Python.
  One Windows runner cold end-to-end attempt took 10.70 s including
  PyInstaller extraction and clean exit; in-process Qt scenario took 0.779 s.
  Not a manual Windows check, no real user archive, no timing distribution.
