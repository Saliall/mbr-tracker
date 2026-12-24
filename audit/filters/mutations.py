"""Targeted, in-process negative controls. Never modifies source or private data."""
from contextlib import closing
import inspect
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import explorer
import line_filters
from tests.test_audit_filters_semantics import (test_local_ev_filter_rejects_numerical_fallback,
    test_forced_settlement_is_neither_a_limp_nor_a_decision)
from tests.fixtures import walk
from store import connect,import_paths


def boundary(path):
    src=path/"edge.txt";src.write_text(walk(100,10,20)+walk(101,20,40))
    with closing(connect(":memory:")) as c:
        assert not import_paths(c,[src])[1]
        result=explorer.explore(c,{"stage":"rush","bb_from":20,"bb_to":20,"page":True})
        assert [x["id"] for x in result["rows"]]==["BR100"]


def run():
    import blind_filter
    role=lambda p:test_forced_settlement_is_neither_a_limp_nor_a_decision(p,{"kind":"heroRole","role":"limp"},False)
    size=lambda p:test_forced_settlement_is_neither_a_limp_nor_a_decision(p,{"kind":"line","street":0,"mode":"fragment",
        "steps":[{"who":"hero","action":"calls","min":100,"max":100,"unit":"toChips"}]},True)
    cases=[
        (blind_filter,"posted_bounds","('<=',hi)","('<',hi)",boundary),
        (explorer,"hand_filters","'actual','river','adjusted'","'actual','river','adjusted','partial'",test_local_ev_filter_rejects_numerical_fallback),
        (line_filters,"decode","if s == 0 and not pre_decision:","if False:",role),
        (line_filters,"decode",'if kind == "the ante" or refund_ante:','if kind == "the ante":',size),
    ]
    n=0
    for mod,func,old,new,probe in cases:
        with tempfile.TemporaryDirectory() as work:
            probe(Path(work))
            source=inspect.getsource(getattr(mod,func))
            assert source.count(old)==1
            env=dict(vars(mod))
            exec(compile(source.replace(old,new),"<synthetic audit mutant>","exec"),env)
            with patch.object(mod,func,env[func]):
                try:probe(Path(work))
                except AssertionError:n+=1;print(f"{mod.__name__}.{func}: killed")
                else:raise AssertionError("surviving mutant: "+func)
    print(f"{n}/{len(cases)} killed, original passes all selected probes")


if __name__=="__main__":
    run()
