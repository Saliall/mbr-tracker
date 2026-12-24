"""Defined zero is not a stand-in for an empty sample of hands."""
from contextlib import closing

import pytest

import store
from explorer import explore
from tests.fixtures import walk


@pytest.mark.parametrize("view", ["overview", "graph", "profile", "legacy"])
def test_empty_rate_is_undefined_but_observed_zero_is_real(tmp_path, view):
    with closing(store.connect(":memory:")) as c:
        data = tmp_path / "hands.txt"
        data.write_text(walk(), encoding="utf-8")
        store.import_paths(c, [data])
        def result(position):
            if view == "legacy":
                return store.report(c, position=position)[0]
            options = {"graph_only": True} if view == "graph" else {"profile_only": True} if view == "profile" else {}
            return explore(c, {"stage": "rush", "position": position, **options})["summary"]
        absent = result("UTG")
        assert absent["n"] == 0
        assert absent["bb100"] is None and absent["evbb100"] is None
        # A true zero is observable even if the sample is small.
        c.execute("UPDATE hands SET net=0,ev=0")
        present = result("BB")
        assert present["n"] == 1
        assert present["bb100"] == present["evbb100"] == 0
