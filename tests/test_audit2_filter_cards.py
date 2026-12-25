"""Partial actual deals and non-evidence after the summary; literal source ID expectations."""
from contextlib import closing

from explorer import explore
from hand_replay import load_replay
from night_stats import detail
from store import connect, import_paths
from tests.fixtures import walk


def test_partial_deal_and_trailer_are_not_full_known_deals(tmp_path):
    examples = [
        walk(301).replace("Dealt to Hero [As Ad]", "Dealt to Hero [As]"),
        walk(302).replace("Dealt to Hero [As Ad]", "Dealt to Hero")+ "Dealt to Hero [As Kd]\n",
        walk(303).replace("Dealt to Hero [As Ad]", "Dealt to Hero [As Kd]"),
        walk(304).replace("Dealt to Hero [As Ad]", "Dealt to Hero [Qc Qd]"),
    ]
    p=tmp_path/"synthetic.txt"
    p.write_text("\n\n".join(examples),encoding="utf-8")
    with closing(connect(":memory:")) as c:
        _, errors=import_paths(c,[p])
        assert not errors

        def ids(**filters):
            return {r["id"] for r in explore(c, dict(filters,stage="rush",page=True))["rows"]}

        assert ids(hero_card="As")=={"BR301","BR303"}
        assert ids(hero_card="Kd")=={"BR303"}
        assert ids(hero_card="As",hero_card2="Kd")=={"BR303"}
        assert ids(research={"holding":["AKo"]})=={"BR303"}
        assert ids(research={"tree":{"kind":"not","v":1,"items":[{"kind":"card","value":"Kd"}]}})=={"BR304"}
        assert detail(c,dict(stage="rush",stat="@sample"))["known_hands"]==2


def test_replay_does_not_disclose_fake_summary_deal(tmp_path):
    sample=walk(302).replace("Dealt to Hero [As Ad]","Dealt to Hero")+"Dealt to Hero [As Kd]\n"
    p=tmp_path/"synthetic.txt"
    p.write_text(sample,encoding="utf-8")
    with closing(connect(":memory:")) as c:
        assert not import_paths(c,[p])[1]
        assert all(not f["hero_cards"] for f in load_replay(c,"BR302")["frames"])


def test_adjacent_partial_deals_are_combined_within_initial_block(tmp_path):
    examples=[
        walk(311).replace("Dealt to Hero [As Ad]","Dealt to Hero [As]\n \t\nDealt to Hero [Ad]"),
        walk(312).replace("Dealt to Hero [As Ad]","Dealt to Hero [As]\nDealt to Hero [As Ad]"),
    ]
    p=tmp_path/"enriched.txt"
    p.write_text("\n\n".join(examples),encoding="utf-8")
    with closing(connect(":memory:")) as c:
        assert not import_paths(c,[p])[1]
        for filt in ({"hero_card":"Ad"},{"research":{"holding":["AA"]}}):
            rows=explore(c,dict(filt,stage="rush",page=True))["rows"]
            assert {r["id"] for r in rows}=={"BR311","BR312"}
        assert detail(c,dict(stage="rush",stat="@sample"))["known_hands"]==2
        for key in ("BR311","BR312"):
            assert ["As","Ad"] in [f["hero_cards"] for f in load_replay(c,key)["frames"]]


def test_reference_model_recognizes_partial_enrichment_and_ignores_late_text():
    from audit2.filters.raw_oracle import parse
    many=walk(313).replace("Dealt to Hero [As Ad]","Dealt to Hero [As]\n\t \nDealt to Hero [Ad]")
    late=walk(314).replace("Dealt to Hero [As Ad]","Dealt to Hero").replace("UTG: folds","UTG: folds\nDealt to Hero [As Ad]")
    assert (parse(many).holding,parse(many).cards)==("AA",{"As","Ad"})
    assert (parse(late).holding,parse(late).cards)==("",set())
