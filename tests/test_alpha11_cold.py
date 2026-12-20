from contextlib import closing

from archive_cache import ArchiveCache
from night_stats import detail
from performance_indexes import ensure
from store import connect, import_paths
from tests.fixtures import walk


def test_matrix_filter_switch_and_reimport(tmp_path):
    path = tmp_path/'fixture.sqlite'
    source = tmp_path/'hands.txt'
    source.write_text(walk(1)+'\n'+walk(2).replace('[As Ad]', '[Kh Kd]'), encoding='utf8')
    with closing(connect(path)) as c, closing(ArchiveCache()) as cache:
        assert not import_paths(c, [source])[1]
        def read(label):
            query = dict(stage='rush', stat='@sample', research=dict(holding=[label]))
            return cache.get(path, 'detail', query, lambda: detail(c, query), lambda: False)

        aa = read('AA')
        assert aa['seen'] == 1 and set(aa['classes']) == {'AA'}
        assert set(read('KK')['classes']) == {'KK'}
        assert read('AA') == aa and cache.hits == 1
        assert ensure(c)
        assert read('AA') == aa and cache.hits == 1
        source.write_text(walk(3), encoding='utf8')
        assert not import_paths(c, [source])[1]
        assert read('AA')['seen'] == 2
        assert read('KK')['seen'] == 1
        assert read('AA')['seen'] == 2 and cache.hits == 2


def test_graph_action_batch_matches_json1(tmp_path):
    from explorer import explore
    from tools.representative import synthetic
    source = tmp_path/'mixed.txt'
    source.write_text('\n'.join(synthetic(i) for i in range(1, 9)), encoding='utf8')
    with closing(connect(':memory:')) as c:
        assert not import_paths(c, [source])[1]
        # Also exercise the fallback for records outside the canonical format.
        c.execute("UPDATE hands SET actions='[[0.0,\"Hero\",\"raises\"],[1,\"Hero\",\"bets\"]]' WHERE id='BR1'")
        for stage in ('rush', 'final'):
            for pots in ('unraised', 'single', 'threebet', 'fourbet', 'reraised'):
                for street, action in ((None,'checks'), ('flop','bets'), ('turn','calls'), ('river','bets')):
                    research = dict(pots=pots, post_street=street, post_action=action, net_min=-500)
                    query = dict(stage=stage, research=research, breakdown=True)
                    reference = explore(c, query)
                    graph = explore(c, dict(query, graph_only=True))
                    for key in ('n', 'graph', 'breakdown', 'summary', 'volume', 'lines'):
                        assert graph[key] == reference[key]


def test_graph_reused_connection_with_live_cursor(tmp_path):
    from explorer import explore
    from tools.representative import synthetic
    source = tmp_path/'mixed.txt'
    source.write_text(synthetic(2), encoding='utf8')
    with closing(connect(':memory:')) as c:
        assert not import_paths(c, [source])[1]
        query = dict(stage='rush', graph_only=True, research=dict(pots='single', post_action='bets'))
        expected = explore(c, query)
        assert expected['n'] == 1
        with closing(c.execute('SELECT 1 UNION ALL SELECT 2')) as cursor:
            assert explore(c, query) == expected
            assert [row[0] for row in cursor] == [1, 2]


def test_optional_ledger_preserves_filtered_reports(tmp_path):
    from explorer import explore
    from performance_indexes import hero_ledger
    from tools.representative import synthetic
    source = tmp_path/'mixed.txt'
    source.write_text('\n'.join(synthetic(i) for i in range(1, 25)), encoding='utf8')
    with closing(connect(tmp_path/'mixed.sqlite')) as c:
        assert not import_paths(c, [source])[1]

        def reports():
            for stage in ('rush', 'final'):
                for extra in ({}, {'research': {'holding': ['AA']}}, {'min_bb': 2}, {'chosen': ['BB']}):
                    f = dict(stage=stage, **extra)
                    for stat in ('WTSD', 'PFR', '@sample', 'missing'):
                        yield detail(c, dict(f, stat=stat))
                    yield explore(c, dict(f, profile_only=True))
                    yield explore(c, dict(f, graph_only=True, breakdown=True))
                    yield explore(c, dict(f, popup_stats=['WTSD', 'PFR'], popup_group='seats'))
                    yield explore(c, dict(f, page=True))

        assert not hero_ledger(c)
        expected = list(reports())
        assert ensure(c) and hero_ledger(c)
        assert list(reports()) == expected
        c.execute('DROP INDEX perf_hero_ledger')
        c.execute("CREATE INDEX perf_hero_ledger ON stats(stat) WHERE name='Other'")
        assert not hero_ledger(c)
        assert list(reports()) == expected
