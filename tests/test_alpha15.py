import json
from contextlib import closing
import pytest
from store import connect, import_paths
from explorer import explore, scope
from line_filters import decode, evaluate
from tests.fixtures import allin, walk
from tests.test_decision_state import archive, FLOP


def line(st, *steps, mode="exact"):
    return dict(
        kind="line",
        street=st,
        mode=mode,
        steps=[dict(who=w, action=a) for w, a in steps],
    )


def test_actual_rush(tmp_path):
    p = tmp_path / "hands.txt"
    p.write_text(allin(1) + "\n" + walk(2))
    with closing(connect(":memory:")) as c:
        assert not import_paths(c, [p])[1]

        def request(*nodes):
            return dict(
                stage="rush",
                research=dict(tree=dict(v=1, kind="and", items=list(nodes))),
            )

        f = request(
            dict(kind="role", role="open", position="UTG", min=5, max=5),
            dict(kind="raises", min=2),
            dict(
                kind="or",
                items=[
                    dict(kind="card", value="As"),
                    dict(kind="position", value="BB"),
                ],
            ),
            dict(kind="not", items=[dict(kind="net", max=0)]),
        )
        assert [r["id"] for r in explore(c, dict(f, page=True))["rows"]] == ["BR1"]
        assert (
            explore(c, dict(f, graph_only=True))["n"]
            == explore(c, dict(f, profile_only=True))["n"]
            == 1
        )
        assert not explore(c, dict(f, page=True, chosen=["BB"]))["count"]
        assert explore(c, dict(f, page=True, chosen=["BTN"]))["count"] == 1
        assert explore(c, dict(stage="rush", page=True)) == explore(
            c, dict(stage="rush", page=True, research={})
        )
        c.execute("UPDATE players SET cards='[]' WHERE name='Hero'")
        assert not explore(
            c,
            dict(
                request(dict(kind="not", items=[dict(kind="card", value="As")])),
                page=True,
            ),
        )["count"]


def test_order_and_sizes(tmp_path):
    p = tmp_path / "hands.txt"
    p.write_text(
        archive(
            {"Hero": 200, "V": 200},
            f"Hero: calls 10\nV: checks\n{FLOP}\nV: checks\nHero: bets 40\nV: folds\nUncalled bet (40) returned to Hero",
            40,
        )
    )
    with closing(connect(":memory:")) as c:
        assert not import_paths(c, [p])[1]

        def hit(n):
            return explore(
                c, dict(stage="final", research=dict(tree=dict(v=1, **n)), page=True)
            )["count"]

        x, b, f = ("villain", "checks"), ("hero", "bets"), ("villain", "folds")
        exact = line(1, x, b, f)
        exact["steps"][1].update(unit="percent", min=100, max=100)
        assert (
            hit(exact)
            and hit(line(1, x, f, mode="ordered"))
            and hit(line(1, b, f, mode="fragment"))
        )
        assert not hit(line(1, b, x, f)) and not hit(line(1, x, f, mode="fragment"))
        assert (
            hit(line(1, x, f, mode="villain"))
            and hit(dict(kind="limped"))
            and hit(dict(kind="ip", street=1))
        )
        assert not hit(dict(kind="seen", street=2))
        with pytest.raises(ValueError):
            scope(dict(stage="rush", research=dict(tree={"v": 1, "kind": "DROP"})))


def test_multiway_short_raise_and_split():
    roster = [
        ["Hero", "BB", 200, 100, 0, 0],
        ["A", "CO", 100, 100, 150, 0],
        ["B", "BTN", 90, 90, 140, 0],
    ]
    actions = [
        [0, "Hero", "the ante", 2],
        [0, "Hero", "big blind", 20],
        [0, "A", "raises", 80],
        [0, "B", "raises", 90],
        [0, "Hero", "calls", 70],
        [0, "A", "calls", 10],
    ]
    facts = decode(json.dumps(actions), "[]", 20, json.dumps(roster))
    assert evaluate(dict(kind="role", role="3bet", position="BTN", max=4.5), facts)
    assert evaluate(dict(kind="role", role="reply", position="CO"), facts)
    assert evaluate(dict(kind="split"), facts) is None
    for unit, size in [("chips", 70), ("toChips", 90), ("percent", 7000 / 192)]:
        n = line(0, ("hero", "calls"), mode="fragment")
        n["steps"][0].update(unit=unit, min=size, max=size)
        assert evaluate(n, facts)


def test_snapshot_roles_and_result_buckets(tmp_path):
    from desktop import read_import_snapshot

    path = tmp_path / "db.sqlite"
    src = tmp_path / "set.txt"
    src.write_text(allin(1) + "\n" + walk(2))
    with closing(connect(path)) as c:
        assert not import_paths(c, [src])[1]

    def ids(n):
        q = dict(stage="rush", page=True, research=dict(tree=dict(v=1, **n)))
        return [
            r["id"]
            for r in read_import_snapshot(dict(path=str(path)), "explore", q)["rows"]
        ]

    three = dict(kind="heroRole", role="3bet")
    assert ids(three) == ["BR1"]
    assert ids(dict(kind="not", items=[three])) == ["BR2"]
    assert ids(dict(kind="showdown")) == ["BR1"]
    assert ids(dict(kind="not", items=[dict(kind="showdown")])) == ["BR2"]
    n = line(0, ("villain", "raises"), ("villain", "calls"), mode="ordered")
    assert ids(dict(n, position="UTG")) == ["BR1"]
    assert not ids(dict(n, position="CO"))


def test_differential_against_raw_text(tmp_path):
    from itertools import product, combinations
    from line_filters import decisions, MODES

    src = tmp_path / "all.txt"
    src.write_text(allin(1))
    # Independent sequence from the raw PokerCraft lines, not the stored events.
    text = src.read_text().split("*** HOLE CARDS ***")[1].split("Hero: shows")[0]
    tokens = [tuple(row.split(": ")) for row in text.splitlines() if ": " in row]
    words = [
        (
            "hero" if who == "Hero" else "villain",
            "push" if who == "Hero" and "all-in" in what else what.split()[0],
        )
        for who, what in tokens
    ]
    with closing(connect(":memory:")) as c:
        assert not import_paths(c, [src])[1]
        raw = c.execute("select actions from hands").fetchone()[0]
        roster = c.execute(
            "select json_group_array(json_array(name,position,stack,paid,won,folded)) from players"
        ).fetchone()[0]
        facts = decode(raw, "[]", 20, roster)
        for mode in MODES:
            for steps in product(set(words), repeat=3):
                rule = line(0, *steps, mode=mode)
                actual = decisions(rule, raw, 100)
                assert actual == evaluate(rule, facts)
                if mode == "ordered":
                    assert actual == (steps in combinations(words, 3))
                if mode == "fragment":
                    assert actual == any(
                        tuple(words[j : j + 3]) == steps for j in range(len(words))
                    )


def test_unknown_split_and_multiplayer_position():
    players = [
        ["Hero", "BB", 100, 30, 45, 0],
        ["A", "BTN", 100, 30, 45, 0],
        ["B", "SB", 100, 30, 0, 0],
    ]
    actions = [[1, "B", "checks", 0], [1, "Hero", "checks", 0], [1, "A", "checks", 0]]
    raw = json.dumps(actions)
    facts = decode(raw, "[1,2,3]", 20, json.dumps(players))
    assert evaluate(dict(kind="split"), facts)
    assert evaluate(dict(kind="middle", street=1), facts)
    assert not evaluate(dict(kind="ip", street=1), facts)
    assert evaluate(dict(kind="participants", street=1, min=3, max=3), facts)
    assert not evaluate(
        line(1, ("villain", "checks"), ("villain", "checks"), mode="villain"), facts
    )


def test_analytics_denominators_and_replay(tmp_path):
    from night_stats import detail
    from hand_replay import load_replay

    p = tmp_path / "results.txt"
    p.write_text(allin(1) + "\n" + walk(2))
    with closing(connect(":memory:")) as c:
        assert not import_paths(c, [p])[1]
        f = dict(
            stage="rush", research=dict(tree=dict(v=1, kind="heroRole", role="3bet"))
        )
        stats = explore(c, dict(f, profile_only=True))
        graph = explore(c, dict(f, graph_only=True, breakdown=True))
        popup = explore(c, dict(f, popup_results=True, popup_group="total"))["rows"][
            "total"
        ]
        hand = explore(c, dict(f, page=True))["rows"][0]
        replay = load_replay(c, hand["id"])
        assert popup["hands"] == stats["n"] == graph["n"] == 1
        assert popup["net"] == replay["result"]["net"] == 142
        assert popup["bb100"] == graph["summary"]["bb100"] == 710
        assert popup["evbb100"] == pytest.approx(100 * replay["result"]["ev"] / 20)
        assert graph["summary"]["evbb100"] == pytest.approx(popup["evbb100"])
        assert popup["showdown"] == 142 and graph["breakdown"]["non_showdown"][-1] == 0
        ledger = detail(c, dict(f, stat="3bet"))
        assert (
            stats["stats"]["3bet"]
            == [ledger["hits"], ledger["opportunities"]]
            == [1, 1]
        )
