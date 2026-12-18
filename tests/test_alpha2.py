"""Regression cases for decision opportunities, exact ties and upgrade."""
import pytest

import core
import ev
import store
from tests.fixtures import allin, walk


def test_preflop_walk_not_a_decision():
    h = core.parse(walk())
    assert "VPIP" not in h.hero.stats
    assert "PFR" not in h.hero.stats
    assert h.players["UTG"].stats["VPIP"] == (0, 1)
    assert h.players["UTG"].stats["PFR"] == (0, 1)


def test_wtsd_runout_separate_from_postflop_decision():
    h = core.parse(allin())
    assert h.hero.stats["WTSD"] == (1, 1)
    assert "WTSD postflop" not in h.hero.stats


def flop_decision():
    return (allin()
            .replace("Hero: raises 56 to 96 and is all-in", "Hero: calls 40")
            .replace("UTG: calls 56 and is all-in\n", "")
            .replace("Hero: shows [As Ad]\nUTG: shows [Ks Kd]\n", "")
            .replace("*** FLOP *** [2c 3c 4d]",
                     "*** FLOP *** [2c 3c 4d]\nUTG: bets 56 and is all-in\n"
                     "Hero: calls 56 and is all-in\nHero: shows [As Ad]\nUTG: shows [Ks Kd]"))


def test_wtsd_postflop_actual_decision():
    h = core.parse(flop_decision())
    assert h.hero.stats["WTSD"] == (1, 1)
    assert h.hero.stats["WTSD postflop"] == (1, 1)


def odd_tie():
    # One odd dead chip: five antes of 5; blinds 10/20; two 100-chip stacks.
    return (allin().replace("20(4)", "20(5)").replace("ante 4", "ante 5")
            .replace("raises 56 to 96", "raises 55 to 95").replace("calls 56", "calls 55")
            .replace("2c 3c 4d", "Tc Jc Qc").replace("7s", "Kc").replace("9h", "Ac")
            .replace("Hero collected 242 from pot", "Hero collected 123 from pot\nUTG collected 122 from pot")
            .replace("Total pot 242", "Total pot 245"))


def test_odd_chip_tie_expected_not_actual_rounding():
    h = core.parse(odd_tie())
    assert h.hero.won == 123
    expected = ev.payout([h.hero, h.players["UTG"]], (), [3], [245]) - 100
    adjusted, status = ev.adjusted(h)
    assert status == "adjusted"
    assert adjusted == pytest.approx(expected, abs=1e-8)


def test_existing_db_reanalysis_preserves_raw(tmp_path):
    p = tmp_path / "hands.txt"
    p.write_text(walk(), encoding="utf-8")
    db = tmp_path / "tracker.sqlite"
    c = store.connect(db)
    try:
        assert store.import_paths(c, [p])[0] == {"rush": 1}
        # Simulate the old derived-stat rows in an alpha.1 database.
        with c:
            c.execute("INSERT OR REPLACE INTO stats VALUES ('BR1','Hero','VPIP',0,1)")
            c.execute("PRAGMA user_version=0")
        before = tuple(c.execute("SELECT id,raw,digest,net FROM hands").fetchone())
    finally:
        c.close()
    c = store.connect(db)
    try:
        assert tuple(c.execute("SELECT id,raw,digest,net FROM hands").fetchone()) == before
        assert not c.execute("SELECT 1 FROM stats WHERE name='Hero' AND stat='VPIP'").fetchone()
        assert c.execute("PRAGMA user_version").fetchone()[0] == store.ANALYSIS_VERSION
        assert store.import_paths(c, [p])[0] == {"duplicates": 1}
    finally:
        c.close()


def test_reanalysis_rolls_back_if_saved_hand_cannot_be_parsed(tmp_path):
    p = tmp_path / "hands.txt"
    p.write_text(walk(1) + "\n" + walk(2), encoding="utf-8")
    db = tmp_path / "tracker.sqlite"
    c = store.connect(db)
    try:
        assert store.import_paths(c, [p])[0] == {"rush": 2}
        with c:
            c.execute("INSERT OR REPLACE INTO stats VALUES ('BR1','Hero','VPIP',0,1)")
            c.execute("UPDATE hands SET raw='broken' WHERE id='BR2'")
            c.execute("PRAGMA user_version=0")
    finally:
        c.close()
    with pytest.raises(ValueError):
        store.connect(db)
    c = store.connect(db, migrate=False)
    try:
        assert c.execute("PRAGMA user_version").fetchone()[0] == 0
        assert c.execute("SELECT hits,opps FROM stats WHERE hand_id='BR1' AND name='Hero' AND stat='VPIP'").fetchone() is not None
        assert c.execute("SELECT count(*) FROM hands").fetchone()[0] == 2
    finally:
        c.close()
