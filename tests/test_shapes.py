"""The two shapes the feature chains are made of, against values known another way."""
import unittest
from fractions import Fraction as Q

from cadexact import shapes as T
from cadexact.exact import PI, qpi, enclose


def same(x, y):
    a, b = qpi(x), qpi(y)
    if a is not None and b is not None:
        return a == b
    (lo, hi), (lo2, hi2) = enclose(x, 120), enclose(y, 120)
    return abs(lo - lo2) < Q(1, 10 ** 30) and abs(hi - hi2) < Q(1, 10 ** 30)


class Turned(unittest.TestCase):
    def test_ball(self):
        R = Q(7)
        ball = [("out", Q(0), R, -R, R)]
        self.assertTrue(same(T.volume(ball), PI * R ** 3 * Q(4, 3)))
        self.assertTrue(same(T.area(ball), 4 * PI * R * R))

    def test_torus(self):
        # the outer half of a torus less the inner half of the hole it leaves in a cylinder
        R, r = Q(9), Q(2)
        outer = T.volume([("out", R, r, -r, r)])
        inner = T.volume([("in", R, r, -r, r)])
        self.assertTrue(same(outer - inner, 2 * PI * PI * R * r * r))
        self.assertTrue(same(T.side([("out", R, r, -r, r)]) + T.side([("in", R, r, -r, r)]), 4 * PI * PI * R * r))

    def test_rounded_rim(self):
        r, h, p = Q(10), Q(30), Q(2)
        body = [("cyl", r, h - p), ("out", r - p, p, Q(0), p)]
        self.assertTrue(same(T.volume(body), PI * r * r * h - T.rim_cut(r, p)))
        self.assertTrue(same(T.area(body), 2 * PI * r * (h - p) + PI * r * r + PI * (r - p) ** 2
                             + PI * PI * p * (r - p) + 2 * PI * p * p))

    def test_chamfered_rim(self):
        r, h, d = Q(10), Q(30), Q(2)
        body = [("cyl", r, h - d), ("cone", r, r - d, d)]
        self.assertTrue(same(T.volume(body), PI * r * r * h - PI * d * d * (r - d / 3)))

    def test_inside_round_by_pappus(self):
        # a square corner of side p less a quarter disc, turned at the foot of a boss of radius r
        r, p = Q(14), Q(4)
        added = T.piece_volume(("in", r + p, p, -p, Q(0))) - PI * r * r * p
        square = 2 * PI * (r + p / 2) * p * p
        quarter = 2 * PI * (r + p - 4 * p / (3 * PI)) * PI * p * p / 4
        self.assertTrue(same(added, square - quarter))

    def test_step_rings(self):
        body = [("cyl", Q(5), Q(1)), ("cyl", Q(3), Q(1))]
        self.assertTrue(same(T.area(body), 2 * PI * 25 + 2 * PI * 5 + 2 * PI * 3))


class Pill(unittest.TestCase):
    def test_sharp_end(self):
        self.assertTrue(same(T.pill_volume(Q(60), Q(40), Q(25), Q(5)), (2400 - (4 - PI) * 25) * 25))

    def test_round_end_is_a_rim_at_the_corners(self):
        # two pills that differ only in their straight sides differ by the straight part
        a, b, c, rho, r2 = Q(60), Q(40), Q(25), Q(8), Q(5)
        d = T.pill_volume(a + 10, b, c, rho, r2) - T.pill_volume(a, b, c, rho, r2)
        self.assertTrue(same(d, 10 * (b * c - 2 * (1 - PI / 4) * r2 * r2)))

    def test_limits(self):
        with self.assertRaises(ValueError):
            T.pill_volume(Q(10), Q(10), Q(10), Q(2), Q(3))
        with self.assertRaises(ValueError):
            T.pill_volume(Q(10), Q(10), Q(10), Q(5), Q(1))


if __name__ == "__main__":
    unittest.main()
