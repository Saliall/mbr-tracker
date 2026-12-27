"""Independent arithmetic for the usability-stage active selection cohorts."""
from contextlib import closing

from explorer import explore
from store import connect, import_paths
from tests.test_alpha17_cbet import hand, FLOP


def test_cohort_decision_counts_hand_membership_and_missing_ev(tmp_path):
    start = 'O: raises 20 to 40\nS: folds\nHero: '
    stacks = dict(O=300, S=300, Hero=300)
    win = hand(10, start + f'calls 20\n{FLOP}\nHero: bets 40\nO: folds\nUncalled bet (40) returned to Hero', 90, stacks=stacks, size=5)
    loss = hand(11, start + 'folds\nUncalled bet (20) returned to O', 50, stacks=stacks, size=5, winner='O')
    no = hand(12, start + 'folds\nUncalled bet (20) returned to O', 50, stacks=stacks, size=5, winner='O')
    path = tmp_path / 'fixture.txt'
    path.write_text('\n'.join([win, loss, no]))
    with closing(connect(tmp_path / 'db.sqlite')) as c:
        assert import_paths(c, [path]) == ({'rush': 3}, [])
        # Inject abstract, valid ledger totals: mixed outcomes in one hand,
        # all misses in another, and a third hand without any opportunity.
        ids = {int(i.replace('BR', '')): i for i, in c.execute('SELECT id FROM hands')}
        for k, n, d in [(10, 2, 3), (11, 0, 2), (12, 0, 0)]:
            c.execute('INSERT INTO stats(hand_id,name,stat,hits,opps) VALUES(?,?,?,?,?)', (ids[k], 'Hero', 'Oracle decisions', n, d))
        c.execute('UPDATE hands SET ev_status=? WHERE id=?', ('unresolved', ids[11]))
        q = dict(stage='rush', stat='Oracle decisions', page=True, cohort=True)
        for outcome, expected, net, rate in [('hits', {ids[10]}, 2.5, 250), ('missed', {ids[10], ids[11]}, 1.5, 75), ('opportunities', {ids[10], ids[11]}, 1.5, 75)]:
            request = dict(q, stat_outcome=outcome)
            result = explore(c, request)
            totals = result['cohort']
            assert {r['id'] for r in result['rows']} == expected
            assert result['count'] == totals['current']['hands'] == len(expected)
            assert (totals['hits'], totals['opportunities']) == (2, 5)
            assert (totals['current']['net_bb'], totals['current']['bb100']) == (net, rate)
            assert totals['current']['evbb100'] == (250 if outcome == 'hits' else None)
            # Summary and paginated results are derived from the same full membership.
            summary = explore(c, dict(request, summary_only=True, offset=100))
            assert summary['current'] == totals['current']
            assert summary['eligible']['hands'] == 2
        empty = explore(c, dict(q, search=ids[12], stat_outcome='hits'))
        assert empty['count'] == empty['cohort']['current']['hands'] == 0
        assert empty['cohort']['current']['net_bb'] is None
        assert empty['cohort']['opportunities'] == 0
