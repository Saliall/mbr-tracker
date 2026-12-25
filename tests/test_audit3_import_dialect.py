"""Frozen synthetic dialect and ante-exhausted blind (audit III)."""
import pytest
import core
import decision_state

H853000020017 = "Poker Hand #BR853000020017: Tournament #75000002, Mystery Battle Royale $1 Hold'em No Limit - Level1(10/20(4)) - 2025/09/22 00:07:52\nTable '36' 5-max Seat #1 is the button\nSeat 1: Hero (4791 in chips)\nSeat 2: Sim12 (916 in chips)\nSeat 5: Sim06 (718 in chips)\nSim12: posts the ante 4\nSim06: posts the ante 4\nHero: posts the ante 4\nSim12: posts small blind 10\nSim06: posts big blind 20\n*** HOLE CARDS ***\nDealt to Hero [Kc 9h]\nDealt to Sim12\nDealt to Sim06\nHero: calls 20\nSim12: calls 10\nSim06: checks\n*** FLOP *** [Ts 4s 2h]\nSim12: checks\nSim06: checks\nHero: checks\n*** TURN *** [Ts 4s 2h] [5c]\nSim12: checks\nSim06: checks\nHero: checks\n*** RIVER *** [Ts 4s 2h 5c] [3c]\nSim12: bets 20\nSim06: calls 20\nHero: calls 20\nHero: mucks hand\nSim12: shows [Th 8c]\nSim06: mucks hand\n*** SHOWDOWN ***\nSim12 collected 132 from pot\n*** SUMMARY ***\nTotal pot 132 | Rake 0\nBoard [Ts 4s 2h 5c 3c]\nSeat 1: Hero (button) mucked\nSeat 2: Sim12 (small blind) showed [Th 8c] and won (132)\nSeat 5: Sim06 (big blind) mucked"

H853000020036 = "Poker Hand #BR853000020036: Tournament #75000002, Mystery Battle Royale $1 Hold'em No Limit - Level5(50/100(20)) - 2025/09/22 00:09:10\nTable '1' 9-max Seat #2 is the button\nSeat 1: Sim14 (3589 in chips)\nSeat 2: Sim11 (1865 in chips)\nSeat 3: Sim01 (492 in chips)\nSeat 4: Sim08 (3266 in chips)\nSeat 5: Sim12 (3580 in chips)\nSeat 6: Sim04 (6 in chips)\nSeat 7: Hero (4493 in chips)\nSeat 8: Sim16 (355 in chips)\nSeat 9: Sim02 (354 in chips)\nSim01: posts the ante 20\nSim08: posts the ante 20\nSim12: posts the ante 20\nSim04: posts the ante 6 and is all-in\nHero: posts the ante 20\nSim16: posts the ante 20\nSim02: posts the ante 20\nSim14: posts the ante 20\nSim11: posts the ante 20\nSim01: posts small blind 50\nSim08: posts big blind 100\n*** HOLE CARDS ***\nDealt to Sim14\nDealt to Sim11\nDealt to Sim01\nDealt to Sim08\nDealt to Sim12\nDealt to Sim04\nDealt to Hero [5d Js]\nDealt to Sim16\nDealt to Sim02\nSim12: calls 100\nHero: calls 100\nSim16: folds\nSim02: calls 100\nSim14: calls 100\nSim11: calls 100\nSim01: raises 372 to 472 and is all-in\nSim08: calls 372\nSim12: folds\nHero: raises 373 to 845\nSim02: folds\nSim14: calls 745\nSim11: folds\nSim08: calls 373\n*** FLOP *** [Qs Qd Td]\nSim08: checks\nHero: checks\nSim14: checks\n*** TURN *** [Qs Qd Td] [Kh]\nSim08: checks\nHero: checks\nSim14: bets 101\nSim08: folds\nHero: folds\nUncalled bet (101) returned to Sim14\nSim01: shows [6d As]\nSim04: shows [Jc 9s]\nSim14: shows [5s Ad]\n*** RIVER *** [Qs Qd Td Kh] [8d]\n*** SHOWDOWN ***\nSim01 collected 1150 from pot\nSim04 collected 54 from pot\nSim14 collected 2269 from pot\n*** SUMMARY ***\nTotal pot 3473 | Rake 0\nBoard [Qs Qd Td Kh 8d]\nSeat 1: Sim14 showed [5s Ad] and won (2269)\nSeat 2: Sim11 (button) folded before Flop\nSeat 3: Sim01 (small blind) showed [6d As] and won (1150)\nSeat 4: Sim08 (big blind) folded on the Turn\nSeat 5: Sim12 folded before Flop\nSeat 6: Sim04 showed [Jc 9s] and won (54)\nSeat 7: Hero folded on the Turn\nSeat 8: Sim16 folded before Flop\nSeat 9: Sim02 folded before Flop"

H853000030082 = "Poker Hand #BR853000030082: Tournament #75000003, Mystery Battle Royale $3 Hold'em No Limit - Level5(50/100(20)) - 2025/09/22 00:49:24\nTable '1' 9-max Seat #6 is the button\nSeat 2: Sim02 (7155 in chips)\nSeat 3: Sim13 (1701 in chips)\nSeat 4: Sim03 (2472 in chips)\nSeat 5: Sim04 (1239 in chips)\nSeat 6: Sim06 (4481 in chips)\nSeat 7: Sim08 (31 in chips)\nSeat 8: Hero (921 in chips)\nSim08: posts the ante 20\nHero: posts the ante 20\nSim02: posts the ante 20\nSim13: posts the ante 20\nSim03: posts the ante 20\nSim04: posts the ante 20\nSim06: posts the ante 20\nSim08: posts small blind 11 and is all-in\nHero: posts big blind 100\n*** HOLE CARDS ***\nDealt to Sim02\nDealt to Sim13\nDealt to Sim03\nDealt to Sim04\nDealt to Sim06\nDealt to Sim08\nDealt to Hero [2c 6s]\nSim02: calls 100\nSim13: calls 100\nSim03: folds\nSim04: folds\nSim06: folds\nHero: checks\n*** FLOP *** [3s As 9d]\nHero: checks\nSim02: checks\nSim13: checks\n*** TURN *** [3s As 9d] [4h]\nHero: bets 801 and is all-in\nSim02: calls 801\nSim13: calls 801\n*** RIVER *** [3s As 9d 4h] [7h]\nSim02: checks\nSim13: checks\nSim08: shows [Jh Td]\nHero: shows [2c 6s]\nSim02: shows [2h Ac]\nSim13: shows [Tc 5h]\n*** SHOWDOWN ***\nSim02 collected 2854 from pot\n*** SUMMARY ***\nTotal pot 2854 | Rake 0\nBoard [3s As 9d 4h 7h]\nSeat 2: Sim02 showed [2h Ac] and won (2854)\nSeat 3: Sim13 showed [Tc 5h] and lost\nSeat 4: Sim03 folded before Flop\nSeat 5: Sim04 folded before Flop\nSeat 6: Sim06 (button) folded before Flop\nSeat 7: Sim08 (small blind) showed [Jh Td] and lost\nSeat 8: Hero (big blind) showed [2c 6s] and lost"

H853000040072 = "Poker Hand #BR853000040072: Tournament #75000004, Mystery Battle Royale $10 Hold'em No Limit - Level5(50/100(20)) - 2025/09/22 01:23:35\nTable '1' 9-max Seat #8 is the button\nSeat 1: Hero (76 in chips)\nSeat 2: Sim12 (972 in chips)\nSeat 3: Sim08 (3560 in chips)\nSeat 4: Sim04 (1966 in chips)\nSeat 5: Sim06 (980 in chips)\nSeat 6: Sim17 (242 in chips)\nSeat 7: Sim16 (784 in chips)\nSeat 8: Sim11 (8708 in chips)\nSeat 9: Sim09 (712 in chips)\nSim09: posts the ante 20\nHero: posts the ante 20\nSim12: posts the ante 20\nSim08: posts the ante 20\nSim04: posts the ante 20\nSim06: posts the ante 20\nSim17: posts the ante 20\nSim16: posts the ante 20\nSim11: posts the ante 20\nSim09: posts small blind 50\nHero: posts big blind 56 and is all-in\n*** HOLE CARDS ***\nDealt to Hero [Qh 8d]\nDealt to Sim12\nDealt to Sim08\nDealt to Sim04\nDealt to Sim06\nDealt to Sim17\nDealt to Sim16\nDealt to Sim11\nDealt to Sim09\nSim12: raises 100 to 200\nSim08: folds\nSim04: folds\nSim06: folds\nSim17: folds\nSim16: folds\nSim11: folds\nSim09: folds\nUncalled bet (144) returned to Sim12\nHero: shows [Qh 8d]\nSim12: shows [2d Jh]\n*** FLOP *** [Qs 6d Kc]\n*** TURN *** [Qs 6d Kc] [6s]\n*** RIVER *** [Qs 6d Kc 6s] [Kd]\n*** SHOWDOWN ***\nHero collected 342 from pot\n*** SUMMARY ***\nTotal pot 342 | Rake 0\nBoard [Qs 6d Kc 6s Kd]\nSeat 1: Hero (big blind) showed [Qh 8d] and won (342)\nSeat 2: Sim12 showed [2d Jh] and lost\nSeat 3: Sim08 folded before Flop\nSeat 4: Sim04 folded before Flop\nSeat 5: Sim06 folded before Flop\nSeat 6: Sim17 folded before Flop\nSeat 7: Sim16 folded before Flop\nSeat 8: Sim11 (button) folded before Flop\nSeat 9: Sim09 (small blind) folded before Flop"

H853003790069 = "Poker Hand #BR853003790069: Tournament #75000379, Mystery Battle Royale $10 Hold'em No Limit - Level6(75/150(30)) - 2025/09/26 15:57:38\nTable '1' 9-max Seat #7 is the button\nSeat 1: Sim13 (676 in chips)\nSeat 6: Sim11 (12764 in chips)\nSeat 7: Sim14 (4534 in chips)\nSeat 8: Hero (26 in chips)\nHero: posts the ante 26 and is all-in\nSim13: posts the ante 30\nSim11: posts the ante 30\nSim14: posts the ante 30\nSim13: posts big blind 150\n*** HOLE CARDS ***\nDealt to Sim13\nDealt to Sim11\nDealt to Sim14\nDealt to Hero [5s Ts]\nSim11: raises 150 to 300\nSim14: folds\nSim13: calls 150\n*** FLOP *** [Ah 5c 6c]\nSim13: checks\nSim11: bets 150\nSim13: raises 150 to 300\nSim11: calls 150\n*** TURN *** [Ah 5c 6c] [9c]\nSim13: checks\nSim11: bets 150\nSim13: calls 46 and is all-in\nUncalled bet (104) returned to Sim11\nHero: shows [5s Ts]\nSim13: shows [2h 4s]\nSim11: shows [4c Ac]\n*** RIVER *** [Ah 5c 6c 9c] [3s]\n*** SHOWDOWN ***\nSim11 collected 1408 from pot\n*** SUMMARY ***\nTotal pot 1408 | Rake 0\nBoard [Ah 5c 6c 9c 3s]\nSeat 1: Sim13 (big blind) showed [2h 4s] and lost\nSeat 6: Sim11 showed [4c Ac] and won (1408)\nSeat 7: Sim14 (button) folded before Flop\nSeat 8: Hero (small blind) showed [5s Ts] and lost"

H853002190074 = "Poker Hand #BR853002190074: Tournament #75000219, Mystery Battle Royale $10 Hold'em No Limit - Level9(200/400(80)) - 2025/09/24 16:51:09\nTable '1' 9-max Seat #3 is the button\nSeat 3: Sim06 (17532 in chips)\nSeat 9: Hero (468 in chips)\nHero: posts the ante 80\nSim06: posts the ante 80\nSim06: posts small blind 200\nHero: posts big blind 388 and is all-in\n*** HOLE CARDS ***\nDealt to Sim06\nDealt to Hero [Ac Jc]\nSim06: folds\nUncalled bet (188) returned to Hero\n*** SHOWDOWN ***\nHero collected 560 from pot\n*** SUMMARY ***\nTotal pot 560 | Rake 0\nSeat 3: Sim06 (button) (small blind) folded before Flop\nSeat 9: Hero (big blind) won (560)"

H853002390067 = "Poker Hand #BR853002390067: Tournament #75000239, Mystery Battle Royale $10 Hold'em No Limit - Level2(20/40(8)) - 2025/09/24 22:44:52\nTable '21' 5-max Seat #2 is the button\nSeat 1: Hero (37 in chips)\nSeat 2: Sim16 (2806 in chips)\nHero: posts the ante 8\nSim16: posts the ante 8\nSim16: posts small blind 20\nHero: posts big blind 29 and is all-in\n*** HOLE CARDS ***\nDealt to Hero [4d Ts]\nDealt to Sim16\nSim16: folds\nUncalled bet (9) returned to Hero\n*** SHOWDOWN ***\nHero collected 56 from pot\n*** SUMMARY ***\nTotal pot 56 | Rake 0\nSeat 1: Hero (big blind) won (56)\nSeat 2: Sim16 (button) (small blind) folded before Flop"

@pytest.mark.parametrize("raw,pot", [(H853000020017,132),(H853000020036,3473),(H853000030082,2854),(H853000040072,342),(H853003790069,1408),(H853002190074,560),(H853002390067,56)])
def test_frozen_valid_synthetic_dialect(raw,pot):
    h=core.parse(raw)
    assert h.pot == pot and sum(p.won for p in h.players.values()) == pot
    assert sum(p.paid for p in h.players.values()) == pot
    decision_state.decisions(raw)

def test_ante_exhausted_summary_sb_recovers_position_without_inventing_post():
    h=core.parse(H853003790069)
    assert h.hero.position == 'SB'
    assert h.hero.paid == 26 and h.hero.stack == 26
    assert not any(n=='Hero' and kind=='small blind' for st,n,kind,amount in h.actions)
    with pytest.raises(ValueError):
        core.parse(H853003790069.replace('Hero (small blind) showed','Hero showed').replace('Sim11 showed','Sim11 (small blind) showed'))

def test_muck_does_not_fold_or_publish_unknown_cards():
    h=core.parse(H853000020017)
    assert not h.players['Sim06'].folded and not h.players['Sim06'].cards
    assert h.players['Sim06'].stats['WTSD'] == (1,1)
    with pytest.raises(ValueError):
        core.parse(H853000020017.replace('Sim06: checks\nHero: checks\n*** TURN','Sim06: mucks hand\nHero: checks\n*** TURN'))

def test_forced_all_in_annotation_must_match_stack():
    forged=H853000020036.replace('Sim12: posts the ante 20','Sim12: posts the ante 20 and is all-in')
    with pytest.raises(ValueError): core.parse(forged)
    with pytest.raises(ValueError): decision_state.decisions(forged)

H853000470066 = "Poker Hand #BR853000470066: Tournament #75000047, Mystery Battle Royale $1 Hold'em No Limit - Level6(75/150(30)) - 2025/09/22 13:51:23\nTable '1' 9-max Seat #9 is the button\nSeat 2: Sim04 (5348 in chips)\nSeat 3: Sim06 (1 in chips)\nSeat 4: Hero (3318 in chips)\nSeat 5: Sim15 (1226 in chips)\nSeat 6: Sim10 (3226 in chips)\nSeat 9: Sim16 (4881 in chips)\nSim04: posts the ante 30\nSim06: posts the ante 1 and is all-in\nHero: posts the ante 30\nSim15: posts the ante 30\nSim10: posts the ante 30\nSim16: posts the ante 30\nSim04: posts small blind 75\n*** HOLE CARDS ***\nDealt to Sim04\nDealt to Sim06\nDealt to Hero [9c Ac]\nDealt to Sim15\nDealt to Sim10\nDealt to Sim16\nHero: folds\nSim15: raises 450 to 600\nSim10: calls 600\nSim16: raises 450 to 1050\nSim04: raises 450 to 1500\nSim15: calls 596 and is all-in\nSim10: folds\nSim16: folds\nUncalled bet (304) returned to Sim04\nSim04: shows [Ts 2c]\nSim06: shows [Tc 6h]\nSim15: shows [8d 5d]\n*** FLOP *** [2s 7c 7s]\n*** TURN *** [2s 7c 7s] [4c]\n*** RIVER *** [2s 7c 7s 4c] [9d]\n*** SHOWDOWN ***\nSim04 collected 4193 from pot\n*** SUMMARY ***\nTotal pot 4193 | Rake 0\nBoard [2s 7c 7s 4c 9d]\nSeat 2: Sim04 (small blind) showed [Ts 2c] and won (4193)\nSeat 3: Sim06 (big blind) showed [Tc 6h] and lost\nSeat 4: Hero folded before Flop\nSeat 5: Sim15 showed [8d 5d] and lost\nSeat 6: Sim10 folded before Flop\nSeat 9: Sim16 (button) folded before Flop"

def test_ante_exhausted_summary_bb_recovers_position_and_archive():
    h=core.parse(H853000470066)
    assert h.players['Sim06'].position == 'BB' and h.players['Sim06'].paid == 1
    assert h.pot == 4193
    d=decision_state.decisions(H853000470066)
    assert d[0]['players']['Sim06']['position'] == 'BB'
    with pytest.raises(ValueError):
        core.parse(H853000470066.replace('Sim06 (big blind) showed','Sim06 showed'))

def test_older_stored_missing_SB_position_repaired_without_source_or_net_change(tmp_path):
    from contextlib import closing
    import store
    src=tmp_path/'old.txt'; archive=tmp_path/'old.sqlite3'
    old=H853003790069.replace(' and is all-in','')
    src.write_text(old)
    with closing(store.connect(archive)) as c:
        _,errors=store.import_paths(c,[src]); assert not errors
        before=tuple(c.execute('SELECT raw,digest,net,ev,ev_status,actions FROM hands').fetchone())
        c.execute("UPDATE players SET position='CO' WHERE name='Hero'")
        c.execute('DROP TABLE IF EXISTS audit3_blind_roles_state'); c.commit()
    with closing(store.connect(archive)) as c:
        assert c.execute("SELECT position FROM players WHERE name='Hero'").fetchone()[0]=='SB'
        assert tuple(c.execute('SELECT raw,digest,net,ev,ev_status,actions FROM hands').fetchone())==before
        assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not c.execute('PRAGMA foreign_key_check').fetchall()
        assert c.execute('SELECT done FROM audit3_blind_roles_state').fetchone()[0]==1
        assert list(tmp_path.glob('old.sqlite3.pre-alpha24.2-schema-v7-*.sqlite3'))
    with closing(store.connect(archive)) as c:
        assert c.total_changes == 0

DUAL_EXHAUSTED = "Poker Hand #BR33771: Tournament #901, Mystery Battle Royale $1 Hold'em No Limit - Level1(10/20(4)) - 2026/01/01 00:00:00\nTable '901' 9-max Seat #1 is the button\nSeat 1: Hero (1000 in chips)\nSeat 2: B (4 in chips)\nSeat 3: C (1000 in chips)\nSeat 4: D (4 in chips)\nB: posts the ante 4 and is all-in\nC: posts the ante 4\nD: posts the ante 4 and is all-in\nHero: posts the ante 4\nC: posts big blind 20\n*** HOLE CARDS ***\nDealt to Hero [Ah Ad]\nHero: calls 20\nC: checks\n*** FLOP *** [Tc Jc Qc]\nC: checks\nHero: checks\n*** TURN *** [Tc Jc Qc] [Kc]\nC: checks\nHero: checks\n*** RIVER *** [Tc Jc Qc Kc] [Ac]\nC: checks\nHero: checks\n*** SHOWDOWN ***\nB: shows [3h 2s]\nC: shows [2d 3d]\nD: shows [4h 5h]\nHero collected 24 from pot\nB collected 4 from pot\nC collected 24 from pot\nD collected 4 from pot\n*** SUMMARY ***\nTotal pot 56 | Rake 0\nBoard [Tc Jc Qc Kc Ac]\nSeat 1: Hero (button) showed [Ah Ad] and won (24)\nSeat 2: B (small blind) showed [3h 2s] and won (4)\nSeat 3: C (big blind) showed [2d 3d] and won (24)\nSeat 4: D showed [4h 5h] and won (4)"

def test_two_ante_exhausted_players_do_not_authorize_arbitrary_blind_marker():
    h=core.parse(DUAL_EXHAUSTED)
    assert h.players['B'].position=='SB' and h.hero.position=='BTN'
    wrong=DUAL_EXHAUSTED.replace('B (small blind) showed','B showed').replace('D showed','D (small blind) showed')
    with pytest.raises(ValueError): core.parse(wrong)
    with pytest.raises(ValueError): decision_state.decisions(wrong)
