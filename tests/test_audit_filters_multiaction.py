"""Hand-level popup context is NOT an event-level position assertion."""
from contextlib import closing

from explorer import explore
from store import connect,import_paths
from tests.test_decision_state import archive,FLOP,TURN


def test_context_can_change_within_same_street(tmp_path):
    # Hero BB check-reraises with both SB and BTN still in. BTN leaves,
    # SB reraises; Hero's subsequent call is IP, not the earlier check-raise.
    h=archive({"B":600,"S":600,"Hero":600},
        f"B: raises 20 to 40\nS: calls 30\nHero: calls 20\n{FLOP}\n"
        "S: checks\nHero: checks\nB: bets 20\nS: raises 20 to 40\n"
        f"Hero: raises 40 to 80\nB: folds\nS: raises 80 to 160\nHero: calls 80\n{TURN}\n"
        "S: bets 20\nHero: folds\nUncalled bet (20) returned to S",460,winner="S",size=5)
    path=tmp_path/"multi.txt";path.write_text(h,encoding="utf-8")
    with closing(connect(":memory:")) as c:
        assert not import_paths(c,[path])[1]
        def selected(**f):
            query=dict(stage="rush",stat="Flop check-raise",hits=True,page=True,**f)
            return [r["id"] for r in explore(c,query)["rows"]]
        assert selected(popup_scope={"street":"flop","relative":"ip"})==["BR9"]
        assert selected(research={"post_street":"flop","post_action":"check_raise","relative":"ip"})==[]
        assert selected(research={"post_street":"flop","post_action":"calls","relative":"ip"})==["BR9"]
        assert selected(research={"tree":{"v":1,"kind":"middle","street":1}})==["BR9"]
