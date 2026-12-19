"""Differential checks against independent rational arithmetic."""
import random
from fractions import Fraction

import mbr_math as prod
from tests.oracle_reference import icm_reference, settlement_reference


def test_exact_icm_1000():
    rng = random.Random(9217)
    for _ in range(1000):
        n = rng.randint(2, 9)
        stacks = [rng.randint(1, 18000) for _ in range(n)]
        prizes = [40, 30, 20][:n]
        expected = icm_reference(stacks, prizes)
        actual = prod.icm(stacks, 10, prizes).usd
        assert all(abs(x - float(y)) < 1e-10 for x, y in zip(actual, expected))


def test_settlement_10000():
    rng = random.Random(20240517)
    for _ in range(10000):
        n = rng.randint(2, 9)
        stacks = [rng.randint(10, 100) for _ in range(n)]
        shover = rng.randrange(n)
        target = stacks[shover]
        paid = [2] * n
        paid[shover] = target
        scores = [None] * n
        scores[shover] = rng.randrange(5)
        for i in range(n):
            if i != shover and rng.random() < .6:
                paid[i] = min(stacks[i], target)
                scores[i] = rng.randrange(5)
        expected, shares = settlement_reference(stacks, paid, scores)
        actual = prod.settle(stacks, paid, scores, stage="final",
                             button=0, odd_order=tuple(range(n)))
        assert actual.stacks == expected, (stacks, paid, scores)
        assert all(abs(x - float(y)) < 1e-12
                   for x, y in zip(actual.shares, shares))
        assert sum(actual.stacks) == sum(stacks)


def test_nine_player_decision_ev():
    stacks = (2800, 2400, 2100, 1800, 1600, 1500, 2200, 1300, 2300)
    paid = (20, 20, 20, 20, 20, 20, 2200, 70, 2200)
    fold_paid = paid[:-1] + (120,)
    win = (None,) * 6 + (1, None, 2)
    lose = (None,) * 6 + (2, None, 1)
    fold = (None,) * 6 + (2, None, None)
    prizes, mu = prod.economy(10)
    actions = {"call": [prod.Branch(.4, paid, win), prod.Branch(.6, paid, lose)],
               "fold": [prod.Branch(1, fold_paid, fold)]}
    result = prod.evaluate(stacks, 10, 8, actions, button=6)
    for name, rows in actions.items():
        prize = bounty = chips = Fraction(0)
        for row in rows:
            end, shares = settlement_reference(stacks, row.paid, row.scores)
            p = Fraction(str(row.probability))
            prize += p * icm_reference(end, prizes)[8]
            bounty += p * shares[8] * Fraction(str(mu))
            chips += p * (end[8] - stacks[8])
        assert abs(result[name]["prize_icm_usd"] - float(prize)) < 1e-10
        assert abs(result[name]["immediate_usd"] - float(bounty)) < 1e-10
        assert abs(result[name]["chip_ev"] - float(chips)) < 1e-10
