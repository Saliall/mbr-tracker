"""Non-private native Range Engine latency with fixed inputs and seed."""
import cProfile
from ctypes import c_int
import json
from time import perf_counter
from statistics import median, quantiles

from night_ranges import equity, evaluator


def main():
    hero=["Ah","Kd"]
    flop=["2s","6h","9d"]
    turn=flop+["Js"]
    cases={
        "preflop_hu": ([],["AA,JJ,AKs,QJs"]),
        "flop_hu": (flop,["AA,JJ,AKs,QJs"]),
        "turn_hu": (turn,["AA,JJ,AKs,QJs"]),
        "flop_multiway": (flop,["AA,QQ,AQs,QJs","KK,TT,AKs,AJs"]),
    }
    for label,(board,ranges) in cases.items():
        durations=[]
        for _ in range(7):
            begin=perf_counter()
            result=equity(hero,board,ranges,samples=3000,seed=787)
            durations.append((perf_counter()-begin)*1000)
        profile=cProfile.Profile()
        profile.runcall(equity,hero,board,ranges,samples=3000,seed=787)
        hottest=sorted(((row.totaltime,str(row.code)) for row in profile.getstats()),reverse=True)[:6]
        print(json.dumps(dict(case=label,method=result["method"],deals=result["iterations"],
                              first_ms=round(durations[0],3),median_ms=round(median(durations[1:]),3),
                              p95_ms=round(quantiles(durations[1:],n=20,method="inclusive")[-1],3),
                              profiled_hotspots=hottest)),flush=True)

    rank = evaluator()
    cards = (0, 5, 10, 15, 20, 25, 30)
    ar = c_int*7
    prepared = ar(*cards)
    n = 100000
    values = {}
    for mode in ("reused_ctypes_array", "new_ctypes_array"):
        duration = []
        for _ in range(7):
            begin = perf_counter()
            for _ in range(n):
                rank(prepared if mode == "reused_ctypes_array" else ar(*cards))
            duration.append((perf_counter()-begin)*1e9/n)
        values[mode] = round(median(duration[1:]),1)
    print(json.dumps(dict(evaluate7_call_ns=values, repeats=7, calls_each=n,
                          note="C++ execution + ctypes + Python loop, not an isolated FFI cost")))


if __name__=="__main__":
    main()
