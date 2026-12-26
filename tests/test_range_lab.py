import unittest
from range_lab import parse, export, top, distribution, calculate

class RangeLabTest(unittest.TestCase):
    def test_combos(self):
        r=parse('AA,AKs:50,Ako:25,AsKs:0')
        self.assertEqual(sum(v>0 for v in r.values()),21)
        self.assertAlmostEqual(sum(r.values()),10.5)
        self.assertEqual(r,parse(export(r)))
        self.assertEqual(sum(parse('22+,A2s+').values()),126)
        self.assertAlmostEqual(sum(top(17.5).values()),1326*.175)
    def test_blockers(self):
        r=distribution('AA,AKs:50',['As','2d','3d'],['Ac'])
        self.assertEqual(r['original_count'],10)
        self.assertEqual(r['available_count'],3)
        self.assertEqual(r['available_weight'],2)
    def test_made_draws(self):
        r=distribution('AhKh:50,AsAd,8c7c',['Qh','9h','2c'],[])
        self.assertAlmostEqual(sum(x['weight'] for x in r['made']),r['available_weight'])
        combos={x['combo']:x for x in r['combos']}
        self.assertIn('flush_draw',combos['KhAh']['tags'])
        self.assertEqual(combos['AdAs']['structure'],'overpair')
    def test_weighted_river_tie(self):
        # AA beats KK; Q-high board gives no flush/straight.
        a=calculate(['AsAd','KsKd:25,AcAh:75'],['2c','3d','7h','9s','Qc'],[])
        self.assertEqual(a['method'],'exact')
        self.assertAlmostEqual(a['players'][0]['equity'],.625)
        self.assertAlmostEqual(a['players'][1]['equity'],.375)
    def test_multiway_royal(self):
        r=calculate(['2c3c','4d5d','6h7h'],['As','Ks','Qs','Js','Ts'],[])
        for p in r['players']: self.assertAlmostEqual(p['equity'],1/3)
    def test_turn_exact_and_dead_card(self):
        board=['2c','3d','7h','9s']
        r=calculate(['AsAh','KcKd'],board,[])
        self.assertAlmostEqual(r['players'][0]['equity'],42/44)
        r=calculate(['AsAh','KcKd'],board,['Kh'])
        self.assertAlmostEqual(r['players'][0]['equity'],42/43)
    def test_mc_symmetry(self):
        r=calculate(['random','random'],[],[],samples=10000,seed=872)
        self.assertEqual(r['method'],'Monte Carlo')
        self.assertAlmostEqual(sum(x['equity'] for x in r['players']),1)
        self.assertLess(abs(r['players'][0]['equity']-.5),.03)
        self.assertGreater(r['players'][0]['stderr'],0)
    def test_blocked_draw(self):
        # Four hearts but no heart remains unseen. No flush can be completed.
        r=distribution('AhKh',['Qh','9h','2c'],['Jh','Th','8h','7h','6h','5h','4h','3h','2h'])
        self.assertNotIn('flush_draw',[x['name'] for x in r['draws']])
    def test_preflop_table_and_cancel(self):
        r=calculate(['AsAh','KcKd'],[],[])
        self.assertTrue(r['table'])
        self.assertTrue(.80<r['players'][0]['equity']<.83)
        with self.assertRaises(ValueError):calculate(['random','random'],[],[],cancelled=lambda:True)
    def test_native_five_to_seven_against_five_card_oracle(self):
        from ctypes import c_int
        from itertools import combinations
        from random import Random
        from test_core import five
        from range_lab import partial_rank
        rng=Random(72)
        for n in (5,6,7):
            for _ in range(250):
                cards=rng.sample(range(52),n)
                self.assertEqual(partial_rank()(n,(c_int*n)(*cards)),max(five(v) for v in combinations(cards,5)))
    def test_classification_partitions_and_kickers(self):
        r=distribution('random',['Ah','Kd','2c'],[])
        self.assertEqual(r['available_count'],1176)
        self.assertAlmostEqual(sum(x['weight'] for x in r['made']),1176)
        self.assertAlmostEqual(sum(x['weight'] for x in r['structures']),1176)
        c={x['combo']:x for x in r['combos']}
        self.assertEqual(c['QsAs']['kicker_type'],'top_kicker')
        self.assertEqual(c['AcAd']['structure'],'set')
        self.assertEqual(c['KsAs']['structure'],'two_hole_two_pair')
        self.assertEqual(c['3c3d']['structure'],'pocket_pair')
    def test_explicit_unsampled_combo(self):
        r=calculate(['AsAd','random'],[],['2c'],samples=1000)
        self.assertEqual(len(r['players'][1]['combos']),1176)
        self.assertTrue(any(x['equity'] is None and x['samples']==0 for x in r['players'][1]['combos']))
    def test_empty_and_conflicts(self):
        with self.assertRaises(ValueError): calculate(['AsAd','AsKs'],[],[])
        with self.assertRaises(ValueError): distribution('AA',['As','As','3d'],[])
if __name__=='__main__': unittest.main()
