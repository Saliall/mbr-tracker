"""Scratch-only mutations. Each named cohort runs on unchanged and mutated source.
Usage: python audit2/qa/mutations.py; synthetic only. A surviving cohort is not a surviving complete suite.
"""
from pathlib import Path
import tempfile
import shutil
import subprocess
import sys
import os,json

R=Path(__file__).resolve().parents[2]
cases=[
    ("tie_secondary_direction","explorer.py","{direction} NULLS LAST, h.id LIMIT","{direction} NULLS LAST, h.id DESC LIMIT",[
      ("stage1-filter-and-integrated",["tests/test_audit_filters_semantics.py","tests/test_audit_integrated.py"]),
      ("legacy-sort",["tests/test_ux_sort.py"]),
      ("new-literal-tied-pages",["audit2/qa/test_sensitivity.py::test_tied_pages_exact_order_and_membership"])]),
    ("partial_cohort_hourly_profit","sessions_analytics.py","if hours and money['total']['count']==info['tournaments'] else None","if hours and money['total']['count'] else None",[
      ("stage1-money-model",["tests/test_audit_math_model.py::test_cash_roi_reconcile_mixed_and_reimport"]),
      ("legacy-sessions",["tests/test_sessions.py"]),
      ("new-zero-vs-unknown",["audit2/qa/test_sensitivity.py::test_closed_session_with_unknown_money_not_zero_or_hourly"])]),
    ("sidepot_ignores_short_stack_cap","ev.py","if n in eligible)","if n in eligible or h.players[n].allin)",[
      ("stage1-ev-river",["tests/test_audit_math_river.py"]),
      ("legacy-mixed-pot",["tests/test_alpha241_mixed_ev.py::test_ambiguous_mixed_keeps_fractional_delta","tests/test_alpha24_audit.py"])]),
    ("split_winner_is_net_profit","core.py","p.mark('WWSF',p.won>0)","p.mark('WWSF',p.won>p.paid)",[
      ("stage1-raw-five",["tests/test_audit_qa_mutants.py"])]),
    ("show_partial_as_exact_filter","explorer.py","h.ev_status IN ('actual','river','adjusted')","h.ev_status IN ('actual','river','adjusted','partial')",[
      ("stage1-ev-filter",["tests/test_audit_filters_semantics.py"])])
]


def run():
    output={}
    with tempfile.TemporaryDirectory() as td:
        d=Path(td)/"tree"
        shutil.copytree(R,d,ignore=shutil.ignore_patterns(".git","node_modules","__pycache__",".hypothesis",".pytest_cache",".ruff_cache","dist","build","*.db","*.sqlite3"))
        for title,filename,old,new,cohorts in cases:
            target=d/filename;source=target.read_text(encoding="utf-8")
            assert source.count(old)==1,(title,source.count(old))
            result={};output[title]=result
            for mutant in (False,True):
                target.write_text(source.replace(old,new) if mutant else source,encoding="utf-8")
                for name,ids in cohorts:
                    p=subprocess.run([sys.executable,"-m","pytest","--benchmark-disable","-q","--tb=line",*ids],cwd=d,
                        capture_output=True,text=True,env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"})
                    lines=p.stdout.strip().splitlines();summary=lines[-1] if lines else p.stderr
                    assert p.returncode in ((0,1) if mutant else (0,)),(name,p.returncode,lines[-10:])
                    assert "ERROR" not in p.stdout and " skipped" not in summary,(name,summary)
                    if p.returncode:
                        assert "failed" in summary and ("AssertionError" in p.stdout or "E   assert " in p.stdout),(name,lines[-9:])
                    result.setdefault(name,{})["mutant" if mutant else "control"]=summary
            target.write_text(source,encoding="utf-8")
    print(json.dumps(output,indent=2))
if __name__=="__main__":run()
