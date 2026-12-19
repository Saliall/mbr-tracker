"""Independent payouts and chip ledgers on archived Final scenarios."""
from itertools import permutations

import pytest

from desktop import run

from night_math import prefix, profile, resolve
from night_ranges import equity
from tests.test_decision_state import archive

RULE={"room":"Synthetic PokerOK", "payouts":[7,4,2,1], "outcomes":[[0,.25],[2,.75]]}


def exhaustive_icm(stacks,pay):
    result=[0.0]*len(stacks)
    for order in permutations(range(len(stacks))):
        chips=sum(stacks)
        probability=1.0
        for seat in order:
            probability*=stacks[seat]/chips
            chips-=stacks[seat]
        for position,seat in enumerate(order):
            result[seat]+=probability*pay[position]
    return result


def four_seats():
    raw=archive({"Hero":100,"F":79,"V":200,"T":101}, """T: calls 20
Hero: calls 20
F: folds
V: checks
*** FLOP *** [As Ks Qs]
V: bets 21
T: calls 21
Hero: calls 21
*** TURN *** [As Ks Qs] [Js]
V: bets 20
T: folds
Hero: calls 20
*** RIVER *** [As Ks Qs Js] [Ts]
V: bets 139 and is all-in
Hero: calls 39 and is all-in
Uncalled bet (100) returned to V""",251,hero="[2c 3d]")
    return raw.replace("Hero collected 251 from pot","Hero collected 125 from pot\nV collected 126 from pot")


def test_four_seat_short_call_odd_split_after_two_folds_via_archive_api(tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    source=tmp_path/"archive.txt"
    source.write_text(four_seats(),encoding="utf-8")
    assert run("import",[source])[0]=={"final":1}
    context=run("night_context",{"hand":"BR9"})
    last=context["decisions"][-1]
    assert last["street"]=="river" and last["player_count"]==4
    args=dict(database_id=context["database_id"],hand="BR9",index=last["index"],
              profile=RULE,complete=True,ranges=["4c5d"],samples=1000,seed=787)
    with pytest.raises(ValueError,match="odd"):
        run("night_analyze",args)
    result=run("night_analyze",dict(args,odd_clockwise=True))
    row=result["models"][0]
    assert row["equity"]["ties"]==1 and row["sampling"]["method"]=="exact"
    assert result["pot_odds"]==pytest.approx(39/251)
    assert row["call"]["end_chips"]==125 and row["fold"]["end_chips"]==39
    assert row["call"]["immediate_usd"]==0 and row["fold"]["immediate_usd"]==0
    assert row["call"]["icm_usd"]==pytest.approx(exhaustive_icm([125,69,226,60],RULE["payouts"])[0])
    assert row["fold"]["icm_usd"]==pytest.approx(exhaustive_icm([39,69,312,60],RULE["payouts"])[0])
    with pytest.raises(ValueError,match="roster"):
        run("night_analyze",dict(args,complete=False,odd_clockwise=True))
    # Neither a showdown reveal nor reordered payout text may become a prefix input.
    mutated=four_seats().replace("Hero collected 125", "*** SHOWDOWN ***\nV: shows [9c 9d]\nHero collected 125")
    assert prefix(four_seats(),last["index"])==prefix(mutated,last["index"])


def test_two_simultaneous_busts_split_two_bounties_not_one():
    tested=resolve([100,100,20,20],[100,100,20,20],[9,9,1,1],
                   profile(1,RULE),button=0)
    assert tested["stacks"]==(120,120,0,0)
    assert tested["shares"]==(1,1,0,0)
    assert tested["bounty_values"]==(1.5,1.5,0,0)
    assert sum(tested["prize_values"])==pytest.approx(14)
    assert tested["prize_values"]==pytest.approx([5.5,5.5,2,1])


def test_exact_extreme_weights_zero_blocked_and_no_pokerok_default():
    eq=equity(["As","Ad"],["2c","3s","4d","9c","Th"],["KsKd:100,9h9d:0,AsKh:100"])
    assert eq["method"]=="exact" and eq["iterations"]==1 and eq["win"]==1
    with pytest.raises(ValueError,match="empty"):
        equity(["As","Ad"],["2c","3s","4d","9c","Th"],["9h9d:0,AsKh:100"])
    with pytest.raises(ValueError,match="Explicit"):
        profile(1,{"room":"PokerOK"})
    with pytest.raises(ValueError,match="supported range"):
        profile(1,{**RULE,"outcomes":[[1,float("nan")]]})
