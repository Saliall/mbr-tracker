"""Independent acceptance: 0 observed hands does not imply a measured 0 BB/100."""
from contextlib import closing

import pytest

from explorer import explore
from store import connect, report


@pytest.mark.parametrize('request_kind', ['explore', 'profile', 'graph', 'report'])
def test_empty_rate_is_undefined_not_break_even(request_kind):
    with closing(connect(':memory:')) as db:
        flags = {'profile': {'profile_only':True}, 'graph':{'graph_only':True, 'breakdown':True}}
        if request_kind == 'report':
            metrics = report(db)[0]
        else:
            data = explore(db, {'stage':'rush', **flags.get(request_kind,{})})
            metrics = data['summary']
        assert metrics['n'] == 0
        assert metrics['bb100'] is None
        assert metrics['evbb100'] is None
