"""Archive presentation regressions. All histories are synthetic."""
from copy import deepcopy

import pytest

from core import parse
from decision_state import decisions
from hand_replay import build_replay
from tests.fixtures import allin, walk
from tests.test_decision_state import FLOP, RUN, archive


def replay(raw):
    hand = parse(raw)
    seats = [
        dict(name=name, seat=p.seat, stack=p.stack, position=p.position)
        for name, p in hand.players.items()
    ]
    before = deepcopy(seats)
    result = build_replay(raw, seats, hand.bb)
    assert seats == before
    return result


def test_engine_snapshot_matches_display_at_home_decision():
    raw = allin()
    snapshot = decisions(raw)[0]
    result = replay(raw)
    frame = next(f for f in result["frames"] if f["action_count"] == snapshot["action_index"])
    assert result["checks"] == len(decisions(raw))
    assert frame["pot"] == snapshot["pot"]
    assert frame["board"] == snapshot["board"]
    assert frame["hero_cards"] == snapshot["hole"]
    assert frame["players"]["CO"]["folded"]
    assert frame["players"]["BB"]["stack"] == snapshot["players"]["BB"]["stack"]
    assert frame["players"]["BB"]["bet"] == 20  # Not 24: ante is in pot, not street bet.


def test_runout_is_revealed_separately_and_awards_are_not_contributions():
    raw = archive({"Hero": 35, "V": 100}, f"Hero: raises 15 to 35 and is all-in\nV: calls 15\n{RUN}", 70, size=2)
    result = replay(raw)
    frames = result["frames"]
    assert [(f["street"], len(f["board"])) for f in frames if f["event"]["kind"] == "street"] == [
        ("preflop", 0), ("flop", 3), ("turn", 4), ("river", 5),
    ]
    shove = next(f for f in frames if f["event"]["kind"] == "raises")
    assert shove["players"]["Hero"]["all_in"] and shove["players"]["Hero"]["stack"] == 0
    assert shove["players"]["Hero"]["bet"] == 35
    assert not frames[0]["hero_cards"]
    assert frames[-1]["players"]["Hero"]["stack"] == 70
    assert frames[-1]["pot"] == 0 and result["bb"] == 20
    assert all(f["pot"] + sum(p["stack"] for p in f["players"].values()) == 135 for f in frames)


def test_return_updates_pot_stack_and_street_bet_before_collection():
    raw = archive(
        {"Hero": 200, "V": 200},
        f"Hero: calls 10\nV: checks\n{FLOP}\nV: checks\nHero: bets 40\nV: folds\nUncalled bet (40) returned to Hero",
        40,
    )
    frames = replay(raw)["frames"]
    refund = frames[-2]
    assert refund["event"]["kind"] == "return"
    assert (refund["pot"], refund["players"]["Hero"]["stack"], refund["players"]["Hero"]["bet"]) == (40, 180, 0)
    assert refund["players"]["V"]["folded"]
    assert frames[-1]["players"]["Hero"]["stack"] == 220


def test_missing_dealt_cards_are_not_backfilled_by_showdown():
    raw = archive(
        {"Hero": 35, "V": 100},
        f"Hero: raises 15 to 35 and is all-in\nV: calls 15\n{RUN}\nHero: shows [As Ad]",
        70, size=2, hero="",
    )
    frames = replay(raw)["frames"]
    assert all(f["hero_cards"] == [] for f in frames if f["event"]["kind"] not in ("show","collect","rake"))
    assert frames[-1]["hero_cards"] == ["As", "Ad"]


def test_walk_and_nine_players_use_recorded_roster_without_hallucinating_a_decision():
    assert replay(walk())["checks"] == 0
    names = ["Hero", "S", "B", "A", "C", "D", "E", "F", "G"]
    play = "\n".join(f"{n}: folds" for n in names[3:] + names[:2])
    result = replay(archive(dict.fromkeys(names, 200), play, 30, winner="B"))
    assert [s["name"] for s in result["seats"]] == names
    assert len(result["frames"][-1]["players"]) == 9


def test_fees_reconcile_without_inventing_awards():
    raw = walk().replace("collected 50", "collected 48").replace("| Rake 0", "| Rake 2")
    frames = replay(raw)["frames"]
    assert frames[-2]["pot"] == 2
    assert frames[-1]["event"]["kind"] == "rake" and frames[-1]["pot"] == 0


def test_missing_archive_is_not_an_example_hand():
    with pytest.raises(ValueError):
        build_replay("", [], 20)


def test_loads_stored_final_and_rejects_missing_hand(tmp_path):
    import store
    from hand_replay import load_replay

    names = ["Hero", "S", "B", "A", "C", "D", "E", "F", "G"]
    play = "\n".join(f"{n}: folds" for n in names[3:] + names[:2])
    path = tmp_path / "synthetic.txt"
    path.write_text(archive(dict.fromkeys(names, 200), play, 30, winner="B"), encoding="utf-8")
    connection = store.connect(":memory:")
    try:
        counts, errors = store.import_paths(connection, [str(path)])
        assert not errors and counts["final"] == 1
        assert len(load_replay(connection, "BR9")["seats"]) == 9
        with pytest.raises(ValueError, match="No stored hand"):
            load_replay(connection, "BR404")
    finally:
        connection.close()


def test_an_archive_without_reliable_decision_snapshots_can_still_replay():
    raw = allin().replace("5-max", "9-max")
    raw = raw.replace("CO: folds\n", "").replace("BB: calls", "CO: folds\nBB: calls")
    result = replay(raw)
    assert result["checks"] == 0
    assert result["decision_state"] == "recorded_only"
    assert result["frames"][-1]["pot"] == 0


def test_replay_marks_preaction_decision_and_capped_odds():
    raw = allin()
    state = decisions(raw)[0]
    result = replay(raw)
    anchors = [f for f in result["frames"] if f.get("decision")]
    assert len(anchors) == len(decisions(raw))
    frame = anchors[0]
    decision = frame["decision"]
    assert decision["call"] == state["call"]
    assert decision["action"] == frame["action_count"] == state["action_index"]
    assert frame["event"]["player"] != "Hero" or frame["event"]["kind"] != "calls"
    assert frame["pot"] == state["pot"]
    assert "decision" not in result["frames"][-1]
    assert result["blinds"] == {"ante": 4, "sb": 10, "bb": 20}


def test_exact_known_equity_is_only_visible_after_recorded_showdown():
    from tests.test_decision_state import TURN, RIVER
    raw = archive(
        {"Hero": 70, "V": 70},
        f"Hero: calls 10\nV: checks\n{FLOP}\nV: checks\nHero: checks\n{TURN}\nV: bets 50 and is all-in\nHero: calls 50 and is all-in\n{RIVER}\n*** SHOWDOWN ***\nV: shows [7d 8d]",
        140, winner="V",
    )
    frames = replay(raw)["frames"]
    first_show=next(i for i,f in enumerate(frames) if f["event"]["kind"]=="show")
    assert all("shown_cards" not in f for f in frames[:first_show])
    assert all("known_equity" not in f for f in frames[:-1])
    assert frames[first_show]["shown_cards"]["V"] == ["7d", "8d"]
    assert frames[-1]["shown_cards"]["V"] == ["7d", "8d"]
    assert frames[-1]["known_equity"]["board"] == ["2c", "3s", "4d", "5c"]
    assert 0 < frames[-1]["known_equity"]["value"] < 1


def test_multiway_layers_and_split_archive_stay_consistent():
    stacks = {"Hero": 200, "S": 200, "B": 200, "A": 30, "C": 60, "D": 120}
    play = f"A: raises 10 to 30 and is all-in\nC: raises 30 to 60 and is all-in\nD: raises 60 to 120 and is all-in\nHero: calls 120\nS: folds\nB: folds\n{RUN}"
    raw = archive(stacks, play, 360).replace("Hero collected 360 from pot",
                                             "Hero collected 180 from pot\nD collected 180 from pot")
    frames = replay(raw)["frames"]
    awards = [f for f in frames if f["event"]["kind"] == "collect"]
    assert [f["event"]["amount"] for f in awards] == [180, 180]
    assert [f["settled_layers"] for f in awards] == [[150, 90, 120]] * 2
    assert [f["pot"] for f in awards] == [180, 0]
    assert [awards[-1]["players"][n]["stack"] for n in ("Hero", "D")] == [260, 180]
    assert all(f["pot"]+sum(p["stack"] for p in f["players"].values()) == sum(stacks.values()) for f in frames)


def test_display_chips_are_disjoint_at_blinds_streets_returns_and_awards():
    frames = replay(allin())["frames"]
    for f in frames:
        display = f["chip_display"]
        assert display["bank"] >= 0
        assert display["bank"] + sum(display["antes"].values()) + sum(p["bet"] for p in f["players"].values()) == f["pot"]
        if f["street"] != "blinds":
            assert not display["antes"]
    ante = next(f for f in frames if f["event"]["kind"] == "the ante")
    assert ante["chip_display"]["antes"] == {ante["event"]["player"]: ante["event"]["amount"]}
    assert ante["chip_display"]["bank"] == 0
    pre = next(f for f in frames if f["event"]["kind"] == "street")
    assert pre["chip_display"]["bank"] == sum(f["event"]["amount"] for f in frames if f["event"]["kind"] == "the ante")
    flop = next(f for f in frames if f["street"] == "flop")
    assert flop["chip_display"]["bank"] == flop["pot"]
    assert frames[-1]["chip_display"]["bank"] == 0


def test_display_cashflows_follow_only_recorded_current_step_and_rewind():
    raw = archive(
        {"Hero": 200, "V": 200},
        f"Hero: calls 10\nV: checks\n{FLOP}\nV: checks\nHero: bets 40\nV: folds\nUncalled bet (40) returned to Hero",
        40,
    )
    frames = replay(raw)["frames"]
    refund = frames[-2]
    assert refund["chip_display"]["bank"] == 40
    assert refund["chip_display"]["transfer"] == {"kind": "return", "player": "Hero", "amount": 40}
    assert frames[-1]["chip_display"]["transfer"] == {"kind": "collect", "player": "Hero", "amount": 40}
    assert frames[-3]["chip_display"]["transfer"] is None


def test_display_layers_before_first_recorded_award_partition_bank():
    stacks = {"Hero": 200, "S": 200, "B": 200, "A": 30, "C": 60, "D": 120}
    play = f"A: raises 10 to 30 and is all-in\nC: raises 30 to 60 and is all-in\nD: raises 60 to 120 and is all-in\nHero: calls 120\nS: folds\nB: folds\n{RUN}"
    frames = replay(archive(stacks, play, 360))["frames"]
    i = next(i for i, f in enumerate(frames) if f["event"]["kind"] == "collect")
    before = frames[i-1]
    assert before["settled_layers"] == [150, 90, 120]
    assert sum(before["settled_layers"]) == before["chip_display"]["bank"] == 360
    assert frames[i]["chip_display"]["bank"] == 0
