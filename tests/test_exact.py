import unittest
from fractions import Fraction as Q
from cadexact.exact import PI, q, sqrt, atan, acos, asin, enclose, qpi, decimal, dec, show, sign, X


class Exact(unittest.TestCase):
    def test_pi_digits(self):
        lo, hi = enclose(PI, 200)
        # 50 digits of pi, from the literature
        ref = Q("3.14159265358979323846264338327950288419716939937510")
        self.assertLess(lo, ref + Q(1, 10 ** 50))
        self.assertGreater(hi, ref)
        self.assertLess(hi - lo, Q(1, 10 ** 55))

    def test_no_floats(self):
        with self.assertRaises(TypeError):
            q(0.5)
        with self.assertRaises(TypeError):
            PI * 0.5

    def test_qpi(self):
        v = PI * Q(9) * 4 + 2 * PI * PI * 3 - 7
        self.assertEqual(qpi(v), {0: Q(-7), 1: Q(36), 2: Q(6)})
        self.assertIsNone(qpi(sqrt(2) * PI))
        self.assertEqual(qpi(sqrt(Q(9, 4))), {0: Q(3, 2)})
        self.assertEqual(show(PI * 2 - 1), "-1 + 2*pi")

    def test_sqrt(self):
        lo, hi = enclose(sqrt(2), 200)
        self.assertLessEqual(lo * lo, 2)
        self.assertGreaterEqual(hi * hi, 2)
        self.assertLess(hi - lo, Q(1, 10 ** 55))

    def test_atan_identities(self):
        # atan(1/2) + atan(1/3) = pi/4, and 4 atan(1/5) - atan(1/239) = pi/4
        for expr in (atan(Q(1, 2)) + atan(Q(1, 3)) - PI / 4,
                     4 * atan(Q(1, 5)) - atan(Q(1, 239)) - PI / 4,
                     atan(Q(7, 3)) + atan(Q(3, 7)) - PI / 2,
                     atan(-2) + atan(2),
                     acos(Q(3, 5)) + asin(Q(3, 5)) - PI / 2,
                     acos(Q(-1, 2)) - 2 * PI / 3,
                     acos(Q(1, 2)) - PI / 3,
                     6 * asin(Q(1, 2)) - PI):
            lo, hi = enclose(expr, 200)
            self.assertLessEqual(lo, 0)
            self.assertGreaterEqual(hi, 0)
            self.assertLess(hi - lo, Q(1, 10 ** 50))

    def test_width_shrinks(self):
        v = sqrt(3) * atan(Q(2, 7)) + PI * PI
        w = [enclose(v, b)[1] - enclose(v, b)[0] for b in (60, 120, 240)]
        self.assertTrue(w[0] > w[1] > w[2])
        a = enclose(v, 60)
        b = enclose(v, 240)
        self.assertLessEqual(a[0], b[0])
        self.assertGreaterEqual(a[1], b[1])

    def test_decimal(self):
        self.assertEqual(decimal(Q(1, 3), 5, False), "0.33333")
        self.assertEqual(decimal(Q(1, 3), 5, True), "0.33334")
        self.assertEqual(decimal(Q(-1, 3), 5, False), "-0.33334")
        self.assertEqual(decimal(Q(-1, 3), 5, True), "-0.33333")
        self.assertEqual(decimal(Q(125000), 3, True), "125000")
        self.assertEqual(decimal(Q(1, 8), 9, True), "0.125")
        self.assertEqual(decimal(Q(123456789), 4, False), "123400000")
        self.assertEqual(decimal(Q(123456789), 4, True), "123500000")
        self.assertEqual(dec(Q(-3, 8)), "-0.375")
        for fr in (Q(22, 7), Q(-5, 13), Q(10 ** 9 + 1, 3), Q(1, 10 ** 9 + 7)):
            self.assertLessEqual(Q(decimal(fr, 12, False)), fr)
            self.assertGreaterEqual(Q(decimal(fr, 12, True)), fr)

    def test_sign(self):
        self.assertEqual(sign(PI - 3), 1)
        self.assertEqual(sign(3 - PI), -1)
        self.assertEqual(sign(PI - PI), 0)


if __name__ == "__main__":
    unittest.main()
