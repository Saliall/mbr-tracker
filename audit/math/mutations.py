"""Plant actual one-line mutations in a scratch COPY. No source tree or real archive is modified."""
from pathlib import Path
import tempfile
import shutil
import subprocess
import sys
import os

R=Path(__file__).resolve().parents[2]
MUTANTS=[
    ("empty-rate","explorer.py","if n and all(r[key] is not None","if (n or True) and all(r[key] is not None","tests/test_audit_math_empty.py"),
    ("cash-divisor","financial.py","Decimal(profit)*100/Decimal(cost)","Decimal(profit)*100/Decimal(payout or 1)","tests/test_audit_math_model.py::test_cash_roi_reconcile_mixed_and_reimport"),
    ("bb-normalization","explorer.py","actual_bb += a / blind","actual_bb += a / (blind + 1)","tests/test_audit_math_model.py::test_per_hand_blinds_not_average_level"),
    ("icm-mass","mbr_math/__init__.py","mass = prob * s[i] / total","mass = prob / len(left)","tests/test_audit_math_model.py::test_icm_exponential_race_oracle"),
    ("collision-mask","night_ranges.py","if used.intersection(pair):","if False and used.intersection(pair):","tests/test_audit_math_model.py::test_weighted_collision_and_split_oracle"),
    ("river-status","ev.py","'river' if river_only(h) else 'unresolved'","'unresolved'","tests/test_audit_math_river.py::test_river_only_unrevealed_cards_do_not_lower_coverage"),
]


def run():
    with tempfile.TemporaryDirectory() as td:
        d=Path(td)
        for src in list(R.glob("*.py"))+[R/"pyproject.toml",R/"preflop_equity.bin"]:
            shutil.copyfile(src,d/src.name)
        for name in ["tests","mbr_math","audit/math"]:
            shutil.copytree(R/name,d/name,ignore=shutil.ignore_patterns("__pycache__"))
        for ext in ["equity.so","equity.dll"]:
            if (R/ext).exists():shutil.copyfile(R/ext,d/ext)
        for name,file,old,new,case in MUTANTS:
            target=d/file;original=target.read_text(encoding="utf-8")
            assert original.count(old)==1, name
            if name=="empty-rate":
                # Keep the mutant well-defined: emulate the previously returned zero.
                mutated=original.replace(" / n\n                if n and all(r[key]", " / (n or 1)\n                if all(r[key]")
            else:mutated=original.replace(old,new)
            assert mutated!=original
            target.write_text(mutated,encoding="utf-8")
            env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"}
            p=subprocess.run([sys.executable,"-m","pytest","--benchmark-disable","-q","--tb=line",case],cwd=d,env=env,capture_output=True,text=True)
            if p.returncode!=1 or "failed" not in p.stdout or "ERROR collecting" in p.stdout:
                raise RuntimeError(f"Undetected or malformed mutant: {name}, status={p.returncode}. {p.stdout[-600:]}")
            print(f"KILLED {name}",flush=True)
            target.write_text(original,encoding="utf-8")


if __name__=="__main__":run()

