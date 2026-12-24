"""No cards remain to come after a river-only all-in. No fold-card imputation."""
from core import parse
from ev import adjusted
from tests.test_decision_state import archive


def river_only():
    return archive({"Hero":100, "V":100}, """Hero: calls 10
V: checks
*** FLOP *** [2c 4d 7s]
V: checks
Hero: checks
*** TURN *** [2c 4d 7s] [9h]
V: checks
Hero: checks
*** RIVER *** [2c 4d 7s 9h] [Kc]
V: bets 80 and is all-in
Hero: calls 80 and is all-in
*** SHOWDOWN ***""",200)


def test_river_only_unrevealed_cards_do_not_lower_coverage():
    h = parse(river_only())
    assert len(h.players["V"].cards) == 0
    assert adjusted(h) == (100.0,"river")


def test_unknown_flop_lock_still_unresolved():
    text = river_only().replace("V: bets 80 and is all-in\nHero: calls 80 and is all-in\n", "")
    text = text.replace("V: checks\nHero: checks\n*** TURN", "V: bets 80 and is all-in\nHero: calls 80 and is all-in\n*** TURN")
    text = text.replace("V: checks\nHero: checks\n*** RIVER", "*** RIVER")
    assert adjusted(parse(text)) == (100.0,"unresolved")


def test_status_only_migration_is_selective_idempotent_and_rollback_safe(tmp_path):
    import sqlite3
    from contextlib import closing
    import pytest
    import store
    from ev import repair_river_coverage

    a = river_only()
    b = a.replace("#BR9:", "#BR10:").replace("V: bets 80 and is all-in\nHero: calls 80 and is all-in\n", "")
    b = b.replace("V: checks\nHero: checks\n*** TURN", "V: bets 80 and is all-in\nHero: calls 80 and is all-in\n*** TURN")
    b = b.replace("V: checks\nHero: checks\n*** RIVER", "*** RIVER")
    f = tmp_path / "hands.txt"
    f.write_text(a + "\n" + b, encoding="utf-8")
    with closing(store.connect(tmp_path/"local.db")) as c:
        assert not store.import_paths(c, [f])[1]
        with c:
            c.execute("UPDATE hands SET ev_status='unresolved'")
        before = [tuple(x) for x in c.execute("SELECT id,raw,digest,net,ev FROM hands ORDER BY id")]
        with pytest.raises(sqlite3.IntegrityError):
            with c:
                c.execute("CREATE TRIGGER stop_ev BEFORE UPDATE OF ev_status ON hands BEGIN SELECT RAISE(ABORT,'test rollback'); END")
                repair_river_coverage(c)
        assert not c.execute("SELECT 1 FROM hands WHERE ev_status!='unresolved'").fetchone()
        c.execute('DROP TRIGGER stop_ev')
        with c:
            assert repair_river_coverage(c) == 1
            assert repair_river_coverage(c) == 0
        assert list(c.execute("SELECT ev_status FROM hands WHERE id='BR9'"))[0][0] == "river"
        assert list(c.execute("SELECT ev_status FROM hands WHERE id='BR10'"))[0][0] == "unresolved"
        assert before == [tuple(x) for x in c.execute("SELECT id,raw,digest,net,ev FROM hands ORDER BY id")]
