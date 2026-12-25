"""Small independent counterexamples. Run: python -m unittest discover -s audit3/math -p 'test_*.py'."""
import os,subprocess,tempfile,unittest
from pathlib import Path
from fractions import Fraction as F
from ledgers import Engine, parse_hand, score, summary, layer_specs, pays, canon
from build import hands_agg, financial_agg
HEAD="""Poker Hand #BR123: Tournament #12, Mystery Battle Royale $1 Hold'em No Limit - Level1(10/20(0)) - 2025/01/01 00:01:00
Table '1' 9-max Seat #1 is the button
Seat 1: Hero (100 in chips)
Seat 2: Vil (100 in chips)
Hero: posts small blind 10
Vil: posts big blind 20
*** HOLE CARDS ***
Dealt to Hero [As Ad]
Hero: calls 10
Vil: checks
*** FLOP *** [Ah Kh 2s]
Vil: checks
Hero: checks
*** TURN *** [Ah Kh 2s] [3d]
Vil: bets 80 and is all-in
Hero: calls 80 and is all-in
*** RIVER *** [Ah Kh 2s 3d] [4h]
*** SHOWDOWN ***
Vil: shows [Kc Kd]
Hero: shows [As Ad]
Hero collected 200 from pot
*** SUMMARY ***
Total pot 200 | Rake 0
"""
SUMMARY="""Tournament #12, Mystery Battle Royale $0.25, Hold'em No Limit
Buy-in: $0.125+$0.02+$0.105
18 Players
Total Prize Pool: $2.25
Tournament started 2025/01/01 00:01:00
2nd : Hero, $0.75
You finished the tournament in 2nd place.
You received a total of $1.50.
"""
class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=tempfile.TemporaryDirectory();p=Path(cls.d.name)/'equity'
        subprocess.run(['c++','-std=c++17','-O3',str(Path(__file__).with_name('runout.cpp')),'-o',str(p)],check=True)
        subprocess.run([str(p),'--selftest'],check=True);cls.e=Engine(p)
    @classmethod
    def tearDownClass(cls):cls.e.close();cls.d.cleanup()
    def test_exact_outs(self):
        r=score(parse_hand(HEAD),self.e)
        self.assertEqual((r['ev_net'],r['net'],r['layers'][0]['outcomes']),('1050/11',100,44))
        # Future river swap to lone losing card changes observed but cannot alter expected.
        r2=score(parse_hand(HEAD.replace('[4h]','[Ks]').replace('Hero collected','Vil collected')),self.e)
        self.assertEqual((r2['net'],r2['ev_net']),(-100,r['ev_net']))
    def test_missing(self):
        h=HEAD.replace('Vil: shows [Kc Kd]\n','');r=score(parse_hand(h),self.e)
        self.assertIsNone(r['ev_net']);self.assertEqual(r['ev_status'],'unknown_cards')
    def test_river_only_mucked(self):
        h=HEAD.replace('Vil: bets 80 and is all-in\nHero: calls 80 and is all-in\n','Vil: checks\nHero: checks\n').replace('*** SHOWDOWN ***','Vil: bets 80 and is all-in\nHero: calls 80 and is all-in\n*** SHOWDOWN ***').replace('Vil: shows [Kc Kd]\n','')
        r=score(parse_hand(h),self.e);self.assertEqual((r['ev_net'],r['ev_status']),('100','actual'))
    def test_dead_money_and_odd(self):
        g=dict(id='dead',paid={'A':80,'B':80,'C':1,'D':20},folds={'C':0,'D':0},cap=5,button=4,seats={'A':1,'B':3,'C':4,'D':2},pot=181)
        self.assertEqual([(x['amount'],x['eligible']) for x in layer_specs(g)],[(181,['A','B'])])
        self.assertEqual(pays(3,2,181),(91,90))
    def test_blocker(self):
        h={'Hero':['As','Ad'],'Vil':['Kc','Kd'],'Fold':['Ks','8d']};board=['Ah','Kh','2s','3d']
        hist=self.e.hist(*canon(['Hero','Vil'],h,board))
        self.assertEqual(hist,{1:42})
    def test_selection_bias(self):
        h=HEAD.replace('Seat 2: Vil (100 in chips)','Seat 2: Vil (100 in chips)\nSeat 3: Third (110 in chips)').replace('Vil: checks\n*** FLOP','Third: calls 20\nVil: checks\n*** FLOP')
        # Test layer eligibility of a third hand folding later after matching the all-in.
        g=parse_hand(HEAD);g['stacks']['Third']=200;g['seats']['Third']=3;g['paid']['Third']=100
        g['folds']['Third']=3;g['events']+=[(2,'Third','calls',100),(3,'Third','fold',100)];g['pot']=300;g['wins']['Hero']=300
        r=score(g,self.e);self.assertEqual(r['ev_status'],'later_fold');self.assertIsNone(r['ev_net'])
    def test_multiple_street_caps(self):
        g=parse_hand(HEAD);g['stacks'].update(Hero=200,Vil=100);g['stacks']['Third']=200;g['seats']['Third']=3;g['paid'].update(Third=200,Hero=200)
        g['holes']['Third']=['Tc','Td'];g['events']+=[(2,'Third','calls',100),(3,'Third','bets',200),(3,'Hero','calls',200)];g['pot']=500;g['wins']['Hero']=500
        r=score(g,self.e)
        self.assertEqual([(v['street'],v['amount']) for v in r['layers']],[(2,300),(3,200)])
        self.assertNotEqual(r['ev_net'],None);self.assertIsNone(r['strict_ev_net'])
    def test_summary_fractional_components_and_bounty(self):
        t=summary(SUMMARY);self.assertEqual((t['cost_cents'],t['fee_cents'],t['main_entry_cents'],t['payout_cents'],t['bounty_payout_cents'],t['roi_pct']),(25,'2','25/2',150,75,'500'))
        t=summary(SUMMARY[:SUMMARY.index('You received')]);self.assertIsNone(t['net_cents']);self.assertIsNone(t['roi_pct'])
    def test_aggregate_denominators(self):
        r=score(parse_hand(HEAD),self.e);s=dict(r,bb=40,net_bb='5/2',ev_net=None,ev_bb=None,ev_status='unknown_cards',strict_ev_net=None)
        a=hands_agg([r,s]);self.assertEqual(a['bb100'],'375');self.assertIsNone(a['ev_bb100_full']);self.assertEqual(a['ev_covered'],1)
        self.assertIsNone(hands_agg([])['bb100']);self.assertIsNone(financial_agg([])['roi_pct_full'])
        a=summary(SUMMARY);b=summary(SUMMARY.replace('$0.125+$0.02+$0.105','$0.50+$0.08+$0.42').replace('$1.50.','$0.75.'))
        self.assertEqual(financial_agg([a,b])['roi_pct_full'],'80')
if __name__=='__main__':unittest.main()
