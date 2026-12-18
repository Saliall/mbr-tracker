"""Stable synthetic workloads; compare measurements on the same machine."""
import core
import ev
import store
from tests.fixtures import allin, walk


def test_parse_benchmark(benchmark):
    hand = walk()
    assert benchmark(core.parse, hand).hero.position == "BB"


def test_preflop_ev_benchmark(benchmark):
    h = core.parse(allin())
    value, status = benchmark.pedantic(ev.adjusted, args=(h,), rounds=3, iterations=1)
    assert status == "adjusted"
    assert 95 < value < 110


def test_import_benchmark(benchmark, tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text("\n".join(walk(i) for i in range(1, 301)), encoding="utf-8")

    def fresh_import():
        # A fresh in-memory DB for every round; no duplicate-only timing.
        c = store.connect(":memory:")
        try:
            return store.import_paths(c, [path])
        finally:
            c.close()

    counts, errors = benchmark.pedantic(fresh_import, rounds=5, iterations=1)
    assert counts == {"rush": 300}
    assert not errors
