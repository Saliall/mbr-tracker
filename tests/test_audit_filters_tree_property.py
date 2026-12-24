"""Adversarial three-valued set algebra: expected decisions are not SQL calls."""
from contextlib import closing

from hypothesis import given, settings, strategies as st
from explorer import explore
from store import connect

HANDS=(
    ("T1","BB", 0, "As Kd"), ("T2","BTN",-1,None),
    ("T3",None, 1, "Qh Qc"), ("T4","SB",None,None),
    ("T5","BB", 0, None), ("T6","CO",-20,"Ac Ks"),
)
LEAVES=(
    {"kind":"holding","value":"AKo"},{"kind":"position","value":"BB"},
    {"kind":"net","min":0},{"kind":"net","max":0},
)
TREE=st.recursive(st.sampled_from(LEAVES),
    lambda s:st.one_of(st.builds(lambda x:{"kind":"not","items":[x]},s),
                       st.builds(lambda k,x,y:{"kind":k,"items":[x,y]},st.sampled_from(["and","or"]),s,s)),
    max_leaves=5)


def reference(node,h):
    key=node["kind"];ident,pos,net,cards=h
    if key=="holding":return cards in ("As Kd","Ac Ks") if cards else None
    if key=="position":return pos=="BB" if pos else None
    if key=="net":return None if net is None else net>=0 if "min" in node else net<=0
    values=[reference(v,h) for v in node["items"]]
    if key=="not":return None if values[0] is None else not values[0]
    if key=="or":return True if True in values else None if None in values else False
    return False if False in values else None if None in values else True


def test_generated_kleene_trees_match_exact_ids():
    with closing(connect(":memory:")) as c:
        for i,p,n,cards in HANDS:
            raw="Dealt to Hero"+(f" [{cards}]" if cards else "")
            c.execute("INSERT INTO hands(id,tournament,stage,played,bb,net,ev,raw,digest) VALUES(?,1,'rush','2026/01/01',20,?,0,?,'x')",(i,n,raw))
            c.execute("INSERT INTO players(hand_id,name,position,stack,cards) VALUES(?,'Hero',?,100,'[]')",(i,p))
        @given(TREE)
        @settings(max_examples=150, deadline=None, derandomize=True, database=None)
        def run(tree):
            # Backend intentionally rejects nesting deeper than five levels.
            def depth(t):return 1+max((depth(x) for x in t.get("items",())),default=0)
            if depth(tree)>6: return
            expect={h[0] for h in HANDS if reference(tree,h) is True}
            got=explore(c,{"stage":"rush","research":{"tree":{"v":1,**tree}},"page":True})
            assert got["count"]==len(expect)
            assert {r["id"] for r in got["rows"]}==expect
        run()
