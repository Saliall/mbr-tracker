"""Small hand-written histories not taken from generator or tracker."""
import unittest
from fractions import Fraction as Q
from raw import parse, holding

def make(body, max_seats=5):
    return '''Poker Hand #BR7: Tournament #901, Mystery Battle Royale $1 Hold'em No Limit - Level1(10/20(4)) - 2026/01/01 00:00:00
Table '901' %s-max Seat #2 is the button
Seat 2: FauxA (500 in chips)
Seat 4: Hero (500 in chips)
FauxA: posts the ante 4
Hero: posts the ante 4
FauxA: posts small blind 10
Hero: posts big blind 20
*** HOLE CARDS ***
Dealt to Hero [2d As]
''' % max_seats + body

class OracleTests(unittest.TestCase):
    def test_blindwalk(self):
        r,p=parse(make('''FauxA: folds
Uncalled bet (10) returned to Hero
Hero collected 28 from pot
*** SUMMARY ***
Total pot 28 | Rake 0'''))
        self.assertEqual((r['id'],r['net'],r['paid'],r['holding'],r['showdown'],r['position'],r['effective_bb']),('BR7',14,14,'A2o',False,'BB',25))
        self.assertEqual(r['pre'],[])
    def test_raise_to_and_cbet(self):
        r,p=parse(make('''FauxA: raises 40 to 60
Hero: calls 40
*** FLOP *** [Ah 3h Tc]
Hero: checks
FauxA: bets 40
Hero: raises 40 to 80
FauxA: folds
Uncalled bet (40) returned to Hero
Hero collected 208 from pot
*** SUMMARY ***
Total pot 208 | Rake 0'''))
        self.assertEqual((r['net'],r['net_bb'],r['showdown']),(104,Q(26,5),False))
        self.assertIn('flop:check_raise',r['post'])
        self.assertIn('call_open',r['pre']);self.assertNotIn('cold_call',r['pre'])
        self.assertEqual(p['FauxA']['net'],-104)
    def test_runout(self):
        r,p=parse(make('''FauxA: raises 476 to 496 and is all-in
Hero: calls 476 and is all-in
*** FLOP *** [2s 3d 4d]
*** TURN *** [2s 3d 4d] [5s]
*** RIVER *** [2s 3d 4d 5s] [6s]
*** SHOW DOWN ***
Hero: shows [2d As]
FauxA: shows [6c 6h]
Hero collected 500 from pot
FauxA collected 500 from pot
*** SUMMARY ***
Total pot 1,000 | Rake 0''',9))
        self.assertTrue(r['showdown']); self.assertTrue(r['split'])
        self.assertEqual((r['net'],r['stage'],r['hero_allin']),(0,'Final',True))
        self.assertIn('call_direct_push',r['pre'])
        self.assertEqual(r['post'],[]);self.assertEqual(r['relative'],[])
    def test_card_ranks(self):
        self.assertEqual(holding(['Qs','Ts']),'QTs')
        self.assertEqual(holding(['2h','2d']),'22')

if __name__=='__main__': unittest.main()

class MembershipTests(unittest.TestCase):
    def test_numeric_unknown_not_zero(self):
        from selections import test
        self.assertFalse(test({'ev':None},['ev','ge',0]));self.assertTrue(test({'ev':0},['ev','ge',0]))
    def test_gap_boundary(self):
        from run import sessions
        hh=[{'played':'2025-01-01 '+s} for s in ('00:00:00','00:29:59','00:59:59','01:30:00')]
        self.assertEqual(list(map(len,sessions(hh,'gt'))),[3,1])
        self.assertEqual(list(map(len,sessions(hh,'ge'))),[2,1,1])
    def test_ties_and_nulls(self):
        from selections import sorted_rows
        x=[{'id':i,'played':'t','ev':v} for i,v in [('B',4),('D',None),('C',-1),('A',4)]]
        self.assertEqual([r['id'] for r in sorted_rows(x,'ev:desc')],['A','B','C','D'])
    def test_sequence_repeats(self):
        from selections import test
        self.assertFalse(test({'line':['raises','calls']},['line','sequence',['raises','raises']]))
        self.assertTrue(test({'line':['raises','calls','raises']},['line','sequence',['raises','raises']]))

class ForcedRefundRegression(unittest.TestCase):
    def test_blind_can_be_allin_even_after_uncalled_return(self):
        raw=make('''FauxA: folds
Uncalled bet (5) returned to Hero
Hero collected 28 from pot
*** SUMMARY ***
Total pot 28 | Rake 0''').replace('Hero (500 in chips)','Hero (19 in chips)').replace('Hero: posts big blind 20','Hero: posts big blind 15 and is all-in')
        r,p=parse(raw)
        self.assertTrue(r['hero_allin']); self.assertTrue(r['allin']); self.assertTrue(p['Hero']['own_allin'])
        self.assertEqual((r['returned'],r['net'],r['showdown']),(5,14,False))
        r2,p2=parse(raw,hero='FauxA')
        self.assertFalse(r2['hero_allin']);self.assertTrue(r2['allin']);self.assertTrue(p2['Hero']['own_allin'])
