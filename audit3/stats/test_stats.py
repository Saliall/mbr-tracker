"""Small hand-worked examples. They don't depend on the 10k generator."""
import csv, gzip, tempfile, unittest
from pathlib import Path
from rawhh import parse
from pokerstats import calc
from verify_stats import run

def raw(players,moves,awards,bb=20):
    n=len(players);order=list(players);sbidx=0 if n==2 else 1;bbidx=(sbidx+1)%n
    prefix=["Poker Hand #BR8888: Tournament #901, Mystery Battle Royale $1 Hold'em No Limit - Level1(10/20(0)) - 2026/01/01 00:00:00",
        "Table '901' 5-max Seat #1 is the button",
        *[f"Seat {i}: {p} ({v} in chips)" for i,(p,v) in enumerate(players.items(),1)],
        f"{order[sbidx]}: posts small blind 10",f"{order[bbidx]}: posts big blind 20","*** HOLE CARDS ***","Dealt to Hero [Ah Qc]"]
    return '\n'.join(prefix+moves+[f'{p} collected {v} from pot' for p,v in awards.items()]+['*** SUMMARY ***',f'Total pot {sum(awards.values())} | Rake 0',''])
F="*** FLOP *** [2s 3d 4c]";T="*** TURN *** [2s 3d 4c] [5d]";R="*** RIVER *** [2s 3d 4c 5d] [6s]"

class Tests(unittest.TestCase):
    def test_walk(self):
        h=parse(raw({'A':1000,'Hero':1000},['A: folds','Uncalled bet (10) returned to Hero'],{'Hero':20}));d=calc(h)
        self.assertEqual(d['Hero','VPIP'],[0,1]);self.assertNotIn(('Hero','PFR legal'),d);self.assertNotIn(('Hero','WTSD'),d)
    def test_squeeze(self):
        h=parse(raw({'Hero':1000,'SB':1000,'BB':1000,'HJ':1000,'CO':1000},[
            'HJ: raises 40 to 60','CO: calls 60','Hero: raises 140 to 200','SB: folds','BB: folds','HJ: folds','CO: calls 140',F,
            'CO: checks','Hero: bets 100','CO: folds','Uncalled bet (100) returned to Hero'],{'Hero':490}));d=calc(h)
        for k in ['Squeeze','3bet','Flop cbet','VPIP','PFR']:self.assertEqual(d['Hero',k],[1,1],k)
        self.assertEqual(d['CO','Cold call'],[1,1]);self.assertEqual(d['HJ','Fold vs 3bet'],[1,1]);self.assertEqual(d['CO','Fold vs flop cbet'],[1,1])
    def test_short_raise(self):
        h=parse(raw({'Hero':1000,'SB':1000,'BB':130},['Hero: raises 80 to 100','SB: calls 90','BB: raises 30 to 130 and is all-in','Hero: calls 30','SB: calls 30',F,'SB: bets 20','Hero: folds','Uncalled bet (20) returned to SB',T,R],{'BB':390}));d=calc(h)
        for p in ['Hero','SB']:
            self.assertNotIn((p,'4bet'),d)
            self.assertEqual(d[p,'Call direct push'],[1,1]);self.assertEqual(d[p,'Call direct push · Cover'],[1,1])
        self.assertEqual(d['SB','Flop donk'] if ('SB','Flop donk') in d else [0,0],[0,0])
        self.assertEqual(d['BB','W$SD'],[1,1]);self.assertEqual(d['Hero','WTSD'],[0,1])
    def test_redistributed_price(self):
        h=parse(raw({'Hero':1000,'X':1000,'Y':1000},['Hero: raises 30 to 50','X: calls 40','Y: calls 30',F,'X: checks','Y: checks','Hero: bets 40','X: raises 80 to 120','Y: calls 120','Hero: raises 200 to 320','X: folds','Y: folds','Uncalled bet (200) returned to Hero'],{'Hero':510}));d=calc(h)
        self.assertEqual(d['X','Flop check-raise'],[1,1]);self.assertEqual(d['X','Fold vs flop cbet'],[0,1])
        self.assertNotIn(('Y','Fold vs flop cbet'),d);self.assertNotIn(('Hero','Fold vs flop cbet'),d);self.assertEqual(d['X','Flop fold facing wager'],[1,2])
    def test_probe_chop(self):
        h=parse(raw({'A':1000,'Hero':1000},['A: raises 20 to 40','Hero: calls 20',F,'Hero: checks','A: checks',T,'Hero: bets 30','A: calls 30',R,'Hero: checks','A: checks'],{'A':70,'Hero':70}));d=calc(h)
        self.assertEqual(d['Hero','Turn probe'],[1,1]);self.assertNotIn(('A','Delayed Turn cbet'),d);self.assertEqual(d['A','Missed Flop cbet'],[1,1]);self.assertEqual(d['A','W$SD'],[1,1]);self.assertEqual(d['Hero','W$SD'],[1,1])
    def test_delayed(self):
        h=parse(raw({'A':1000,'Hero':1000},['A: raises 20 to 40','Hero: calls 20',F,'Hero: checks','A: checks',T,'Hero: checks','A: bets 25','Hero: folds','Uncalled bet (25) returned to A'],{'A':80}));d=calc(h)
        self.assertEqual(d['A','Delayed Turn cbet'],[1,1]);self.assertEqual(d['Hero','Turn probe'],[0,1]);self.assertNotIn(('A','Turn cbet'),d)
    def test_reopened_cumulative(self):
        # Cumulative increase 100->150->220 exceeds last full increment 80 for opener,
        # but not for caller who first acted at 150. Use a second responsive deep stack.
        h=parse(raw({'X':150,'Caller':1000,'Y':220,'Hero':1000,'Deep':1000},[
            'Hero: raises 80 to 100','Deep: calls 100','X: raises 50 to 150 and is all-in','Caller: calls 140',
            'Y: raises 70 to 220 and is all-in','Hero: calls 120','Deep: calls 120','Caller: calls 70',
            F,'Caller: checks','Hero: checks','Deep: checks',T,'Caller: checks','Hero: checks','Deep: checks',R,'Caller: checks','Hero: checks','Deep: checks'],{'Deep':1030}));pf=h.actions['Preflop']
        self.assertTrue(pf[5].raisable);self.assertTrue(pf[6].raisable);self.assertFalse(pf[7].raisable)
    def test_chain(self):
        h=parse(raw({'A':1000,'Hero':1000},['A: raises 20 to 40','Hero: calls 20',F,'Hero: checks','A: bets 30','Hero: calls 30',T,'Hero: checks','A: bets 50','Hero: calls 50',R,'Hero: checks','A: bets 90','Hero: folds','Uncalled bet (90) returned to A'],{'A':240}));d=calc(h)
        for st in ['Flop','Turn','River']:self.assertEqual(d['A',st+' cbet'],[1,1])
        self.assertEqual(d['Hero','Fold vs River cbet'],[1,1])
    def test_cli_and_determinism(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);f=p/'hand.txt';f.write_text(raw({'A':1000,'Hero':1000},['A: folds','Uncalled bet (10) returned to Hero'],{'Hero':20}));m=run(f,p/'out',1)
            self.assertEqual(m,run(f,p/'out2',1))
            with gzip.open(p/'out'/'totals.csv.gz','rt') as g:
                a=list(csv.DictReader(g));self.assertTrue(any(x['metric']=='4bet' and x['rate_fraction']=='NA' for x in a))
if __name__=='__main__':unittest.main()
