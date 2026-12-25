import unittest
from rawhh import parse
from pokerstats import calc
class TestShortBlind(unittest.TestCase):
    def test_effective_hu_call(self):
        h=parse("""Poker Hand #BR222: Tournament #901, Mystery Battle Royale $1 Hold'em No Limit - Level1(75/150(30)) - 2026/01/01 00:00:00
Table '901' 9-max Seat #9 is the button
Seat 5: Short (148 in chips)
Seat 9: Hero (17852 in chips)
Short: posts the ante 30
Hero: posts the ante 30
Hero: posts small blind 75
Short: posts big blind 118 and is all-in
*** HOLE CARDS ***
Dealt to Hero [8c 6s]
Hero: calls 43
*** FLOP *** [Kh 5h As]
*** TURN *** [Kh 5h As] [8h]
*** RIVER *** [Kh 5h As 8h] [7s]
Short collected 296 from pot
*** SUMMARY ***
Total pot 296 | Rake 0""")
        a=h.actions['Preflop'][0];self.assertEqual((a.price,a.due,a.cost,a.raisable),(150,43,43,False))
        self.assertEqual(calc(h)['Hero','VPIP'],[1,1]);self.assertNotIn(('Hero','PFR legal'),calc(h))
if __name__=='__main__':unittest.main()
