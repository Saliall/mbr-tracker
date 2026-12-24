"""Non-destructive semantic mutation checks. Uses verified tagged working tree on PYTHONPATH."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
MUTANTS=[
    ("original-bettor-reraise-is-direct","core.py",
     "if not street_raised and price>0 and flop_bettor","if price>0 and flop_bettor",
     "tests/test_audit_poker_cbet.py::test_original_cbet_not_reopened_by_reraise[1-5-rush]"),
    ("reborn-wager-in-tactical-report","cbet_stats.py",
     "if st and not raised and k in REACTIONS","if st and k in REACTIONS",
     "tests/test_audit_poker_cbet.py::test_reraise_cannot_restore_an_original_wager_for_new_responders[5-rush]"),
    ("dead-ante-treated-as-live","decision_state.py",
     'if kind != "the ante" and not refund_is_ante:', 'if kind != "the ante":',
     "tests/test_audit_poker_prefix.py::test_forced_ante_and_nominal_call_do_not_invent_an_analysable_decision"),
    ("unknown-short-table-gains-stats","audit_cbet_repair.py",
     "WHERE stage IN ('rush','final') AND instr", "WHERE instr",
     "tests/test_audit_poker_cbet.py::test_unclassified_short_table_keeps_no_analytical_ledger"),
]


def run():
    result=[]
    with tempfile.TemporaryDirectory() as d:
        for name,filename,before,after,case in MUTANTS:
            tree=Path(d)/name;tree.mkdir()
            # Symlink every read-only input except the mutated source; pytest
            # imports from the isolated tree as our subprocess's working directory.
            for f in ROOT.iterdir():
                if f.name not in (filename,"__pycache__",".git",".pytest_cache",".ruff_cache","node_modules"):
                    (tree/f.name).symlink_to(f,target_is_directory=f.is_dir())
            src=(ROOT/filename).read_text()
            if src.count(before)!=1: raise RuntimeError("mutation site changed: "+name)
            (tree/filename).write_text(src.replace(before,after))
            # Import mutant explicitly before pytest can add the tests' real root.
            script=("import sys,pytest,importlib.util; from pathlib import Path; p=Path(sys.argv[1]); "
                    "s=importlib.util.spec_from_file_location(p.stem,p); m=importlib.util.module_from_spec(s); "
                    "sys.modules[p.stem]=m; s.loader.exec_module(m); "
                    "raise SystemExit(pytest.main(['-q','--override-ini=pythonpath=',sys.argv[2]]))")
            env={**os.environ,"PYTHONPATH":str(tree),"PYTHONDONTWRITEBYTECODE":"1"}
            p=subprocess.run([sys.executable,"-c",script,filename,case],cwd=tree,env=env,
                             capture_output=True,text=True)
            killed=p.returncode==1 and "1 failed" in p.stdout and "AssertionError" in p.stdout
            result.append(dict(mutant=name,assertion_failed=killed))
            if not killed:
                print(p.stdout,p.stderr,file=sys.stderr)
    return result


if __name__=="__main__":
    r=run();print(json.dumps(r,indent=2));sys.exit(not all(x["assertion_failed"] for x in r))
