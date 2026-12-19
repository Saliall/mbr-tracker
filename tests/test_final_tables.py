"""Synthetic Final regression, including direct SQL upgrade from analysis v3."""

from contextlib import closing
from itertools import combinations
import json
import subprocess
import sys

import pytest

import core
import ev
import final_tables as ft
import store
from test_core import five
from tests.fixtures import walk, allin


def final(raw):
    return raw.replace("5-max", "9-max")


def history(names, actions, pot, winner="Hero", ident=10, button=1, sb=True):
    seats = "\n".join(
        f"Seat {i}: {n} ({s} in chips)" for i, (n, s) in enumerate(names, 1)
    )
    posts = f"{names[-2][0]}: posts small blind 10\n" if sb else ""
    return f"""Poker Hand #BR{ident}: Tournament #1, Mystery Battle Royale $1 Hold'em No Limit - Level3(10/20(0)) - 2026/01/01 00:00:00
Table '1' 9-max Seat #{button} is the button
{seats}
{posts}{names[-1][0]}: posts big blind 20
*** HOLE CARDS ***
Dealt to Hero [As Ad]
{actions}
{winner} collected {pot} from pot
*** SUMMARY ***
Total pot {pot} | Rake 0
"""


def load(c, path, *raw):
    path.write_text("\n".join(raw), encoding="utf8")
    counts, errors = store.import_paths(c, [path])
    assert not errors and sum(counts.values()) == len(raw)


@pytest.mark.parametrize("size", range(2, 10))
def test_shrinking_table(size):
    names = ["Hero"] + [f"P{i}" for i in range(1, size)]
    raw = history(
        [(n, 100) for n in names],
        "\n".join(n + ": folds" for n in names[:-1]),
        30,
        names[-1],
        button=max(1, size - 2),
    )
    h = core.parse(raw)
    assert len(set(p.position for p in h.players.values())) == size
    assert h.hero.position == {2: "BTN/SB", 3: "BTN", 4: "CO", 5: "HJ"}.get(size, "UTG")
    assert h.hero.stats["RFI"] == (0, 1)
    assert not h.players[names[-1]].stats


def test_dead_button_and_missing_small_blind():
    names = [("Hero", 100), ("S", 100), ("B", 100)]
    assert (
        core.parse(
            history(names, "Hero: folds\nS: folds", 30, "B", button=9)
        ).hero.position
        == "CO"
    )
    h = core.parse(history(names, "Hero: folds\nS: folds", 20, "B", button=2, sb=False))
    assert h.players["S"].position == "BTN"
    assert not any(p.position == "SB" for p in h.players.values())


def test_short_raise_does_not_reopen(tmp_path):
    raw = history(
        [("Hero", 200), ("S", 50), ("B", 200)],
        "Hero: raises 20 to 40\nS: raises 10 to 50 and is all-in\nB: calls 30\nHero: folds\nS: shows [Ks Kd]\nB: shows [Qs Qd]\n*** FLOP *** [2c 3c 4d]\n*** TURN *** [2c 3c 4d] [7s]\n*** RIVER *** [2c 3c 4d 7s] [9h]",
        140,
        "S",
    )
    h = core.parse(raw)
    assert h.hero.stats["Fold vs 3bet"] == (1, 1)
    assert h.hero.stats["Push"] == (0, 1) and "4bet" not in h.hero.stats
    assert h.hero.stats["VPIP"] == (1, 1)
    with closing(store.connect(":memory:")) as c:
        load(c, tmp_path / "hands.txt", raw)
        f = ft.Filters(
            position="BTN",
            prior="3bet",
            active=3,
            participants=3,
            facing_push=True,
            min_bb=10,
            max_bb=11,
            level=3,
            bb=20,
        )
        r = ft.decision_report(c, f, 0)
        assert r["decisions"] == 1 and r["stats"]["Call push"]["pct"] == 0
        assert ft.report(c, f)["total"]["n"] == 0
        assert ft.report(c)["total"]["chips"] == -40
        assert ft.decision_report(c, ft.Filters(max_bb=10))["decisions"] == 0


def test_forced_blind_not_an_opportunity():
    raw = history(
        [("Hero", 10), ("B", 100)],
        "Hero: folds\nUncalled bet (10) returned to B",
        20,
        "B",
    )
    h = core.parse(raw)
    assert not h.decisions and not h.hero.stats


def test_call_only_no_raise_against_allin():
    raw = history(
        [("S", 40), ("Hero", 200)],
        "S: raises 20 to 40 and is all-in\nHero: calls 20\n*** FLOP *** [2c 3c 4d]\nHero: checks\n*** TURN *** [2c 3c 4d] [7s]\n*** RIVER *** [2c 3c 4d 7s] [9h]",
        80,
    )
    h = core.parse(raw)
    assert len(h.decisions) == 1 and h.decisions[0]["effective_bb"] == 2
    assert h.hero.stats["Call push"] == (1, 1)
    assert not {"Push", "3bet", "Raise", "WTSD postflop"} & h.hero.stats.keys()
    assert h.hero.stats["WTSD"] == (1, 1)
    assert ev.adjusted(h) == (40.0, "unresolved")


def test_squeeze_and_cbet():
    raw = history(
        [("A", 200), ("B", 200), ("Hero", 200), ("D", 200)],
        "A: raises 20 to 40\nB: calls 40\nHero: raises 40 to 80\nD: folds\nA: calls 40\nB: folds\n*** FLOP *** [2c 3c 4d]\nHero: bets 40\nA: folds\nUncalled bet (40) returned to Hero",
        220,
        button=2,
    )
    h = core.parse(raw)
    assert h.decisions[0]["prior"] == "open_call"
    assert h.hero.stats["Squeeze"] == h.hero.stats["Flop cbet"] == (1, 1)
    assert h.players["A"].stats["Fold vs flop cbet"] == (1, 1)
    assert "RFI" not in h.hero.stats


def test_real_turn_sidepot_with_dead_money(tmp_path):
    raw = history(
        [("Hero", 100), ("Short", 50), ("Dead", 100), ("Deep", 100)],
        """Hero: calls 20
Short: calls 20
Dead: calls 10
Deep: checks
*** FLOP *** [2c 3c 4d]
Dead: checks
Deep: checks
Hero: checks
Short: checks
*** TURN *** [2c 3c 4d] [7s]
Dead: checks
Deep: bets 80 and is all-in
Hero: calls 80 and is all-in
Short: calls 30 and is all-in
Dead: folds
Short: shows [Ks Kd]
Deep: shows [Qs Qd]
*** RIVER *** [2c 3c 4d 7s] [9h]""",
        270,
        button=2,
    )
    h = core.parse(raw)
    board = list(map(ev.card_id, h.board[:4]))
    holes = [
        list(map(ev.card_id, h.players[n].cards)) for n in ("Hero", "Short", "Deep")
    ]
    deck = set(range(52)) - set(board + sum(holes, []))
    total = 0
    for river in deck:
        ranks = [
            max(map(five, combinations(board + [river] + cards, 5))) for cards in holes
        ]
        for amount, scores in [(170, ranks), (100, ranks[::2])]:
            if ranks[0] == max(scores):
                total += amount / scores.count(ranks[0])
    with closing(store.connect(":memory:")) as c:
        load(c, tmp_path / "hands.txt", raw)
        r = ft.report(c)["total"]
        assert r["ev_status"] == {"adjusted": 1}
        assert r["chips"] == 170 and r["chip_ev"] == pytest.approx(
            total / len(deck) - 100
        )
        assert r["evbb100"] == pytest.approx(5 * r["chip_ev"])


def test_positions_rates_coverage_and_cli(tmp_path):
    path = tmp_path / "db.sqlite"
    with closing(store.connect(path)) as c:
        load(
            c,
            tmp_path / "in.txt",
            walk(7),
            final(walk(1)),
            final(walk(2, 20, 40)),
            final(allin(3)),
            final(allin(4)).replace("UTG: shows [Ks Kd]\n", ""),
            walk(8).replace("5-max", "2-max"),
        )
        r = ft.report(c, models={"missing": lambda _: None})
        assert r["total"]["n"] == 4 and r["total"]["unresolved"] == 1
        assert r["total"]["extensions"]["missing"] == dict(value=None, covered=0)
        assert r["total"]["stats"]["VPIP"] == dict(hits=2, opps=2, pct=100.0)
        assert r["positions"]["BB"]["bb100"] == pytest.approx(110)
        assert r["positions"]["BTN"]["chip_ev"] == pytest.approx(
            142 + 199.9805992393874 - 100
        )
        assert store.report(c)[0]["n"] == 1
        assert ft.report(c, ft.Filters(level=7))["total"]["bb100"] is None
    output = subprocess.check_output(
        [
            sys.executable,
            "final_tables.py",
            "--db",
            str(path),
            "--prior",
            "open",
            "--active",
            "4",
        ]
    )
    assert json.loads(output)["total"]["n"] == 2


def test_migration_rollback_idempotency(tmp_path):
    path = tmp_path / "db.sqlite"
    source = tmp_path / "hands.txt"
    with closing(store.connect(path)) as c:
        load(c, source, walk(1), final(walk(2)), final(walk(3)))
        original = list(c.execute("SELECT id,raw,digest,net FROM hands ORDER BY id"))
        rush = store.report(c)
        c.executescript("""DROP TABLE final_context;
        DELETE FROM stats WHERE hand_id!='BR1';
        UPDATE hands SET ev=NULL,ev_status='not analyzed' WHERE stage='final';
        UPDATE hands SET net=0 WHERE id='BR3'; PRAGMA user_version=3;""")
    with pytest.raises(ValueError, match="BR3"):
        store.connect(path)
    with closing(store.connect(path, migrate=False)) as c:
        assert c.execute("PRAGMA user_version").fetchone()[0] == 3
        assert c.execute("SELECT count(*) FROM final_context").fetchone()[0] == 0
        with c:
            c.execute("UPDATE hands SET net=26 WHERE id='BR3'")
    progress = []
    with closing(store.connect(path, progress=progress.append)) as c:
        assert progress == [{"reanalyzed": 2, "total": 2}]
        assert (
            list(c.execute("SELECT id,raw,digest,net FROM hands ORDER BY id"))
            == original
        )
        assert store.report(c) == rush
        assert ft.report(c)["total"]["chips"] == 52
        assert store.import_paths(c, [source])[0] == {"duplicates": 3}
        store.rebuild_analysis(c, progress.append)
        assert len(progress) == 1


def test_deep_fold_and_vs_aggressor(tmp_path):
    raw = history(
        [("D", 500), ("A", 60), ("Hero", 300), ("B", 200)],
        "D: folds\nA: raises 40 to 60 and is all-in\nHero: folds\nB: folds\nUncalled bet (40) returned to A",
        50,
        "A",
        button=2,
    )
    with closing(store.connect(":memory:")) as c:
        load(c, tmp_path / "in.txt", raw)
        q = ft.Filters(
            min_bb=10,
            max_bb=11,
            min_vs_bb=3,
            max_vs_bb=4,
            active=3,
            participants=4,
            prior="open",
            facing_push=True,
        )
        (hand,) = ft.hands(c, q)
        assert (hand["start_bb"], hand["effective_bb"], hand["vs_bb"]) == (15, 10, 3)
        (d,) = ft.decisions(c, q)
        assert d["can_raise"] and d["marks"]["3bet"] == 0
        assert hand["stats"]["PFR legal"] == [0, 1]
        assert not list(ft.hands(c, ft.Filters(max_vs_bb=3)))


def test_backfill_multiple_pages(tmp_path):
    path = tmp_path / "db.sqlite"
    with closing(store.connect(path)) as c:
        load(c, tmp_path / "in.txt", *(final(walk(i)) for i in range(515)))
        c.executescript("DELETE FROM final_context; PRAGMA user_version=3;")
        store.rebuild_analysis(c)
        assert ft.report(c)["total"]["n"] == 515


def test_short_call_and_no_legal_pfr():
    h = core.parse(
        history(
            [("S", 200), ("Hero", 30)],
            "S: raises 20 to 40\nHero: calls 10 and is all-in\nUncalled bet (10) returned to S\n*** FLOP *** [2c 3c 4d]\n*** TURN *** [2c 3c 4d] [7s]\n*** RIVER *** [2c 3c 4d 7s] [9h]",
            60,
        )
    )
    assert h.hero.stats["PFR"] == (0, 1) and "PFR legal" not in h.hero.stats
    assert h.decisions[0]["all_in"] and h.hero.paid == 30


def test_elimination_to_heads_up(tmp_path):
    first = history(
        [("Hero", 100), ("S", 40), ("B", 200)],
        """Hero: raises 20 to 40
S: calls 30 and is all-in
B: folds
*** FLOP *** [2c 3c 4d]
*** TURN *** [2c 3c 4d] [7s]
*** RIVER *** [2c 3c 4d 7s] [9h]""",
        100,
    )
    second = history([("B", 180), ("Hero", 160)], "B: folds", 30, ident=11)
    with closing(store.connect(":memory:")) as c:
        load(c, tmp_path / "in.txt", first, second)
        r = ft.report(c)
        assert r["total"]["busted"] == 1 and r["total"]["hero_out"] == 0
        assert r["positions"]["BTN"]["n"] == r["positions"]["BB"]["n"] == 1
        (h,) = ft.hands(c, ft.Filters(participants=2))
        assert h["prior"] is None and h["start_bb"] == 8
        assert h["stats"] == {}


def test_postflop_legal_raise_only():
    raw = history(
        [("Hero", 100), ("B", 100)],
        """Hero: raises 20 to 40
B: calls 20
*** FLOP *** [2c 3c 4d]
B: checks
Hero: checks
*** TURN *** [2c 3c 4d] [7s]
B: bets 60 and is all-in
Hero: folds
Uncalled bet (60) returned to B""",
        80,
        "B",
    )
    h = core.parse(raw)
    assert h.hero.stats["Flop cbet"] == (0, 1)
    assert h.hero.stats["Turn fold facing wager"] == (1, 1)
    assert "Turn raise" not in h.hero.stats
