"""Hand selection regressions. IDs and chip amounts here are entirely synthetic."""
from contextlib import closing

import pytest

from explorer import explore
from store import connect, import_paths
from tests.fixtures import walk
from tests.test_real_integrity import ante_refund_hand


def ids(c, **req):
    return {row["id"] for row in explore(c, {"stage": "rush", "page": True, **req})["rows"]}


def load(c, tmp_path, content):
    path = tmp_path / "synthetic.txt"
    path.write_text(content, encoding="utf-8")
    assert not import_paths(c, [path])[1]


def test_local_ev_filter_rejects_numerical_fallback(tmp_path):
    # All have net=EV>0. A numeric placeholder does NOT prove zero luck.
    cases = ["actual", "adjusted", "river", "partial", "unresolved", None, "unknown"]
    with closing(connect(":memory:")) as c:
        load(c, tmp_path, "\n".join(walk(i) for i in range(1, len(cases)+1)))
        c.executemany("UPDATE hands SET ev=net, ev_status=? WHERE id=?",
                      [(s, f"BR{i}") for i,s in enumerate(cases, 1)])
        expected = {"BR1", "BR2", "BR3"}
        assert ids(c, research={"delta_min":"0","delta_max":"0"}) == expected
        assert ids(c, delta_min="0", delta_max="0") == expected
        assert ids(c, ev_min="0") == expected
        assert len(ids(c, net_min="0")) == len(cases)


@pytest.mark.parametrize("node,expected", [
    ({"kind":"heroRole","role":"limp"}, False),
    ({"kind":"limped"}, False),
    ({"kind":"acted","street":0}, False),
    ({"kind":"line","mode":"fragment","street":0,
      "steps":[{"who":"hero","action":"calls","min":100,"max":100,"unit":"toChips"}]}, True),
    ({"kind":"line","mode":"fragment","street":0,
      "steps":[{"who":"hero","action":"calls","min":83,"max":83,"unit":"toChips"}]}, False),
])
def test_forced_settlement_is_neither_a_limp_nor_a_decision(tmp_path, node, expected):
    # Only opponent's stack (3) is exhausted posting the ante. Hero has
    # matched that 3 already; a 17 ante refund is NOT a refund of the 50
    # live SB. PokerCraft prints a nominal 50 call then refunds the 100.
    # A recorded-line/sizing inquiry can find the literal action, but it
    # must not create voluntary roles, a limp pot or a decision opportunity.
    with closing(connect(":memory:")) as c:
        load(c, tmp_path, ante_refund_hand())
        assert ids(c, stage="final", research={"tree":{"v":1, **node}}) == ({"BR71"} if expected else set())
        assert not ids(c, stage="final", research={"pre_event":"limp"})
