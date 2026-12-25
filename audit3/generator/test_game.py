import itertools,random,unittest
from game import rank,DECK
class RankTests(unittest.TestCase):
    def test_three_pairs(self):
        board='Ac 9c Qc Qd Ad'.split()
        self.assertEqual(rank(board+['Td','9d']),(2,14,12,10))
        self.assertEqual(rank(board+['6c','8s']),(2,14,12,9))
    def test_categories(self):
        for g,hand in enumerate(['As Kd Jc 8c 7h','As Ah Kd Tc 7s','As Ac Kc Kh 7c','As Ac Ah 8s 7d','As 2h 3d 4c 5s','As Ts 8s 7s 5s','As Ac Ah Kh Kc','As Ah Ac Ad 5h','5c 6c 7c 8c 9c']):
            self.assertEqual(rank(hand.split())[0],g)
        self.assertEqual(rank('As 2h 3d 4c 5s'.split()),(4,5))
    def test_kickers(self):
        higher_lower=[
            ('As Ac Ah Js Jc Ks Kc','As Ac Ah Js Jc Qs Qc'),
            ('Ac Ad Ah As 9c 9d Ts','Ac Ad Ah As 9c 9d 3s'),
            ('Ad Ah Ac Kd Js 5c 3c','Ad Ah Ac Kd Ts 9c 8c'),
            ('As Js 9s 8s 6s 5d 4d','As Js 9s 8s 5s 6d 4d'),
            ('As Ah Kc Qd Tc 9c 8d','As Ah Kc Qd 9c 8c 5d')]
        for a,b in higher_lower:self.assertGreater(rank(a.split()),rank(b.split()))
    def test_seven_equals_best_five(self):
        rng=random.Random(33)
        for _ in range(2500):
            cards=rng.sample(DECK,7)
            self.assertEqual(rank(cards),max(rank(x) for x in itertools.combinations(cards,5)))
if __name__=='__main__':unittest.main()
