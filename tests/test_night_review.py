from contextlib import closing
from night_review import fetch_page, review
from store import connect,import_paths
from tests.test_night_analyzer import river
from tests.test_night_math import custom

def test_review_only_scores_explicit_supported_scenarios(tmp_path):
    p=tmp_path/"archive.txt"
    p.write_text(river(),encoding="utf-8")
    with closing(connect(":memory:")) as c:
        _,errors=import_paths(c,[p])
        assert not errors
        freeze=fetch_page(c,{"filters":{"buyin":"2.50"}},database_id=55)
        assert freeze["database_id"]==55 and len(freeze["rows"])==1
    pending=review(freeze,{})
    a=pending["items"][0]
    assert a["action"]=="call" and a["action_index"]>=0 and a["loss_usd"] is None
    r=review(freeze,dict(range="9h9d",profile=custom(),complete=True,assumed=True))
    b=r["items"][0]
    assert b["loss_usd"]>0
    assert b["analysis"]["input"]["hand"]==b["id"]
