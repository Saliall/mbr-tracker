"""Public synthetic controls only. Check archive -> strict inspector and playback."""
from contextlib import closing

from decision_state import decisions
from hand_replay import load_replay
from store import connect, import_paths
from tests.test_real_integrity import ante_refund_hand


def test_forced_ante_and_nominal_call_do_not_invent_an_analysable_decision(tmp_path):
    # Initially 70 paid by Hero (20 ante, 50 SB). Villain's 3-chip stack
    # is gone in the ante, with a zero BB. The room returns 17 from the
    # ante, records a nominal 50 call, and returns both live 50s. Nobody
    # could contest another chip: the replay is complete with ZERO choices.
    raw = ante_refund_hand()
    source = tmp_path / "synthetic.txt"
    source.write_text(raw, encoding="utf-8")
    with closing(connect(":memory:")) as db:
        assert import_paths(db, [source]) == ({"final": 1}, [])
        replay = load_replay(db, "BR71")
    assert replay["checks"] == 0
    assert replay["decision_state"] == "available"
    assert decisions(raw) == []
    assert replay["frames"][-1]["players"]["Hero"]["stack"] == 2000
