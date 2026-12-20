"""Read benchmark only. Repeat two synthetic parser fixtures, omit stat ledger."""

from tempfile import TemporaryDirectory
from pathlib import Path
from time import perf_counter
from archive_cache import ArchiveCache
from explorer import scope
from store import connect, import_paths
from tests.fixtures import walk, allin
from performance_indexes import ensure


def run(root):
    db = root / "test.sqlite"
    c = connect(db)
    src = root / "in.txt"
    src.write_text(allin(1) + "\n" + walk(2))
    assert not import_paths(c, [src])[1]
    for table in ("hands", "players"):
        c.execute(f"CREATE TEMP TABLE orig_{table} AS SELECT * FROM {table}")
    cache = ArchiveCache()
    total = 2
    for target in (50000, 100000, 500000):
        while total < target:
            with c:
                for table in ("hands", "players"):
                    fields = ",".join(
                        r[1] for r in list(c.execute(f"pragma table_info({table})"))[1:]
                    )
                    c.execute(
                        f"""WITH RECURSIVE seq(i) AS (SELECT ? UNION ALL SELECT i+2 FROM seq WHERE i+2<?)
                    INSERT INTO {table} SELECT printf('%09d',i+cast(substr({"id" if table == "hands" else "hand_id"},3) as int)),{fields} FROM seq CROSS JOIN orig_{table}""",
                        (total, min(total + 10000, target)),
                    )
            total = min(total + 10000, target)
        ensure(c)
        for key, r in [
            ("base", {}),
            (
                "role",
                dict(
                    tree=dict(
                        v=1, kind="role", role="open", position="UTG", min=4, max=10
                    )
                ),
            ),
            ("legacy", dict(pots="threebet")),
            ("sql", dict(tree=dict(v=1, kind="net", min=1))),
            (
                "line",
                dict(
                    tree=dict(
                        v=1,
                        kind="line",
                        street=0,
                        mode="ordered",
                        steps=[
                            dict(who="villain", action="raises"),
                            dict(who="hero", action="push"),
                        ],
                    )
                ),
            ),
        ]:
            f = dict(stage="rush", research=r)

            def compute():
                q, args = scope(f)
                return list(
                    c.execute(
                        "SELECT count(*),100*avg(1.0*h.net/h.bb)" + q, args
                    ).fetchone()
                )

            cache.clear()
            times = []
            for _ in range(2):
                start = perf_counter()
                result = cache.get(db, "explore", f, compute, lambda: False)
                times.append(round(1000 * (perf_counter() - start), 3))
            print(target, key, result, *times, flush=True)
        cache.close()
    c.close()


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        run(Path(directory))
