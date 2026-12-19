"""Synthetic archives only. No private exports."""

import json
import pytest

from decision_state import actual, batch, decision, decisions, dumps, scenario, settle
from tests.fixtures import allin, walk


def archive(
    stacks, play, total, winner="Hero", size=9, hero="[As Ad]", sb=10, bb=20, ante=0
):
    names = list(stacks)
    small, big = names[:2] if len(names) == 2 else names[1:3]
    lines = [
        f"Poker Hand #BR9: Tournament #77, Mystery Battle Royale $2.50 Hold'em No Limit - Level 7({sb}/{bb}({ante})) - 2026/01/01 00:00:00",
        f"Table '1' {size}-max Seat #1 is the button",
    ]
    lines.extend(
        f"Seat {i}: {n} ({v} in chips)" for i, (n, v) in enumerate(stacks.items(), 1)
    )
    if ante:
        lines.extend(f"{n}: posts the ante {min(v, ante)}" for n, v in stacks.items())
    for name, kind, v in [(small, "small", sb), (big, "big", bb)]:
        lines.append(
            f"{name}: posts {kind} blind {min(v, max(0, stacks[name] - ante))}"
        )
    return "\n".join(
        lines
        + [
            "*** HOLE CARDS ***",
            f"Dealt to Hero {hero}",
            play,
            f"{winner} collected {total} from pot",
            "*** SUMMARY ***",
            f"Total pot {total} | Rake 0",
        ]
    )


HU = {"Hero": 200, "V": 200}
FLOP = "*** FLOP *** [2c 3s 4d]"
TURN = "*** TURN *** [2c 3s 4d] [5c]"
RIVER = "*** RIVER *** [2c 3s 4d 5c] [6h]"
RUN = "\n".join([FLOP, TURN, RIVER, "*** SHOWDOWN ***"])


def test_prefix():
    s = decision(allin(), 0)
    assert (s["pot"], s["call"], s["board"]) == (90, 40, [])
    assert s["players"]["CO"]["folded"] and s["players"]["CO"]["stack"] == 96
    assert s["players"]["Hero"]["position"] == "BTN"
    assert (s["min_to"], s["max_to"]) == (60, 96)
    assert s["legal"] == ["fold", "call", "raise"]
    assert s["unmatched"] == {"UTG": 20}
    assert s["field_size"] is None and s["stage"] == "rush"
    assert s["players"]["BB"]["live"] == 20 and s["players"]["BB"]["paid"] == 24
    assert s["actions"][-1]["kind"] == "folds" and s["action_index"] == 9
    assert s["hole"] == ["As", "Ad"] and s["tournament_id"] == "1"
    assert json.loads(dumps(s)) == s
    assert decisions(walk()) == []
    with pytest.raises(IndexError):
        decision(allin(), 1)


def test_hu_streets_and_returns():
    hand = archive(
        HU,
        f"Hero: calls 10\nV: checks\n{FLOP}\nV: checks\nHero: checks\n{TURN}\nV: bets 35\nHero: raises 45 to 80\nV: folds\nUncalled bet (45) returned to Hero",
        110,
    )
    a, b, c = decisions(hand)
    assert (a["call"], a["field_size"], a["buyin_usd"]) == (10, 2, "2.50")
    assert a["players"]["Hero"]["position"] == "BTN/SB"
    assert b["legal"] == ["check", "bet"] and b["min_to"] == 20
    assert b["board"] == ["2c", "3s", "4d"] and c["board"][-1] == "5c"
    assert (c["call"], c["min_to"], c["max_to"]) == (35, 70, 180)
    assert c["players"]["Hero"]["paid"] == 20 and c["players"]["Hero"]["live"] == 0
    assert actual(hand)["players"]["Hero"]["net"] == 55
    assert actual(hand)["actions"][-2][-2:] == ("return", 45)
    b["players"]["Hero"]["paid"] = 555
    assert a["players"]["Hero"]["paid"] == 10 and c["players"]["Hero"]["paid"] == 20
    with pytest.raises(ValueError):
        decisions(hand.replace("(45)", "(46)"))


def test_side_pots_and_simultaneous_busts():
    stacks = {"Hero": 200, "S": 200, "B": 200, "A": 30, "C": 60, "D": 120}
    play = f"A: raises 10 to 30 and is all-in\nC: raises 30 to 60 and is all-in\nD: raises 60 to 120 and is all-in\nHero: calls 120\nS: folds\nB: folds\n{RUN}"
    (s,) = decisions(archive(stacks, play, 360))
    assert s["all_in"] == ["A", "C", "D"] and s["unmatched"] == {"D": 60}
    assert [p["amount"] for p in s["layers"]] == [120, 60]
    assert s["effective"]["A"] == dict(start=30, behind=0)
    assert "A" in s["covers"]["C"] and "C" not in s["covers"]["A"]
    paid = dict(Hero=120, S=10, B=20, A=30, C=60, D=120)
    pots = scenario(s, paid, ["B", "S"])["layers"]
    assert [p["amount"] for p in pots] == [150, 90, 120]
    assert set(pots[-1]["eligible"]) == {"Hero", "D"}
    assert pots[0]["parts"]["B"] == 20 and "B" not in pots[0]["eligible"]
    r = settle(s, paid, [{"Hero": 150}, {"Hero": 90}, {"Hero": 120}], ["B", "S"])
    assert sum(r["stacks"].values()) == sum(stacks.values())
    assert set(r["busts"]) == {"A", "C", "D"}
    assert r["busts"]["D"] == dict(start=120, last_layer=2, recipients=["Hero"])
    r = settle(
        s,
        paid,
        [{"D": 75, "Hero": 75}, {"D": 45, "Hero": 45}, {"D": 60, "Hero": 60}],
        ["B", "S"],
    )
    assert r["busts"]["C"]["recipients"] == ["D", "Hero"]
    with pytest.raises(ValueError):
        settle(s, paid, [{"Hero": 150}, {"Hero": 90}, {"A": 120}], ["S", "B"])
    with pytest.raises(ValueError):
        scenario(s, dict(paid, A=31))


@pytest.mark.parametrize("last,open_again", [(59, False), (60, True)])
def test_cumulative_short_raises(last, open_again):
    hand = archive(
        {"D": last, "S": 200, "B": 200, "Hero": 200, "C": 50},
        f"Hero: raises 20 to 40\nC: raises 10 to 50 and is all-in\nD: raises {last - 50} to {last} and is all-in\nS: folds\nB: calls {last - 20}\nHero: calls {last - 40}\n{FLOP}\nB: checks\nHero: bets 20\nB: folds\nUncalled bet (20) returned to Hero\n{TURN}\n{RIVER}",
        3 * last + 60,
    )
    a, b, c = decisions(hand)
    assert b["raise_right"] is open_again and b["can_raise"] is open_again
    assert b["min_to"] == (80 if open_again else None)
    assert ("raise" in b["legal"]) is open_again
    assert b["call"] == last - 40 and b["last_full_raise"] == 20
    assert c["min_to"] == 20 and a["price"] == 20
    for s in (a, b, c):
        assert sum(q["stack"] for q in s["players"].values()) + s["pot"] == sum(
            q["start"] for q in s["players"].values()
        )


def test_short_only_and_unknown():
    (s,) = decisions(
        archive(
            {"Hero": 35, "V": 100},
            f"Hero: raises 15 to 35 and is all-in\nV: calls 15\n{RUN}",
            70,
            size=2,
            hero="[?? ??]",
        )
    )
    assert s["min_to"] == s["max_to"] == 35 and s["short_only"]
    assert s["stage"] == "unknown" and s["field_size"] is None
    assert "hole" in s["unknown"] and s["hole"] == [None, None]
    assert "payouts" in s["unknown"] and s["bounty"] is None


def test_short_blind_no_dry_side_pot():
    (s,) = decisions(archive({"Hero": 100, "V": 16}, f"Hero: calls 6\n{RUN}", 32))
    assert s["call"] == 6 and s["legal"] == ["fold", "call"] and not s["can_raise"]
    assert s["max_to"] is None and s["all_in"] == ["V"]
    assert (
        decisions(
            archive(
                {"Hero": 10, "V": 100}, f"Uncalled bet (10) returned to V\n{RUN}", 20
            )
        )
        == []
    )


def test_capped_call():
    (s,) = decisions(
        archive(
            {"Hero": 15, "V": 100},
            f"Hero: calls 5 and is all-in\nUncalled bet (5) returned to V\n{RUN}",
            30,
        )
    )
    assert (s["call"], s["to_call"], s["all_in_legal"]) == (5, 10, True)
    assert s["legal"] == ["fold", "call"]
    result = settle(s, {"Hero": 15, "V": 20}, [{"Hero": 30}])
    assert result["stacks"] == {"Hero": 30, "V": 85} and not result["busts"]


def test_noninterference():
    other = (
        allin()
        .replace("Ks Kd", "Qd Qh")
        .replace("2c", "7c")
        .replace("Hero collected", "UTG collected")
    )
    fold = (
        allin().split("Hero: raises")[0]
        + """Hero: folds
SB: folds
BB: folds
Uncalled bet (20) returned to UTG
UTG collected 70 from pot
*** SUMMARY ***
Total pot 70 | Rake 0"""
    )
    assert decisions(other) == decisions(allin()) == decisions(fold)
    assert actual(other) != actual(allin())
    assert "Ks" not in dumps(decision(allin(), 0))
    missing = allin().replace("Dealt to Hero [As Ad]", "Dealt to Hero")
    assert decision(missing, 0)["hole"] is None
    assert decision(allin().replace("UTG: calls 56", "UTG: calls 1"), 0) == decision(
        allin(), 0
    )


@pytest.mark.parametrize(
    "bad",
    [
        allin().split("*** SUMMARY")[0],
        allin().replace("CO: posts the ante 4", ""),
        allin().replace("242 |", "241 |"),
        allin().replace("Hero: raises 56 to 96", "Hero: raises 3 to 43"),
        allin().replace("2c", "Ad"),
        allin().replace("BB: posts big blind 20", ""),
        allin().replace("Hero: raises 56 to 96 and is all-in", "Hero: checks"),
    ],
)
def test_diagnostics(bad):
    results = batch(iter([bad, walk(), allin()]))
    assert next(results)["error"]
    assert next(results) == dict(row=1, error=None, states=[])
    assert next(results)["states"][0]["hand_id"] == "BR1"


def test_batch_lazy():
    def rows():
        yield allin()
        raise AssertionError("read ahead")

    assert next(batch(rows()))["states"]


@pytest.mark.parametrize("count", range(2, 10))
def test_compatible_positions(count):
    from tests.test_final_tables import history
    import core

    names = ["Hero"] + [f"V{i}" for i in range(1, count)]
    hand = history(
        [(n, 200) for n in names],
        "\n".join(n + ": folds" for n in names[:-1]),
        30,
        names[-1],
        button=max(1, count - 2),
    )
    h = core.parse(hand)
    (s,) = decisions(hand)
    assert {n: p.position for n, p in h.players.items()} == {
        n: p["position"] for n, p in s["players"].items()
    }
    assert s["field_size"] == count


def test_unknown_board_and_unclosed_round():
    raw = archive(
        HU,
        f"Hero: calls 10\nV: checks\n{FLOP}\nV: bets 20\nHero: folds\nUncalled bet (20) returned to V",
        40,
        "V",
    ).replace("3s", "??")
    s = decisions(raw)[1]
    assert s["board"] == ["2c", None, "4d"] and "board" in s["unknown"]
    with pytest.raises(ValueError, match="unclosed"):
        decisions(raw.replace("V: checks", ""))
    with pytest.raises(ValueError, match="duplicate action"):
        decisions(raw.replace("V: checks", "V: checks\nV: checks"))
    with pytest.raises(ValueError, match="terminal"):
        scenario(decision(allin(), 0), dict(Hero=40, SB=14, BB=24, CO=4, UTG=44))


def test_return_in_prefix_and_dead_chips():
    # A short BB posts less than the SB, nominal call refunded before runout.
    hand = archive(
        {"Hero": 80, "B": 15},
        f"Hero: calls 10\nUncalled bet (5) returned to Hero\n{RUN}",
        30,
    )
    (s,) = decisions(hand)
    assert s["call"] == 5 and s["price"] == 20
    assert actual(hand)["players"]["Hero"]["net"] == 15


def test_free_bb_option():
    raw = archive(
        {"V": 200, "Hero": 200},
        f"V: calls 10\nHero: checks\n{FLOP}\nHero: bets 20\nV: folds\nUncalled bet (20) returned to Hero",
        40,
    )
    a, b = decisions(raw)
    assert a["legal"] == ["check", "raise"] and a["min_to"] == 40
    assert b["legal"] == ["check", "bet"] and b["min_to"] == 20


def test_missing_fold_before_hero():
    hand = allin().replace("5-max", "9-max").replace("CO: folds", "")
    with pytest.raises(ValueError, match="out-of-turn"):
        decision(hand, 0)


def test_different_knockout_recipients():
    s = decision(
        archive(
            {"Hero": 200, "S": 100, "B": 70, "A": 30},
            f"A: raises 10 to 30 and is all-in\nHero: raises 70 to 100\nS: calls 90 and is all-in\nB: calls 50 and is all-in\n{RUN}",
            300,
        ),
        0,
    )
    r = settle(
        s, dict(Hero=100, S=100, B=70, A=30), [{"B": 120}, {"B": 120}, {"Hero": 60}]
    )
    assert r["busts"]["A"]["recipients"] == ["B"]
    assert r["busts"]["S"]["recipients"] == ["Hero"]
    assert r["stacks"] == {"Hero": 160, "S": 0, "B": 240, "A": 0}


def test_free_check_not_a_decision_against_all_in():
    hand = archive(
        {"Hero": 80, "B": 20},
        f"Hero: calls 10\n{FLOP}\nHero: checks\n{TURN}\n{RIVER}",
        40,
    )
    assert len(decisions(hand)) == 1


def test_randomized_layers():
    import random
    from decision_state import pots

    rng = random.Random(42)
    for _ in range(500):
        # Independent reference: enumerate single-chip depth levels.
        values = [rng.randint(1, 100) for _ in range(rng.randint(2, 9))]
        players = {i: dict(paid=v, stack=0, folded=False) for i, v in enumerate(values)}
        split = pots(players)
        ref = {}
        for level in range(1, max(values) + 1):
            eligible = tuple(i for i, v in enumerate(values) if v >= level)
            if len(eligible) > 1:
                ref[eligible] = ref.get(eligible, 0) + len(eligible)
        assert [(tuple(p["eligible"]), p["amount"]) for p in split["layers"]] == list(
            ref.items()
        )
        assert sum(split["unmatched"].values()) == max(values) - sorted(values)[-2]


def test_premature_refund_cannot_reduce_hero_call():
    raw = archive(HU, "Uncalled bet (10) returned to V\nHero: checks\nV: checks\n" + RUN, 20)
    with pytest.raises(ValueError, match="invalid return"):
        decision(raw, 0)


def test_short_ante_and_blind_refunded_separately():
    raw = archive({"Short": 3, "Hero": 100},
                  "Uncalled bet (2) returned to Hero\nUncalled bet (20) returned to Hero\n" + RUN,
                  6, ante=5)
    assert decisions(raw) == []
