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
    def test_empty_and_conflicts(self):
        with self.assertRaises(ValueError): calculate(['AsAd','AsKs'],[],[])
        with self.assertRaises(ValueError): distribution('AA',['As','As','3d'],[])
if __name__=='__main__': unittest.main()
