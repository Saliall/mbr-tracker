"""Different payloads must have identically classified boundaries and results."""
from contextlib import closing

import pytest

import store
from core import parse
from decision_state import decisions
from explorer import explore
from tools.representative import PROFILES, synthetic


@pytest.mark.parametrize("profile", list(PROFILES))
def test_profile_has_legal_stacks_and_supported_decision_archive(profile):
    for i, kind in enumerate(PROFILES[profile], 1):
        raw=synthetic(i,profile)
        h=parse(raw)
        assert sum(p.paid for p in h.players.values()) == sum(p.won for p in h.players.values())
        assert all(0 <= p.paid <= p.stack for p in h.players.values())
        assert bool(decisions(raw)) == (kind != "walk")
        assert h.stage in ("final","rush")


def test_graph_workspace_narrow_response_retains_all_chart_results(tmp_path):
    source=tmp_path/"archive.txt"
    source.write_text("\n".join(synthetic(i) for i in range(1,151)),encoding="utf-8")
    with closing(store.connect(tmp_path/"local.db")) as c:
        counts,errors=store.import_paths(c,[source])
        assert counts=={"final":74,"rush":76} and not errors
        for stage in ("rush","final"):
            for chips in (False,True):
                for scope in ({},{"buyin":"1"},{"date_to":"2026/06/01"},{"chosen":["BB"]}):
                    request=dict(scope,stage=stage,chips=chips,breakdown=True)
                    compiled=explore(c,request)
                    fast=explore(c,dict(request,graph_only=True))
                    assert not fast["stats"]
                    assert all(not row["facts"] for row in fast["positions"])
                    assert {k:v for k,v in compiled.items() if k not in ("positions","stats")} == {
                        k:v for k,v in fast.items() if k not in ("positions","stats")}
                    split=fast["breakdown"]
                    for (_, net,_),sd,ns,unk in zip(fast["graph"],split["showdown"],split["non_showdown"],split["unknown"],strict=True):
                        assert sd+ns+unk == pytest.approx(net)
