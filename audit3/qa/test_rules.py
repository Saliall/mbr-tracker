"""Small manually constructed reference hands, never imported from tracker or generator."""
import unittest
from rules import Dealer,Invalid,score
from validate import parse

SIDE="""Poker Hand #BR71: Tournament #901, Mystery Battle Royale $1 Hold'em No Limit - Level1(5/10(0)) - 2026/01/01 00:00:00
Table '901' 5-max Seat #1 is the button
Seat 1: Hero (40 in chips)
Seat 2: Bob (100 in chips)
Seat 3: Cam (200 in chips)
Bob: posts small blind 5
Cam: posts big blind 10
*** HOLE CARDS ***
Dealt to Hero [Ah Ad]
Hero: raises 30 to 40 and is all-in
Bob: raises 60 to 100 and is all-in
Cam: calls 90
*** FLOP *** [2c 4d 8h]
*** TURN *** [2c 4d 8h] [Ts]
*** RIVER *** [2c 4d 8h Ts] [Kd]
*** SHOWDOWN ***
Bob: shows [Qs Qd]
Cam: shows [Js Jd]
Hero collected 120 from pot
Bob collected 120 from pot
*** SUMMARY ***
Total pot 240 | Rake 0
Board [2c 4d 8h Ts Kd]
"""
ODD="""Poker Hand #BR72: Tournament #901, Mystery Battle Royale $1 Hold'em No Limit - Level1(1/2(1)) - 2026/01/01 00:00:02
Table '901' 5-max Seat #1 is the button
Seat 1: Hero (100 in chips)
Seat 2: Bob (100 in chips)
Seat 3: Cam (100 in chips)
Hero: posts the ante 1
Bob: posts the ante 1
Cam: posts the ante 1
Bob: posts small blind 1
Cam: posts big blind 2
*** HOLE CARDS ***
Dealt to Hero [Ah Ad]
Hero: calls 2
Bob: calls 1
Cam: checks
*** FLOP *** [2c 3c 4c]
Bob: checks
Cam: checks
Hero: checks
*** TURN *** [2c 3c 4c] [5c]
Bob: checks
Cam: checks
Hero: checks
*** RIVER *** [2c 3c 4c 5c] [6c]
Bob: bets 2
Cam: folds
Hero: calls 2
*** SHOWDOWN ***
Bob: shows [Kh Qh]
Bob collected 7 from pot
Hero collected 6 from pot
*** SUMMARY ***
Total pot 13 | Rake 0
"""
def raw_reject(src,old,new):
    assert old in src
    with unittest.TestCase().assertRaises(Invalid):parse(src.replace(old,new,1))
class Tests(unittest.TestCase):
    def test_pots(self):
        r=parse(SIDE);self.assertEqual(r['nets'],{'Hero':80,'Bob':20,'Cam':-100});self.assertIn('side_pot',r['flags'])
        r=parse(ODD);self.assertEqual(r['nets'],{'Hero':1,'Bob':2,'Cam':-3})
    def test_structural_mutants(self):
        for old,new in [('Kh Qh','Ah Qh'),('Hero: calls 2','Hero: checks'),('Bob: calls 1','Cam: checks'),
            ('Cam: folds','Cam: calls 2'),('Bob: bets 2','Bob: bets 1'),('Bob collected 7','Cam collected 7'),
            ('Total pot 13','Total pot 15'),('Bob collected 7 from pot\nHero collected 6','Bob collected 6 from pot\nHero collected 7')]:
            with self.subTest(old=old):raw_reject(ODD,old,new)
    def test_sidepot_mutants(self):
        for old,new in [('Cam: calls 90','Cam: calls 89'),('Cam: calls 90','Cam: calls 90 and is all-in'),
          ('Hero collected 120 from pot\nBob collected 120','Hero collected 180 from pot\nBob collected 60'),
          ('Bob: raises 60 to 100','Bob: raises 40 to 100'),('Bob: shows [Qs Qd]','Bob: shows [Kd Qd]')]:
            with self.subTest(old=old):raw_reject(SIDE,old,new)
    def test_hidden_does_not_invent_numerical_equity(self):
        result=parse(SIDE.replace('Cam: shows [Js Jd]\n',''))
        self.assertIn('hidden_showdown',result['flags'])
    def test_rank(self):
        def rank(s):return score(tuple(s.split()))
        self.assertEqual(rank('Ac 2s 3d 4c 5s 8h 9s'),(4,5))
        self.assertEqual(rank('Ah Ad Ac Kh Kd Kc 3s'),(6,14,13))
        self.assertEqual(rank('Ah Ad Kh Kd Ts Td 3c'),(2,14,13,10))
        self.assertEqual(rank('5c 6c 7c 8c 9c Ah Ad'),(8,9))
        self.assertGreater(rank('Kh Kc Kd Ks Qh 4h 2s'),rank('Ah Ac Ad Qc Qd 5h 9s'))
    def test_uncontestable_raise_over_short_caller(self):
        # C opens/jams to 50. A covers it; the only other live player B began with 40.
        # A may call 50, but cannot legally raise: B can contest at most 40 total.
        d=Dealer({1:('A',100),2:('B',40),3:('C',50)},1,5,10)
        d.forced('B','small blind',5);d.forced('C','big blind',10);d.open()
        d.action('A','call',10);d.action('B','call',5);d.action('C','raise',50,True,40)
        with self.assertRaisesRegex(Invalid,'cannot be contested'):d.action('A','raise',90,delta=40)
    def test_blind_exhaustion_persists_through_refund(self):
        from pathlib import Path
        import re
        chunks=re.split(r'(?m)(?=^Poker Hand #)',Path(__file__).with_name('sets_counterexample_blind_refund.txt').read_text())
        for chunk in filter(str.strip,chunks):
            r=parse(chunk);self.assertIn((1,'Hero'),r['allin_decisions']);self.assertGreater(r['final']['Hero'],0)
    def test_three_pairs_do_not_force_the_kicker(self):
        b=['Ac','9c','Qc','Qd','Ad']
        t=score(tuple(b+['Td','9d']));n=score(tuple(b+['6c','8s']))
        self.assertEqual(t,(2,14,12,10));self.assertEqual(n,(2,14,12,9));self.assertGreater(t,n)
    def test_short_allin_does_not_reopen(self):
        d=Dealer({1:('A',100),2:('B',100),3:('C',23)},1,5,10)
        d.forced('B','small blind',5);d.forced('C','big blind',10);d.open()
        d.action('A','raise',20,delta=10);d.action('B','call',15);d.action('C','raise',23,True,3)
        with self.assertRaisesRegex(Invalid,'not reopened'):d.action('A','raise',43,delta=20)
if __name__=='__main__':unittest.main()
