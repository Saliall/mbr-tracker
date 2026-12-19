"""The new playable analysis view must never display actions/cards after the selected decision."""
from contextlib import closing
import json

import store
from night_archive import route
from tests.test_night_analyzer import river


def test_decision_table_is_a_real_prefix_with_no_future_board_or_opponent_cards(tmp_path):
    p=tmp_path/"synthetic.txt"
    p.write_text(river(),encoding="utf-8")
    with closing(store.connect(tmp_path/"archive.db")) as c:
        assert store.import_paths(c,[p])[0]=={"final":1}
        early=route(c,"night_table",{"hand":"BR9","index":0,"database_id":1},database_id=1)
        latest=route(c,"night_table",{"hand":"BR9","index":3,"database_id":1},database_id=1)
        assert not early["board"] and len(latest["board"])==5
        assert early["hole"]==["As","Ad"]
        assert len(latest["actions"])>len(early["actions"])
        assert all("cards" not in p for p in latest["players"])
        assert "collect" not in json.dumps(latest["actions"])
        assert latest["bb"]>0
