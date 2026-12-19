"""One reproducible gate. Existing suites use temporary synthetic archives."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def run(*args, env=None):
    cmd = [shutil.which(args[0]) or args[0], *args[1:]]
    print("+", *args, flush=True)
    subprocess.run(cmd, check=True, cwd=ROOT, env=env)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("level", choices=("quick", "full", "long"))
    parser.add_argument("--target", nargs="*", default=[])
    args = parser.parse_args()
    py = sys.executable
    native = ROOT / ("equity.dll" if os.name == "nt" else "equity.so")
    if not native.exists():
        if os.name == "nt":
            parser.error("Build equity.dll with the MSVC command in README first.")
        run("g++", "-O3", "-std=c++17", "-shared", "-fPIC", "equity.cpp", "-o", "equity.so")
    run(py, "-m", "ruff", "check", ".")
    run(py, "-m", "ruff", "check", "--select", "E9,F", "tests", "tools", "scripts")
    run(py, "-m", "unittest", "-q", "test_adapter")
    tests = args.target if args.level == "quick" and args.target else (
        ["test_core.py", "tests/test_database_manager.py", "tests/test_night_analyzer.py"]
        if args.level == "quick" else [])
    run(py, "-m", "pytest", "--benchmark-disable", *tests)
    run("npm", "run", "typecheck")
    run("npm", "run", "build")
    if args.level != "quick":
        with tempfile.TemporaryDirectory(prefix="mbr-hardening-ui-") as directory:
            env = dict(os.environ, UI_SCREENSHOTS=os.environ.get("UI_SCREENSHOTS", directory))
            run("node", "tools/check_localization.cjs", env=env)
            run("node", "screens.cjs", env=env)
            run("node", "screens.cjs", env=dict(env, SMOKE_RUSSIAN="1"))
            run("node", "scripts/replay-smoke.cjs", env=env)
    if args.level == "long":
        run(py, "-m", "pytest", "--benchmark-only")
        if (ROOT / "tools/hardening_soak.py").exists():
            run(py, "-m", "tools.hardening_soak", "--operations", "1000")
        if (ROOT / "tools/hardening_archive_soak.py").exists():
            run(py, "-m", "tools.hardening_archive_soak", "--rounds", "100")


if __name__ == "__main__":
    main()
