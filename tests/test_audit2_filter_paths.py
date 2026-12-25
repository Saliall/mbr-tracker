"""Generate two independent table populations; assert source identity after each navigation."""
import itertools
import random
from contextlib import closing

from audit2.filters.raw_oracle import parse
from explorer import explore
from night_stats import detail
from store import connect, import_paths


def history(i, rng):
    # Same keys (dates, initials, payouts) are deliberately common across hands.
    stage="rush" if i%2 else "final"
    size=5 if stage=="rush" else 9
    bb=rng.choice([20,40,80])
    level=rng.randrange(1,4)
    buy=rng.choice(["1","3"])
    day=rng.choice(["01","02","03"])
    cards=rng.choice(["As Kd","Ah Kc","As Ks","Qc Qd"])
    hero_pos=rng.choice(["BTN","CO","BB"])
    caller=rng.choice([True,False])
    labels=["BTN","SB","BB","U","CO"]
    stack=rng.choice([9,10,19,20])*bb
    rows=[f"Poker Hand #BR{i}: Tournament #{i%7+1}, Mystery Battle Royale ${buy} Hold'em No Limit - Level {level}({bb//2}/{bb}(0)) - 2026/01/{day} 06:00:00",
          f"Table '1' {size}-max Seat #1 is the button"]
    rows += [f"Seat {j}: {n} ({stack} in chips)" for j,n in enumerate(labels,1)]
    rows += [f"SB: posts small blind {bb//2}",f"BB: posts big blind {bb}","*** HOLE CARDS ***",
             f"Dealt to Hero [{cards}]","U: folds","CO: folds",f"BTN: raises {bb} to {2*bb}","SB: folds"]
    if caller:
        rows.extend([f"BB: calls {bb}","*** FLOP *** [2s 3d 4c]","BB: checks",f"BTN: bets {bb}","BB: folds"])
        pot=bb*4+bb//2
    else:
        rows.append("BB: folds")
        pot=bb*2+bb//2
    rows.extend([f"Uncalled bet ({bb}) returned to BTN",f"BTN collected {pot} from pot","*** SUMMARY ***",f"Total pot {pot} | Rake 0"])
    import re
    return re.sub(r"\b"+hero_pos+r"\b","Hero","\n".join(rows)),stage,hero_pos


def ordered(c, req):
    ids=[]
    for page in itertools.count():
        result=explore(c,{**req,"page":True,"sort":"played","descending":False,"offset":100*page})
        ids.extend(row["id"] for row in result["rows"])
        if len(ids)>=result["count"]:
            assert len(ids)==len(set(ids))==result["count"]
            return ids
        assert result["rows"]


def test_generated_navigation_roundtrip(tmp_path):
    rng=random.Random(926751)
    records=[history(i,rng) for i in range(1001,1289)]
    source=[(parse(raw),stage,pos) for raw,stage,pos in records]
    # Reverse physical file order. Calendar-day ties break by source hand ID.
    p=tmp_path/"generated.txt"
    p.write_text("\n\n".join(raw for raw,*_ in reversed(records)),encoding="utf-8")
    with closing(connect(":memory:")) as c:
        _,errors=import_paths(c,[p])
        assert not errors

        def expect(stage,conditions):
            return [f.key for f,_,_ in sorted(
                (x for x in source if x[1]==stage and all(test(x[0],x[2]) for test in conditions)),
                key=lambda x:(x[0].day,x[0].key))]

        for stage in ("rush","final"):
            base={"stage":stage}
            universe=expect(stage,[])
            assert len(universe)==144
            assert ordered(c,base)==universe  # crosses the real 100-row UI page
            predicates=[
                ({"bb_from":40,"bb_to":80},lambda f,p:40<=f.bb<=80),
                ({"min_bb":10,"max_bb":20},lambda f,p:10<=f.depth<20),
                ({"date_from":"2026/01/02","date_to":"2026/01/03"},lambda f,p:f.day=="2026/01/02"),
                ({"chosen":["CO","BTN"]},lambda f,p:p in ("CO","BTN")),
                ({"buyin":"1"},lambda f,p:f.buy=="1"),
                ({"level":"2"},lambda f,p:f.level==2),
                ({"hero_card":"As"},lambda f,p:"As" in f.cards),
            ]
            for indexes in itertools.combinations(range(len(predicates)),3):
                ops=[predicates[i] for i in indexes]
                req={**base}
                for add,_ in ops:req.update(add)
                expected=expect(stage,[t for _,t in ops])
                assert ordered(c,req)==expected
                assert ordered(c,dict(reversed(req.items())))==expected
            simple={**base,"research":{"holding":["AKo"],"pre_event":"open"}}
            expected=expect(stage,[lambda f,p:f.holding=="AKo" and p=="BTN"])
            assert expected and ordered(c,simple)==expected
            scoped={**base,"research":{"tree":{"v":1,"kind":"holding","value":"AKo"}},"stat":"RFI","stat_outcome":"hits"}
            assert ordered(c,scoped)==expected
            # RFI opportunities come from both CO (a first-in fold) and BTN (the opener).
            matrix=detail(c,dict(base,stat="RFI",research={"holding":["AKo"]}))
            opps=expect(stage,[lambda f,p:f.holding=="AKo" and p in ("CO","BTN")])
            assert (matrix["hits"],matrix["opportunities"])==(len(expected),len(opps))
            assert ordered(c,{**scoped,"stat_outcome":"missed"})==[k for k in opps if k not in expected]
            replay=explore(c,{"replay_ids":list(reversed(expected))})
            assert [r["id"] for r in replay["rows"]]==list(reversed(expected))
            # Contradict a parent position, remove only that constraint, reset and restore.
            assert ordered(c,{**simple,"position":"BB","chosen":["BTN"]})==[]
            assert ordered(c,simple)==expected
            assert ordered(c,base)==universe
