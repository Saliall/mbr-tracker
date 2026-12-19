import unittest
from tests.decision_oracle import restore_state,ValidationError

def cfg(stacks,actions=(),**kw):
    return dict(players=[dict(id=str(i),seat=i,stack=s) for i,s in enumerate(stacks)],button='0',small_blind=50,big_blind=100,actions=list(actions),**kw)
def a(i,t,to=None):return dict(player=str(i),type=t,**({'to':to} if to is not None else {}))
class Tests(unittest.TestCase):
    def test_short_bb(self):
        s=restore_state(cfg([1000,1000,60]));self.assertEqual((s['call_amount'],s['min_raise_to']),(100,200))
    def test_hu_short(self):
        s=restore_state(cfg([1000,60]));self.assertEqual((s['next_actor'],s['call_amount'],s['total_pot']),('0',10,110))
    def test_reopen(self):
        s=restore_state(cfg([1000,200,1000,150],[a(3,'all_in'),a(0,'call'),a(1,'all_in'),a(2,'call')]));self.assertFalse(s['can_raise']);self.assertEqual(s['call_amount'],50)
    def test_reopen_earlier(self):
        s=restore_state(cfg([1000,200,1000,1000,150],[a(3,'call'),a(4,'all_in'),a(0,'call'),a(1,'all_in'),a(2,'call')]));self.assertTrue(s['can_raise'])
    def test_return(self):
        c=cfg([1000,300],[a(0,'raise',500)]);s=restore_state(c);self.assertEqual(s['total_pot'],600);self.assertEqual(s['uncalled_returned']['0'],0)
        s=restore_state(c,c['actions']+[a(1,'call')]);self.assertEqual(s['total_pot'],600);self.assertEqual(s['uncalled_returned']['0'],200)
    def test_future(self):
        c=cfg([1000]*3,[a(0,'call'),a(1,'call'),a(2,'check')],current_street='flop');self.assertEqual(restore_state(c,stop_before_index=1),restore_state(cfg([1000]*3,[a(0,'call')])))
    def test_invalid(self):
        with self.assertRaises(ValidationError):restore_state(cfg([1000]*3,[a(0,'raise',150)]))

class Extended(unittest.TestCase):
    def test_side_pots(self):
        s=restore_state(cfg([100,1000,1000],[a(0,'all_in'),a(1,'raise',300),a(2,'call')]))
        self.assertEqual(s['pots'],[dict(amount=300,eligible=('0','1','2')),dict(amount=400,eligible=('1','2'))])
    def test_dead_chips(self):
        s=restore_state(cfg([1000]*3,[a(0,'raise',300),a(1,'fold'),a(2,'call')]))
        self.assertEqual(s['pots'],[dict(amount=650,eligible=('0','2'))])
    def test_cover(self):
        s=restore_state(cfg([1000,1000,1100],[a(0,'raise',300),a(1,'fold'),a(2,'raise',600)]))
        self.assertNotIn('2',s['bustable_opponents'])
    def test_walk(self):
        s=restore_state(cfg([1000]*3,[a(0,'fold'),a(1,'fold')]))
        self.assertEqual(s['total_pot'],100)
        self.assertEqual(s['uncalled_returned']['2'],50)
    def test_random(self):
        import random
        from tests.decision_oracle import DecisionOracle,STREETS
        r=random.Random(9217)
        for _ in range(10000):
            stacks=[r.randint(1,2000) for _ in range(r.randint(2,9))]
            o=DecisionOracle(cfg(stacks))
            for step in range(100):
                s=o.state()
                self.assertEqual(sum(p['stack'] for p in s['players'].values())+s['total_pot'],sum(stacks))
                self.assertEqual(sum(p['amount'] for p in s['pots']),s['total_pot'])
                self.assertTrue(all(p['stack']>=0 for p in s['players'].values()))
                if s['hand_complete']:break
                if s['betting_closed']:
                    o.advance_to(STREETS[o.street+1]);continue
                t=r.choice(s['legal_actions']); act=dict(player=s['next_actor'],type=t)
                if t in ('raise','bet'):act['to']=r.randint(s['min_legal_raise_to'],s['max_raise_to'])
                o.apply_action(act)
            else:self.fail('sequence did not terminate')
