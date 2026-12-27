"""Run the standard Qt scenario while a real Strategy Lab archive opens slowly.

Only the test process and its disposable --qt-smoke profile are affected. To run
against an older checkout, pass --source <path>; the module must come from there.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--child", nargs=2, metavar=("RESULT", "FIXTURE"), help=argparse.SUPPRESS)
    options = parser.parse_args()
    base = options.source.resolve()
    sys.path.insert(0, str(base))
    if options.child:
        import time
        import strategy_lab
        import desktop
        real = strategy_lab.command
        def delayed(path, payload, *args, **kwargs):
            if payload.get("action") == "list":
                time.sleep(1.5)
            return real(path, payload, *args, **kwargs)
        strategy_lab.command = delayed
        sys.argv = [str(base / "desktop.py"), "--qt-smoke", *options.child]
        return desktop.cli()
    from tests.fixtures import walk
    with tempfile.TemporaryDirectory() as work:
        result, fixture = (Path(work) / name for name in ("result.json", "fixture.txt"))
        fixture.write_text(walk(871), encoding="utf-8")
        env = dict(os.environ, QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu")
        if sys.platform.startswith("linux") and not env.get("DISPLAY"):
            env.update(QT_QPA_PLATFORM="offscreen", QTWEBENGINE_DISABLE_SANDBOX="1")
        try:
            proc = subprocess.run([sys.executable, __file__, "--source", str(base),
                                   "--child", str(result), str(fixture)],
                                  cwd=base, env=env, timeout=40)
        finally:
            trace = Path(str(result) + ".trace")
            if trace.exists():
                print(trace.read_text("utf-8"), flush=True)
        if proc.returncode:
            return proc.returncode
        data = json.loads(result.read_text("utf-8"))
        assert data["integrated_labs_verified"] and data["profile_popup_round_trip"], data
        print("PASS Qt slow real library open:", data["scenario_seconds"], "seconds")
        return 0

if __name__ == "__main__":
    raise SystemExit(main())
