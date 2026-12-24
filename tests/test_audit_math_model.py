from contextlib import closing
from fractions import Fraction
from math import isclose, sqrt

from hypothesis import assume, given, settings, strategies as st
import pytest

from audit.math.model_oracle import race_probabilities
from audit.math.raw_oracle import checkpoints
from explorer import explore
from mbr_math import icm
from night_math import profile
from night_ranges import equity
from tests.fixtures import walk
from tests.test_financial import summary
import store


@settings(max_examples=100, derandomize=True, deadline=None)
@given(st.lists(st.integers(0,200),min_size=2,max_size=7))
def test_icm_exponential_race_oracle(stacks):
    assume(any(stacks))
    probs=race_probabilities(stacks,3)
    prizes=(4,3,2)
    got=icm(stacks,1)
    for i,row in enumerate(probs):
        assert got.places[i]==pytest.approx(list(map(float,row)),abs=1e-12)
        assert got.usd[i]==pytest.approx(float(sum(q*x for q,x in zip(row,prizes))),abs=1e-12)
    # Global rescaling of chips cannot change places.
    scaled=icm([v*3 for v in stacks],1)
    assert got.usd==pytest.approx(scaled.usd,abs=1e-12)


def test_weighted_collision_and_split_oracle():
    # Hero has a set of threes. Either KK makes a winning set of kings,
    # but the two villains cannot hold the same Kd. Product masses:
    # KK x JJ = 1/8; 22 x KK = 1/4; 22 x JJ = 1/4 (Hero wins).
    r=equity(["3c","3d"],["3s","Kc","8h","9d","Tc"],["KdKh:50,2c2d:100","KdKs:25,JcJd:25"])
    # losing mass (KK,JJ) and (22,KK) vs winning mass (22,JJ).
    assert r["method"]=="exact" and r["iterations"]==3
    assert (r["win"],r["loss"],r["ties"],r["equity"])==pytest.approx((2/5,3/5,0,2/5))


def test_cash_roi_reconcile_mixed_and_reimport(tmp_path):
    with closing(store.connect(":memory:")) as c:
        paths=[]
        for i,s in enumerate([summary(1,payout="$2"),summary(2,cost="$0.125+$0.02+$0.105",nominal="0.25",payout="$0")]):
            p=tmp_path/f"{i}.txt";p.write_text(s,encoding="utf-8");paths.append(p)
        for ordered in [paths,list(reversed(paths))]:
            assert not store.import_paths(c,ordered)[1]
            r=explore(c,{"financial":True})
            assert r["total"]=={"count":2,"cost":125,"payout":200,"profit":75,"roi":60.0,"average":37.5}
            assert r["graph"]==[[0,0],[1,100],[2,75]]
            assert {x["buyin"]:(x["count"],x["roi"]) for x in r["rows"]}=={100:(1,100),25:(1,-100)}


def test_per_hand_blinds_not_average_level(tmp_path):
    with closing(store.connect(":memory:")) as c:
        p=tmp_path/"hands.txt"
        p.write_text(walk(1,10,20,4)+"\n"+walk(2,30,60,1).replace("00:00:00","00:01:00"),encoding="utf-8")
        assert not store.import_paths(c,[p])[1]
        expect=Fraction(100,2)*(Fraction(26,20)+Fraction(34,60))
        r=explore(c,{"stage":"rush","breakdown":True})
        assert r["summary"]["bb100"]==pytest.approx(float(expect))
        assert r["summary"]["evbb100"]==pytest.approx(float(expect))
        assert r["summary"]["chips"]==60
        assert r["graph"][-1]==pytest.approx([2,float(expect)/50,float(expect)/50])
        assert r["breakdown"]["non_showdown"][-1]==pytest.approx(float(expect)/50)


def test_custom_bounty_variance_and_means():
    p=profile("1", {"room":"synthetic","payouts":[4,3,2],"outcomes":[["1","0.8"],["6","0.2"]]})
    assert p["mean"]==2 and p["variance"]==4
    for buyin, mu in zip(("0.25","1","3","10","25"),(.236249997,.945,2.835,9.45,23.6249998)):
        p=profile(buyin,{"official":"gg-eu-mbr-2026-12-19"})
        assert isclose(p["mean"],mu,abs_tol=1e-13)
        assert p["payouts"]==tuple(float(buyin)*x for x in [4,3,2])


@pytest.mark.parametrize("bad",[[],[[1,0],[2,3]],[[0,0],[1,2]],[[0,0],[1,2],[1,2],[2,4]],[[0,0],[2,4],[1,2]],[[0,1],[2,4]]])
def test_graph_oracle_rejects_missing_or_duplicate_checkpoints(bad):
    with pytest.raises(AssertionError):
        checkpoints(bad,2)


def test_sampling_uncertainty_is_not_bounty_variance():
    from night_analyzer import money_sampling
    eq={"method":"Monte Carlo","iterations":101}
    s=money_sampling(eq,[(.5,{"monetary_usd":1}),(.5,{"monetary_usd":3})],2,.4,(1,3))
    assert s["stderr_usd"]==pytest.approx(sqrt(1/100))
    assert s["delta_ci95"][0]<.4<s["delta_ci95"][1]

