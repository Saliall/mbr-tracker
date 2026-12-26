"""Independent finite-deal oracle: explicit weighted physical hands, rational
weights, best-five enumeration; no range parser, native evaluator or calculation
logic used in expected results."""
from itertools import product, combinations
from fractions import Fraction
from collections import defaultdict
import unittest
from test_core import five
from range_lab import calculate, distribution, parse, top
from night_ranges import IDS, DECK, label

def oracle(groups,board,dead=()):
    board=tuple(IDS[c] for c in board); dead=set(IDS[c] for c in dead)
    used_known=set(board)|dead
    totals=[defaultdict(lambda:[Fraction(0),Fraction(0)]) for _ in groups]
    sums=[[Fraction(0)]*3 for _ in groups]; mass=Fraction(0)
    for terms in product(*groups):
        holes=[tuple(IDS[c] for c in hand) for hand,_ in terms]
        flattened=[c for hand in holes for c in hand]
        if len(set(flattened))!=len(flattened) or set(flattened)&used_known:continue
        w=Fraction(1)
        for _,weight in terms:w*=Fraction(weight)
        for run in combinations(set(range(52))-set(flattened)-used_known,5-len(board)):
            scores=[max(five(v) for v in combinations((*h,*board,*run),5)) for h in holes]
            winners=[i for i,s in enumerate(scores) if s==max(scores)]
            mass+=w
            for i,h in enumerate(holes):
                share=Fraction(1,len(winners)) if i in winners else Fraction(0)
                sums[i][0]+=w*share;sums[i][1]+=w*(winners==[i]);sums[i][2]+=w*(i in winners and len(winners)>1)
                k=''.join(DECK[c] for c in sorted(h));totals[i][k][0]+=w*share;totals[i][k][1]+=w
    return mass,sums,totals

class Stage2(unittest.TestCase):
    def compare_oracle(self,board,dead=()):
        groups=[
            [(('As','Ad'),2), (('Ks','Kd'),3), (('Ac','Kc'),1)],
            [(('As','Kh'),1), (('Ks','Kd'),1), (('Qc','Qd'),4)],
            [(('Ac','Kc'),2), (('Qc','Qd'),1), (('Js','Jd'),3)],
        ]
        ranges=[','.join(''.join(hand)+':'+str(w*10) for hand,w in g) for g in groups]
        mass,sums,totals=oracle(groups,board,dead)
        r=calculate(ranges,board,dead)
        self.assertEqual(r['method'],'exact')
        for i,p in enumerate(r['players']):
            for key,expected in zip(('equity','win','tie'),sums[i]):
                self.assertAlmostEqual(p[key],float(expected/mass),places=11)
            self.assertAlmostEqual(p['win']+p['tie']+p['loss'],1)
            for c in p['combos']:
                a,b=totals[i][c['combo']]
                self.assertAlmostEqual(c['probability'],float(b/mass),places=11)
                if b:self.assertAlmostEqual(c['equity'],float(a/b),places=11)
                else:self.assertIsNone(c['equity'])
            self.assertAlmostEqual(sum(c['probability'] for c in p['combos']),1)
            self.assertAlmostEqual(sum(x['probability']*(x['equity'] or 0) for x in p['classes'].values()),p['equity'])
        self.assertAlmostEqual(sum(p['equity'] for p in r['players']),1)
    def test_river_weighted_multiway(self): self.compare_oracle(['2c','3d','7h','9s','Tc'])
    def test_turn_weighted_multiway(self): self.compare_oracle(['2c','3d','7h','9s'],['9d'])
    def test_flop_weighted_multiway(self): self.compare_oracle(['2c','3d','7h'],['9d'])
    def test_exact_native_preflop_table(self):
        from ctypes import c_int
        from ev import library
        from preflop_table import lookup, BOARDS
        arr=lambda values:(c_int*len(values))(*values)
        for hand in [('As','Ad','Ks','Kd'),('As','Ks','Qh','Qd'),('Ah','Kh','Ac','Kc')]:
            ids=tuple(IDS[c] for c in hand)
            wins,ties=lookup(ids)
            exact=library().exact_payout(2,arr(ids),0,arr([]),1,arr([3]),arr([1]))
            self.assertAlmostEqual((wins+ties/2)/BOARDS,exact,places=12)
            r=calculate([''.join(hand[:2]),''.join(hand[2:])])
            self.assertAlmostEqual(r['players'][0]['win'],wins/BOARDS,places=12)
            self.assertAlmostEqual(r['players'][0]['tie'],ties/BOARDS,places=12)
    def test_mc_calibration(self):
        # Same weighted turn input, exact enumerated best-five prior and MC.
        board=['2c','3d','7h','9s']
        groups=[[(('As','Ad'),1)],[(('Ks','Kd'),3),(('Ac','Ah'),1),(('9c','9d'),2)]]
        mass,sums,totals=oracle(groups,board)
        expected=float(sums[0][0]/mass); errors=[]
        for seed in range(12):
            r=calculate(['AsAd','KsKd:30,AcAh:10,9c9d:20'],board,samples=5000,seed=seed,force_mc=True)
            p=r['players'][0];errors.append(p['equity']-expected)
            self.assertLessEqual(abs(errors[-1]),r['bound95'])
            for c in r['players'][1]['combos']:
                self.assertLess(abs(c['probability']-float(totals[1][c['combo']][1]/mass)),.035)
        self.assertLess(abs(sum(errors)/len(errors)),.006)
    def test_draw_physical_completion_oracle(self):
        # Unique personal rank contribution; compare possible physical completion
        # cards using the independent best-five oracle, not the draw code.
        from random import Random
        from range_lab import classify
        rng=Random(584)
        checked=0
        for _ in range(300):
            c=rng.sample(range(52),9)
            h=tuple(c[:2]);b=tuple(c[2:6]);dead=set(c[6:])
            made,_,_,_,_,straight,flush=classify(h,b,dead)
            if made not in ('high_card','pair','two_pair','trips'):continue
            base_cards=set(h+b); personal=set(x//4 for x in h)-set(x//4 for x in b)
            # If a five-card subset is straight and includes a unique hole rank,
            # the card completes a personal structural straight.
            expected=set()
            for card in set(range(52))-base_cards-dead:
                for subset in combinations((*h,*b,card),5):
                    if five(subset)>>20 in (4,8) and personal.intersection(x//4 for x in subset):
                        expected.add(DECK[card]);break
            self.assertEqual(set(straight),expected)
            checked+=1
        self.assertGreater(checked,200)
    def test_rare_compatible(self):
        r=calculate(['AsAd,2h3h:0.000001','AsAd,4h5h:0.000001','AsAd,6h7h:0.000001'],[],['2c'],10000,72)
        self.assertEqual(r['method'],'Monte Carlo')
        for p in r['players']:
            self.assertAlmostEqual(sum(c['probability'] for c in p['combos']),1)
            rare=next(c for c in p['combos'] if c['combo']=='AdAs')
            self.assertLess(abs(rare['probability']-1/3),.02)
        self.assertAlmostEqual(sum(p['equity'] for p in r['players']),1)
    def test_structural_oesd_with_blocked_rank(self):
        r=distribution('5c6c',['2h','3d','4s'],['As','Ah','Ad','Ac'])
        c=next(x for x in r['combos'] if x['combo']=='5c6c')
        # A made straight cannot be a draw to making a straight.
        self.assertEqual(c['made'],'straight')
        r=distribution('5c6c',['4h','7d','2s'],['3s','3h','3d','3c'])
        c=next(x for x in r['combos'] if x['combo']=='5c6c')
        self.assertIn('open_ended',c['tags'])
        self.assertEqual(set(c['straight_outs']),{'8c','8d','8h','8s'})
    def test_draw_outs_dead_flush(self):
        r=distribution('AhKh',['Qh','9h','2c'],['Jh','Th'])
        c=next(x for x in r['combos'] if x['combo']=='KhAh')
        self.assertEqual(len(c['flush_outs']),7)
        self.assertNotIn('Jh',c['flush_outs'])
    def test_weighted_class_heatmap(self):
        r=calculate(['AsAd,AcAh:20','AsKs,KhKd:20'],['2c','3d','7h','9s','Qc'])
        p=r['players'][0]
        self.assertAlmostEqual(p['classes']['AA']['equity'],p['equity'])
        self.assertAlmostEqual(p['classes']['AA']['probability'],1)
        self.assertNotAlmostEqual(p['combos'][0]['probability'],.5)

class Ranking(unittest.TestCase):
    def test_native_ranking_against_fixed_range(self):
        from range_lab import equity_class_scores
        from preflop_table import lookup, BOARDS
        from night_ranges import BY_CLASS
        result=equity_class_scores('AsAd:70,KcKd:30')
        for cls in ('AA','AKs','72o','QQ'):
            total=mass=0
            for p in BY_CLASS[cls]:
                for q,w in [((IDS['As'],IDS['Ad']),.7),((IDS['Kc'],IDS['Kd']),.3)]:
                    if set(p)&set(q):continue
                    a,t=lookup((*p,*q));total+=w*(a+t/2)/BOARDS;mass+=w
            self.assertAlmostEqual(result[cls],total/mass,places=11)
        selected=top(12.345,'opponent','AsAd:70,KcKd:30')
        self.assertAlmostEqual(sum(selected.values()),1326*.12345,places=9)
    def test_random_ranking(self):
        from range_lab import equity_class_scores
        s=equity_class_scores('random')
        self.assertGreater(s['AA'],s['KK'])
        self.assertGreater(s['AKs'],s['AKo'])
        self.assertGreater(s['AKo'],s['72o'])
        self.assertAlmostEqual(sum(top(25,'random').values()),331.5)

class SourceBlockers(unittest.TestCase):
    def test_fixed_by_explicit_zero_and_board(self):
        from range_lab import certain_blockers
        self.assertEqual(set(certain_blockers(['AsAd,AcAh:0','AA'],1,[],[])),{'As','Ad'})
        self.assertEqual(set(certain_blockers(['AsAd,AcAh','KK'],1,['2c','3d','Ac'],[])),{'As','Ad'})
        self.assertEqual(distribution('AA',[],certain_blockers(['AsAd,AcAh:0','AA'],1,[],[]))['available_count'],1)

class ClassificationExamples(unittest.TestCase):
    def row(self,hand,board,dead=()):
        d=distribution(hand,board,dead);return next(c for c in d['combos'] if c['weight'])
    def test_paired_boards_and_kickers(self):
        for hand,board,made,structure in [
            ('AcKd',['Ah','Ad','7c'],'trips','trips'),
            ('KdQd',['Ah','Ad','Ac'],'trips','board_trips'),
            ('KsQh',['Ah','Ad','7c','7d','2s'],'two_pair','board_two_pair'),
            ('KcKd',['Ah','Ad','7c','2d','3s'],'two_pair','pocket_plus_board'),
            ('7hKd',['Ah','Ad','7c','2d','3s'],'two_pair','board_pair_plus_hole'),
            ('7h9d',['Ah','7c','2d','3s','9h'],'two_pair','two_hole_two_pair'),
            ('2c3d',['As','Ks','Qs','Js','Ts'],'straight_flush','straight_flush')]:
            c=self.row(hand,board);self.assertEqual((c['made'],c['structure']),(made,structure))
        c=self.row('As3c',['Ah','Kd','Qc','Js','2h'])
        self.assertEqual(c['kicker_type'],'unused_kicker')
    def test_wheel_double_gutter_backdoor(self):
        c=self.row('As4s',['2h','3d','9c'])
        self.assertIn('gutshot',c['tags']);self.assertEqual({x[0] for x in c['straight_outs']},{'5'})
        c=self.row('2s9s',['3h','4d','5c'])
        self.assertIn('open_ended',c['tags']);self.assertEqual({x[0] for x in c['straight_outs']},{'A','6'})
        c=self.row('5sJs',['7h','8d','9c'])
        self.assertIn('double_gutshot',c['tags']);self.assertEqual({x[0] for x in c['straight_outs']},{'6','T'})
        c=self.row('AhKd',['2h','3h','9c'])
        self.assertIn('backdoor_flush',c['tags'])
        c=self.row('2sQd',['5h','6d','7c','8s'])
        self.assertFalse(c['straight_outs'])
    def test_log_mass_underflow_avoided(self):
        r=calculate(['AsAd,2h3h:1e-180','AsAd,4h5h:1e-180','AsAd,6h7h:1e-180'],['2c','3d','7s','9c','Tc'])
        self.assertEqual(r['method'],'exact')
        for p in r['players']:
            c=next(x for x in p['combos'] if x['combo']=='AdAs')
            self.assertAlmostEqual(c['probability'],1/3,places=10)
        self.assertAlmostEqual(sum(p['equity'] for p in r['players']),1)

class ContributionTests(unittest.TestCase):
    def test_best_five_minimum_hole_cards(self):
        for hand,board,expected in [('2c3d',['As','Ks','Qs','Js','Ts'],'board_plays'),('Tc3d',['As','Kd','Qh','Js','2c'],'one_hole_used'),('5c6c',['2h','3d','4s'],'two_holes_used')]:
            r=distribution(hand,board)
            row=next(x for x in r['combos'] if x['weight'])
            self.assertEqual(row['contribution'],expected)
            self.assertEqual(r['contributions'][0]['percent'],100)
    def test_no_triple_completion_for_unmade_six_rank_masks(self):
        # Independent mathematical fact for standard NLHE 5/6 distinct
        # ranks: an unmade straight can have at most two one-rank completions.
        runs=[set(range(i,i+5)) for i in range(9)]+[{12,0,1,2,3}]
        count=0
        for n in (5,6):
            for ranks in combinations(range(13),n):
                seen=set(ranks)
                if any(run<=seen for run in runs):continue
                missing={r for r in range(13) if r not in seen and any(run<=seen|{r} for run in runs)}
                self.assertLessEqual(len(missing),2);count+=1
        self.assertGreater(count,2500)

if __name__=='__main__':unittest.main()
