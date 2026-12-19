"""Compare independent prefix replay with production action options."""
import random
from decision_state import _options
from tests.decision_oracle import DecisionOracle, STREETS
from tests.test_decision_oracle import cfg


def test_options_10000():
    rng = random.Random(9217)
    counts = [0, 0, 0, 0]
    for _ in range(10000):
        oracle = DecisionOracle(cfg([rng.randint(1, 2000) for _ in range(rng.randint(2, 9))]))
        for _step in range(100):
            s = oracle.state()
            if s['hand_complete']:
                break
            i = s['next_actor']
            if i is None:
                oracle.advance_to(STREETS[oracle.street + 1])
                continue
            ps = {j: dict(stack=p['stack'], live=p['street_contributed'], folded=p['folded']) for j, p in oracle.p.items()}
            opt = _options(ps, i, oracle.price, oracle.step, oracle.seen)
            assert s['call_amount'] == opt['call']
            assert s['can_raise'] == opt['can_raise']
            assert s['min_legal_raise_to'] == opt['min_to']
            assert set(s['legal_actions']) - {'all_in'} == set(opt['legal'])
            assert ('all_in' in s['legal_actions']) == opt['all_in_legal']
            counts[oracle.street] += 1
            t = rng.choice(s['legal_actions'])
            action = dict(player=i, type=t)
            if t in ('raise', 'bet'):
                action['to'] = rng.randint(s['min_legal_raise_to'], s['max_raise_to'])
            oracle.apply_action(action)
        else:
            raise AssertionError('sequence did not terminate')
    assert all(counts)
    print('Compared states by street:', counts)
