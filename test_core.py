import itertools,random,ctypes,unittest,tempfile
from pathlib import Path
import core,ev,store
HAND='''Poker Hand #BR1: Tournament #1, Mystery Battle Royale $1 Hold'em No Limit - Level1(10/20(4)) - 2026/01/01 00:00:00
Table '1' 5-max Seat #1 is the button
Seat 1: Hero (100 in chips)
Seat 2: SB (100 in chips)
Seat 3: BB (100 in chips)
Seat 4: UTG (100 in chips)
Seat 5: CO (100 in chips)
Hero: posts the ante 4
SB: posts the ante 4
BB: posts the ante 4
UTG: posts the ante 4
CO: posts the ante 4
SB: posts small blind 10
BB: posts big blind 20
*** HOLE CARDS ***
Dealt to Hero [As Ad]
UTG: raises 20 to 40
CO: folds
Hero: raises 56 to 96 and is all-in
SB: folds
BB: folds
UTG: calls 56 and is all-in
Hero: shows [As Ad]
UTG: shows [Ks Kd]
*** FLOP *** [2c 3c 4d]
*** TURN *** [2c 3c 4d] [7s]
*** RIVER *** [2c 3c 4d 7s] [9h]
*** SHOWDOWN ***
Hero collected 242 from pot
*** SUMMARY ***
Total pot 242 | Rake 0 | Jackpot 0 | Bingo 0 | Fortune 0 | Tax 0
Board [2c 3c 4d 7s 9h]
'''
def five(cards):
    ranks=[c//4+2 for c in cards]; suits=[c%4 for c in cards]; counts=sorted(((ranks.count(r),r) for r in set(ranks)),reverse=True); vals=sorted(set(ranks),reverse=True)
    flush=len(set(suits))==1; straight=0
    if len(vals)==5:
        if vals[0]-vals[-1]==4:straight=vals[0]
        elif vals==[14,5,4,3,2]:straight=5
    pack=lambda seq:sum(r<<(4*(len(seq)-i-1)) for i,r in enumerate(seq))
    if flush and straight:return (8<<20)|straight
    if counts[0][0]==4:return (7<<20)|pack([r for _,r in counts])
    if counts[0][0]==3 and counts[1][0]==2:return (6<<20)|pack([r for _,r in counts])
    if flush:return (5<<20)|pack(vals)
    if straight:return (4<<20)|straight
    if counts[0][0]==3:return (3<<20)|pack([r for _,r in counts])
    if counts[0][0]==2 and counts[1][0]==2:return (2<<20)|pack([r for _,r in counts])
    if counts[0][0]==2:return (1<<20)|pack([r for _,r in counts])
    return pack(vals)
class Test(unittest.TestCase):
    def test_parse(self):
        h=core.parse(HAND);self.assertEqual(h.hero.won-h.hero.paid,142);self.assertEqual(h.hero.position,'BTN');self.assertEqual(h.hero.stats['3bet'],(1,1));self.assertEqual(h.hero.stats['RFI'] if 'RFI' in h.hero.stats else None,None);self.assertEqual(h.lock_board,())
    def test_rank(self):
        f=ev.library().evaluate7;f.argtypes=[ctypes.POINTER(ctypes.c_int)];f.restype=ctypes.c_int;rng=random.Random(44)
        for _ in range(5000):
            c=rng.sample(range(52),7);self.assertEqual(f((ctypes.c_int*7)(*c)),max(five(x) for x in itertools.combinations(c,5)))
    def test_ev(self):
        h=core.parse(HAND);value,status=ev.adjusted(h);self.assertEqual(status,'adjusted');self.assertTrue(95<value<110)
    def test_db(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'history.txt';p.write_text(HAND);c=store.connect(Path(d)/'test.sqlite');self.assertEqual(store.import_paths(c,[p])[0],{'rush':1});self.assertEqual(store.import_paths(c,[p])[0],{'duplicates':1});self.assertEqual(store.report(c)[0]['chips'],142);c.close()
if __name__=='__main__':unittest.main()
