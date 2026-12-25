"""Chronological proof of a boundary must not depend on lexicographic hand IDs."""
from contextlib import closing
import pytest

from store import connect, import_paths
from tests.fixtures import walk
from tests.test_real_integrity import short_to_final, write
from tests.test_ux_import import early, finished_summary


@pytest.mark.parametrize("side,matching_first", [
    ("before", False), ("before", True), ("after", False), ("after", True),
])
def test_unordered_boundary_witnesses_are_not_proof(tmp_path, side, matching_first):
    # The reference time is shared by two 5-max predecessors (or 9-max
    # successors); only one has continuous chips. Source IDs prove identity,
    # not which event occurred first. Both short hands must stay unknown.
    chain = short_to_final()
    witnesses = chain.split("Poker Hand #")
    idx = 1 if side == "before" else -1
    match = "Poker Hand #" + witnesses[idx].strip()
    wrong = match.replace("Hero (688" if side=="before" else "Hero (714", "Hero (900")
    old = "BR1:" if side=="before" else "BR33:"
    chain=chain.replace(match, match.replace(old,"BR60:" if matching_first else "BR80:"))
    wrong=wrong.replace(old,"BR80:" if matching_first else "BR60:")
    source=write(tmp_path,"archive.txt",chain+"\n"+wrong)
    summary=write(tmp_path,"summary.txt",finished_summary(place=8))
    with closing(connect(":memory:")) as db:
        _,errors=import_paths(db,[source,summary])
        assert errors==[]
        assert [x[0] for x in db.execute("SELECT stage FROM hands WHERE table_size IN(3,4) ORDER BY id")]==["unknown","unknown"]
        assert not db.execute("SELECT 1 FROM stats WHERE hand_id IN ('BR31','BR32')").fetchone()


def test_completed_final_phase_cannot_return_to_inferred_rush(tmp_path):
    # Direct 5/9 headers remain archived as given. Their contradictory order
    # cannot prove a provisional hand: it is not allowed to start a second Rush.
    before = early().replace("00:00:00","00:01:00")
    after = walk(33).replace("Hero (2004","Hero (740").replace("00:00:00","00:03:00")
    # Use a valid HU walk with 4 ante, 10/20: Hero in BB receives +14.
    middle = """Poker Hand #BR32: Tournament #1, Mystery Battle Royale $1 Hold'em No Limit - Level1(10/20(4)) - 2026/01/01 00:02:00
Table '1' 2-max Seat #1 is the button
Seat 1: Villain (500 in chips)
Seat 2: Hero (714 in chips)
Villain: posts the ante 4
Hero: posts the ante 4
Villain: posts small blind 10
Hero: posts big blind 20
*** HOLE CARDS ***
Dealt to Hero [As Ad]
Villain: folds
Uncalled bet (10) returned to Hero
Hero collected 28 from pot
*** SUMMARY ***
Total pot 28 | Rake 0"""
    after=after.replace("Hero (740","Hero (728")
    source=write(tmp_path,"archive.txt","\n".join([walk(50).replace("5-max","9-max"),before,middle,after]))
    with closing(connect(":memory:")) as db:
        _,errors=import_paths(db,[source])
        assert errors==[]
        assert db.execute("SELECT stage FROM hands WHERE id='BR32'").fetchone()[0]=="unknown"
