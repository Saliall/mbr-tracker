"""Private archive contents are not required for these id-level regression controls."""
from contextlib import closing

import pytest

from explorer import explore
from night_stats import detail
from store import connect, import_paths
from tests.test_decision_state import archive, FLOP


def ids(c, scope, **extra):
    result = explore(c, dict(scope, page=True, **extra))
    assert result["count"] == len(result["rows"])
    return {row["id"] for row in result["rows"]}


def open_button(ident, deal, hit=True, stage=5, bb=20, nominal="3.00", depth=360):
    stack = {name: depth for name in ("Hero", "S", "B")}
    play = (f"Hero: raises {bb} to {2*bb}\nS: folds\nB: folds\n"
            f"Uncalled bet ({bb}) returned to Hero" if hit else "Hero: folds\nS: folds")
    pot = 2*bb+bb//2 if hit else bb+bb//2
    raw = archive(stack, play, pot, winner="Hero" if hit else "B", hero=deal,
                  size=stage, sb=bb//2, bb=bb).replace("#BR9:", f"#BR{ident}:")
    return raw.replace("$2.50", "$"+nominal)


def test_matrix_and_drilldown_match_raw_rfi_decisions_and_keep_unknowns(tmp_path):
    p = tmp_path / "synthetic.txt"
    rows = [open_button(701,"[  As\tKd\t ]"),
            open_button(702,"[Kd" + " "*54 + "As]",False),
            open_button(703,"[As Ks]"),open_button(704,"[Kh Ad]"),
            open_button(705,"[Qc Qh]").replace("Dealt to Hero [Qc Qh]\n","").replace(
                "Hero collected", "Hero: shows [Qc Qh]\nHero collected"),
            open_button(706,"[As Kd]",stage=9),open_button(707,"[As Kd]",bb=40),
            open_button(708,"[As Kd]",nominal="10"),open_button(709,"[As Kd]",depth=100)]
    p.write_text("\n".join(rows), encoding="utf-8")
    with closing(connect(":memory:")) as c:
        _, errors = import_paths(c,[p])
        assert not errors
        q = dict(stage="rush",stat="RFI",bb_from=20,bb_to=20,buyin="3",
                 profile_depth="mid10",popup_scope={"position":"BTN"})
        d = detail(c,q)
        assert [d["hits"],d["opportunities"],d["known_hands"]] == [4,5,4]
        assert d["classes"] == {"AKo":{"hands":3,"hits":2,"opportunities":3},
                                "AKs":{"hands":1,"hits":1,"opportunities":1}}
        assert ids(c,q,stat_outcome="hits") == {"BR701","BR703","BR704","BR705"}
        hand = dict(q,popup_scope={"position":"BTN","holding":"AKo"})
        assert ids(c,hand,stat_outcome="hits") == {"BR701","BR704"}
        assert ids(c,hand,stat_outcome="missed") == {"BR702"}
        assert ids(c,hand,stat_outcome="opportunities") == {"BR701","BR702","BR704"}
        assert ids(c,q,hero_card="aS",hero_card2="KD") == {"BR701","BR702"}
        assert ids(c,q,hero_card="Qc") == set()
        assert ids(c,q,research={"tree":{"v":1,"kind":"not","items":[{"kind":"holding","value":"AKo"}]}}) == {"BR703"}


@pytest.mark.parametrize("stage",["rush","final"])
def test_hand_filter_action_and_ip_must_match_same_decision(stage,tmp_path):
    # BB bets three-way between SB and BTN. BTN folds; SB raises; BB calls IP.
    play = ("V: calls 20\nS: calls 10\nHero: raises 20 to 40\nV: calls 20\nS: calls 20\n"+FLOP+"\nS: checks\nHero: bets 20\n"
            "V: folds\nS: raises 40 to 60\nHero: calls 40\n*** TURN *** [2c 3s 4d] [5c]\n"
            "S: bets 20\nHero: folds\nUncalled bet (20) returned to S")
    raw = archive({"V":220,"S":220,"Hero":220},play,240,winner="S",size=5 if stage=="rush" else 9)
    p = tmp_path / "post.txt"
    p.write_text(raw,encoding="utf-8")
    with closing(connect(":memory:")) as c:
        counts, errors = import_paths(c,[p])
        assert not errors and counts == {stage:1}
        def sample(kind,**extra):
            return ids(c,{"stage":stage,"research":dict(post_street="flop",post_action=kind,**extra)})
        assert sample("bets") == {"BR9"} and sample("calls") == {"BR9"}
        assert sample("calls",relative="ip",opponent="SB") == {"BR9"}
        assert sample("bets",relative="ip") == set()
        assert sample("bets",opponent="SB") == set()
        assert sample("cbet") == {"BR9"}
        assert sample("cbet",relative="ip") == set()


def test_mixed_outcome_is_one_hand_but_two_decisions(tmp_path):
    # Hero can open-push but limps, then shoves over the BB's raise.
    play = ("Hero: calls 20\nS: folds\nB: raises 20 to 40\n"
            "Hero: raises 160 to 200 and is all-in\nB: folds\nUncalled bet (160) returned to Hero")
    p = tmp_path / "decisions.txt"
    p.write_text(archive({"Hero":200,"S":200,"B":220},play,90,size=5),encoding="utf-8")
    with closing(connect(":memory:")) as c:
        assert import_paths(c,[p]) == ({"rush":1},[])
        q = dict(stage="rush",stat="Push",popup_scope={"position":"BTN","holding":"AA"})
        assert detail(c,q)["classes"]["AA"] == {"hits":1,"opportunities":2,"hands":1}
        for outcome in ("hits","opportunities","missed"):
            assert ids(c,q,stat_outcome=outcome) == {"BR9"}
