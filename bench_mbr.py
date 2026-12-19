from random import Random
from time import perf_counter
import platform
from mbr_math import Branch, evaluate, icm


def run():
    print(platform.platform(), platform.python_version(), platform.machine())
    rng = Random(42)
    tables = [tuple(rng.randrange(100, 20000) for _ in range(9)) for _ in range(30000)]
    start = perf_counter()
    check = sum(icm(s, 10).usd[0] for s in tables)
    report("ICM 9 players", len(tables), start, check)
    start = perf_counter()
    check = 0.0
    for s in tables:
        paid = (min(s[:2]),) * 2 + (0,) * 7
        rows = [
            Branch(p, paid, scores + (None,) * 7)
            for p, scores in ((0.52, (1, 2)), (0.48, (2, 1)))
        ]
        check += evaluate(s, 10, 0, {"call": rows})["call"]["total_modeled_usd"]
    report("Call 2 branches", len(tables), start, check)


def report(label, n, start, check):
    elapsed = perf_counter() - start
    print(
        f"{label}: {n} / {elapsed:.3f} s = {n / elapsed:.1f} hands/s; checksum {check:.8f}"
    )


if __name__ == "__main__":
    run()
