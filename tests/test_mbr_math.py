import unittest
from itertools import permutations
from fractions import Fraction
from random import Random
from mbr_math import RULES, economy, icm, risk, settle, future, Branch, evaluate, fgs


def reference(s):
    result = [Fraction(0) for _ in s]
    for order in permutations(range(len(s))):
        remain = sum(s)
        probability = Fraction(1)
        for i in order:
            probability *= Fraction(s[i], remain)
            remain -= s[i]
        for i, prize in zip(order, (4, 3, 2)):
            result[i] += probability * prize
    return result


def ko(s, p, r, **kw):
    return settle(s, p, r, stage="final", **kw)


class Verification(unittest.TestCase):
    def test_reference(self):
        rng = Random(81)
        for n in range(2, 8):
            s = [rng.randint(1, 200) for _ in range(n)]
            for a, b in zip(icm(s, 1).usd, reference(s)):
                self.assertAlmostEqual(a, float(b), 12)

    def test_mass(self):
        for n in range(3, 19):
            state = icm(range(1, n + 1), 10)
            self.assertAlmostEqual(sum(state.usd), 90)
            self.assertAlmostEqual(sum(state.bi), 9)
            for col in zip(*state.places):
                self.assertAlmostEqual(sum(col), 1)

    def test_equal(self):
        for v in icm([100] * 9, 3).usd:
            self.assertAlmostEqual(v, 3)

    def test_hu(self):
        self.assertEqual(icm([3, 1], 1).usd, (3.75, 3.25))
        self.assertEqual(risk([3, 1], 1, 1, 0), (1, 0))

    def test_bubbles(self):
        for s in ([50, 50, 40, 1], [50, 50, 2, 1]):
            bf, rp = risk(s, 1, 0, 1)
            self.assertGreater(bf, 1)
            self.assertAlmostEqual(rp, bf / (1 + bf) - 0.5)
            self.assertGreater(bf, risk(s, 1, 0, 3)[0])

    def test_zero(self):
        self.assertEqual(icm([0, 100, 0], 3).usd, (0, 12, 0))
        with self.assertRaises(ValueError):
            icm([0, 0], 3)

    def test_coverage_return(self):
        self.assertEqual(ko([4, 7], [4, 7], [1, 2]).shares, (0, 1))
        self.assertEqual(ko([4, 7], [4, 7], [2, 1]).stacks, (8, 3))
        self.assertEqual(ko([4, 7], [4, 7], [2, 1]).shares, (0, 0))

    def test_multi(self):
        o = ko([5, 15, 20, 30], [5, 15, 20, 20], [4, 1, 2, 3])
        self.assertEqual(o.stacks, (20, 0, 0, 50))
        self.assertEqual(o.ranks, {2: 3, 1: 4})
        self.assertEqual(o.shares, (0, 0, 0, 2))

    def test_split_side(self):
        o = ko([2, 6, 10, 10], [2, 6, 10, 10], [5, 1, 3, 3])
        self.assertEqual(o.shares, (0, 0, 0.5, 0.5))
        self.assertEqual(o.stacks, (8, 0, 10, 10))

    def test_folded(self):
        o = ko([5, 10, 10, 20], [5, 5, 3, 0], [1, 3, None, None])
        self.assertEqual(o.stacks, (0, 18, 7, 20))
        self.assertGreater(icm(o.stacks, 1).usd[3], 0)

    def test_odd(self):
        with self.assertRaises(ValueError):
            ko([3] * 3, [3] * 3, [1, 2, 2])
        self.assertEqual(
            ko([3] * 3, [3] * 3, [1, 2, 2], odd_order=[2, 1, 0]).stacks, (0, 4, 5)
        )

    def test_simultaneous(self):
        o = ko([4] * 3, [4] * 3, [1, 1, 2], button=0)
        self.assertEqual(o.ranks, {1: 2, 0: 3})
        self.assertEqual(o.shares, (0, 0, 2))

    def test_boundary(self):
        args = ([2, 3], [2, 2], [1, 2])
        with self.assertRaises(ValueError):
            settle(*args, stage="transition")
        self.assertEqual(settle(*args, stage="transition", eligible=[0]).shares, (0, 1))
        self.assertEqual(settle(*args, stage="rush").shares, (0, 0))

    def test_bounty(self):
        for b, expected in zip(
            (0.25, 1, 3, 10, 25), (0.236249997, 0.945, 2.835, 9.45, 23.6249998)
        ):
            data = RULES["limits"][str(b)]
            self.assertEqual(sum(data["counts"]), 100000000)
            self.assertEqual(economy(b)[1], expected)
            self.assertAlmostEqual(9 * b + 8 * expected, 18 * b * 0.92, places=5)
            self.assertAlmostEqual(sum(future([1, 2, 3, 0], b)), 2 * expected)

    def test_actions(self):
        branches = [Branch(0.6, (10, 10), (2, 1)), Branch(0.4, (10, 10), (1, 2))]
        a = evaluate(
            [10, 10], 1, 0, {"call": branches, "fold": [Branch(1, (1, 2), (None, 1))]}
        )
        self.assertEqual(a["call"]["chip_ev"], 2)
        self.assertAlmostEqual(a["call"]["prize_icm_usd"], 3.6)
        self.assertAlmostEqual(a["call"]["total_modeled_usd"], 3.6 + 0.6 * 0.945)
        self.assertEqual(a["call"]["future_usd"], 0)
        self.assertEqual(a["fold"]["chip_ev"], -1)
        with self.assertRaises(ValueError):
            evaluate([10, 10], 1, 0, {"raise": branches[:1]})

    def test_fgs(self):
        history = []

        def policy(s, d, sb, bb, posts, t):
            history.append((d, posts))
            # The small blind calls. Unequal blind posts alone are not a showdown.
            return [Branch(1, (posts[0], posts[2], posts[2]), (1 if s[0] else None, 3, 2))]

        result = fgs([1, 20, 20], 1, 0, [(1, 2, 1), (2, 4, 1)], policy)
        self.assertEqual(history, [(0, (1, 2, 3)), (1, (0, 3, 5))])
        self.assertAlmostEqual(sum(result), 9)
        self.assertEqual(result[0], 2)


if __name__ == "__main__":
    unittest.main()
