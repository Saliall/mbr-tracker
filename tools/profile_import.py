"""Measure fresh import using a temporary on-disk database; never save raw hands."""
import argparse
import cProfile
import pstats
import sys
import tempfile
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import store


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, help="Optional local .prof file")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        conn = store.connect(Path(tmp) / "profile.sqlite")
        profiler = cProfile.Profile()
        try:
            start = perf_counter()
            counts, errors = profiler.runcall(store.import_paths, conn, args.paths)
            elapsed = perf_counter() - start
            report, stats = store.report(conn)
        finally:
            conn.close()
    print(f"Counts: {counts}; elapsed: {elapsed:.3f}s; errors: {len(errors)} (up to 500 retained)")
    print("Rush:", report)
    print("Hero stats:", stats)
    pstats.Stats(profiler).strip_dirs().sort_stats("cumulative").print_stats(20)
    if args.output:
        profiler.dump_stats(str(args.output))
    return int(bool(counts.get("errors")))


if __name__ == "__main__":
    raise SystemExit(main())
