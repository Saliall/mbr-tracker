from contextlib import closing

from explorer import explore
from night_stats import detail
from store import connect, import_paths
from tests.test_alpha17_cbet import hand, FLOP


def test_selected_action_and_eligible_hands(tmp_path):
    players = {"O": 300, "S": 300, "Hero": 300}
    played = "O: raises 20 to 40\nS: folds\nHero: "
    win = hand(10, played + f"calls 20\n{FLOP}\nHero: bets 40\nO: folds\nUncalled bet (40) returned to Hero", 90, stacks=players, size=5)
    loss = hand(11, played + "folds\nUncalled bet (20) returned to O", 50, stacks=players, size=5, winner="O")
    f = tmp_path / "hands.txt"
    f.write_text(win + "\n" + loss)
    with closing(connect(tmp_path / "db")) as c:
        assert import_paths(c, [f]) == ({"rush": 2}, [])
        scope = dict(position="BB", opener="BTN", direct=True, blind=True, depth="mid10")
        q = dict(stage="rush", popup_scope=scope, stat="Call vs open", hits=True)
        s = explore(c, dict(q, summary_only=True))
        assert (s["hits"], s["opportunities"]) == (1, 2)
        assert s["current"]["hands"] == 1 and s["current"]["net_bb"] == 2.5
        assert s["eligible"]["hands"] == 2 and s["eligible"]["bb100"] == 75
        assert explore(c, dict(q, page=True, cohort=True, search="BR11"))["cohort"]["current"]["net_bb"] is None


def test_size_holding_before_pagination(tmp_path):
    play = f"V: calls 10\nHero: raises 20 to 40\nV: calls 20\n{FLOP}\nHero: bets 20\nV: folds\nUncalled bet (20) returned to Hero"
    rows = [hand(i, play, 80).replace("As Ad", "Ts Td" if i < 111 else "Ks Kd") for i in range(10, 112)]
    f = tmp_path / "hands.txt"
    f.write_text("\n".join(rows))
    with closing(connect(tmp_path / "db")) as c:
        assert import_paths(c, [f]) == ({"final": 102}, [])
        q = dict(stage="final", cbet_filter=dict(mode="hero", street=1, band="quarter", reaction="sample"))
        assert detail(c, dict(q, stat="@sample"))["classes"]["TT"]["hands"] == 101
        p = explore(c, dict(q, page=True, cohort=True, offset=100, popup_scope=dict(holding="TT")))
        totals = p["cohort"]["current"]
        assert len(p["rows"]) == 1 and p["count"] == totals["hands"] == 101
        assert (totals["net_bb"], totals["bb100"], totals["evbb100"]) == (202, 200, 200)


def test_real_continuation_blockers_and_terminal_equity():
    from range_lab import calculate, distribution

    hero = "KsQs"
    board = ["Td", "9d", "6h"]
    source = "6d5d:50,AdJd:25,TcAc,2h3c,KdTd,KsTs,6c5c:0"
    flop = distribution(source, board, ["Ks", "Qs"])
    assert flop["available_weight"] == 2.75
    live = {frozenset((r["combo"][:2], r["combo"][2:])): r for r in flop["combos"]
            if r["weight"] and r["available"]}
    pair = {k for k, r in live.items() if r["made"] == "pair"}
    draw = {k for k, r in live.items() if "flush_draw" in r["tags"]}
    assert pair & draw == {frozenset(["6d", "5d"])}
    assert sum(live[k]["weight"] for k in pair | draw) == 1.75
    frozen = "6d5d:50,AdJd:25,TcAc"
    turn = [*board, "Ad"]
    assert distribution(frozen, turn, ["Ks", "Qs"])["available_weight"] == 1.5
    # River Kc gives Hero kings. 6d5d makes a flush and TcAc makes two pair.
    # On a Jc river Hero makes Broadway and loses only to the 0.5-weight flush.
    assert calculate([hero, frozen], [*turn, "Kc"])["players"][0]["equity"] == 0
    assert calculate([hero, frozen], [*turn, "Jc"])["players"][0]["equity"] == 2/3
