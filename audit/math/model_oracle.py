"""Reference algebra only; no imports from the application."""
from fractions import Fraction
from itertools import combinations
from math import comb


def race_probabilities(stacks, paid_places):
    """Independent clocks T_i ~ Exp(s_i): evaluate finishing-place probabilities
    by integrating each clock's density at t and inclusion/exclusion of clocks
    finishing before it. No DP, finish-order permutations, or simulation.
    """
    s=list(stacks)
    result=[[Fraction(0) for _ in range(paid_places)] for _ in s]
    for i,rate in enumerate(s):
        if not rate: continue
        others={k for k,x in enumerate(s) if x and k!=i}
        for before_n in range(min(paid_places,len(others)+1)):
            for before in combinations(others,before_n):
                baseline=rate+sum(s[k] for k in others.difference(before))
                for q in range(len(before)+1):
                    for extras in combinations(before,q):
                        result[i][before_n]+=(-1)**q*Fraction(rate,baseline+sum(s[j] for j in extras))
    return result


def board_ways(exposed, seats):
    return comb(52-2*seats-exposed,5-exposed)

