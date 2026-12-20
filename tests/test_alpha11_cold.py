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
