"""The free-form families measured again from their recipes, by a second method.

Nothing here uses the closed forms' shortcuts (rational lengths, turning through 2 pi): the
curves are read from the recipe's own control points and measured by Gauss quadrature, and a
moved outline is built point by point along its normals. Volumes of the cuts are checked by
cadexact.verify against the reference solids.
"""
import math
import unittest
from fractions import Fraction as Q

from cadexact import families  # noqa: F401  (first: the corpus's order is the order families are registered in)
from cadexact import bezier as B
from cadexact import fam_freeform as F
from cadexact import judge
from cadexact import solid as S
from tests import independent as I

# the sweeps draw paths and no outline: tests/test_curved.py
SWEPT = ("freeform.sweep", "freeform.loop", "freeform.channel")
ITEMS = [i for i in judge.load_items().values() if i["subsystem"] == "freeform" and i["family"] not in SWEPT]
NODES = list(zip(*I.gauss_legendre(12)))


def _bezier(pts, t):
    """The point and the derivative of the curve on these control points."""
    q = pts
    while len(q) > 2:
        q = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in zip(q, q[1:])]
    d = ((q[1][0] - q[0][0]) * (len(pts) - 1), (q[1][1] - q[0][1]) * (len(pts) - 1))
    return (q[0][0] + (q[1][0] - q[0][0]) * t, q[0][1] + (q[1][1] - q[0][1]) * t), d


def pieces(profile):
    at, out = profile["start"], []
    for seg in profile["segments"]:
        pts = [at] + seg.get("control", []) + [seg["to"]]
        out.append([(float(Q(x)), float(Q(y))) for x, y in pts])
        at = seg["to"]
    return out


def samples(profile, cells=16):
    """(point, derivative, weight) along the outline."""
    for pts in pieces(profile):
        n = 1 if len(pts) == 2 else cells
        for k in range(n):
            for x, w in NODES:
                p, d = _bezier(pts, (k + x) / n)
                yield p, d, w / n


def measure(profile, d=0.0):
    """(area, length, integral of x over the area, integral of x along the outline) of the
    outline moved outward by d along its normals."""
    A = L = Mx = Lx = 0.0
    if d == 0:
        for (x, y), (u, v), w in samples(profile):
            s = math.hypot(u, v)
            A += w * (x * v - y * u) / 2
            Mx += w * x * x * v / 2
            L += w * s
            Lx += w * s * x
        return A, L, Mx, Lx
    ring = []
    for pts in pieces(profile):
        for k in range(1200):
            (x, y), (u, v) = _bezier(pts, k / 1200)
            s = math.hypot(u, v)
            ring.append((x + d * v / s, y - d * u / s))
    for (a, b), (c, e) in zip(ring, ring[1:] + ring[:1]):
        A += (a * e - b * c) / 2
        L += math.hypot(c - a, e - b)
    return A, L, None, None


def expected(it, key):
    return I.mid(it["expected"][key])


class Outlines(unittest.TestCase):
    def test_every_outline_closes_and_runs_counter_clockwise(self):
        seen = 0
        for it in ITEMS:
            for st in it["build"]:
                prof = st.get("profile")
                if prof and prof["kind"] == "outline":
                    seen += 1
                    self.assertEqual(prof["segments"][-1]["to"], prof["start"], it["id"])
                    self.assertGreater(measure(prof)[0], 0, it["id"])
        self.assertGreater(seen, len(ITEMS) - 1)

    def test_no_outline_meets_itself(self):
        for name in F.WORDS:
            ring = B.polyline(F.outline(name, Q(1)), 24)
            n = len(ring)
            for i in range(n):
                a, b = ring[i], ring[(i + 1) % n]
                for j in range(i + 2, n):
                    if (j + 1) % n == i:
                        continue
                    c, d = ring[j], ring[(j + 1) % n]

                    def side(p, q, r):
                        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
                    self.assertFalse(side(a, b, c) * side(a, b, d) <= 0 and side(c, d, a) * side(c, d, b) <= 0,
                                     "%s: sides %d and %d" % (name, i, j))

    def test_the_length_of_a_plain_cubic_is_not_claimed(self):
        # only curves whose speed is a polynomial have a rational length
        with self.assertRaises(ValueError):
            B.length(((Q(0), Q(0)), (Q(1), Q(2)), (Q(3), Q(3)), (Q(5), Q(0))))

    def test_smooth_outlines_have_no_corner(self):
        for name in F.SMOOTH:
            o = F.outline(name, Q(1))
            for a, b in zip(o, o[1:] + o[:1]):
                u = (a[-1][0] - a[-2][0], a[-1][1] - a[-2][1])
                v = (b[1][0] - b[0][0], b[1][1] - b[0][1])
                self.assertEqual(B.cross(u, v), 0, name)
                self.assertGreater(u[0] * v[0] + u[1] * v[1], 0, name)

    def test_least_radius(self):
        for name in F.SMOOTH:
            o = F.outline(name, Q(1))
            want = float(F._least_radius(o))
            got = math.inf
            for piece in o:
                pts = [(float(x), float(y)) for x, y in piece]
                h = 1e-4
                for k in range(1, 2000):
                    t = k / 2000
                    _, (u, v) = _bezier(pts, t)
                    (_, (u0, v0)), (_, (u1, v1)) = _bezier(pts, t - h), _bezier(pts, t + h)
                    turn = u * (v1 - v0) / (2 * h) - v * (u1 - u0) / (2 * h)
                    if turn > 0:
                        got = min(got, math.hypot(u, v) ** 3 / turn)
            self.assertAlmostEqual(got / want, 1, delta=2e-3, msg=name)


class Bodies(unittest.TestCase):
    def near(self, it, key, got, tol):
        want = expected(it, key)
        self.assertLess(abs(got - want), tol * want, "%s %s: %.10g, closed form %.10g" % (it["id"], key, got, want))

    def test_extrude(self):
        for it in ITEMS:
            if it["family"] == "freeform.extrude":
                st = it["build"][0]
                A, L, _, _ = measure(st["profile"])
                h = float(Q(st["d1"]) + Q(st["d2"]))
                self.near(it, "volume", A * h, 1e-9)
                self.near(it, "area", 2 * A + L * h, 1e-9)

    def test_revolve(self):
        for it in ITEMS:
            if it["family"] == "freeform.revolve":
                st = it["build"][0]
                A, _, Mx, _ = measure(st["profile"])
                turn = math.radians(float(Q(st["angle"])))
                # a side on the axis sweeps nothing, whatever its length: its x is 0
                Lx = measure(st["profile"])[3]
                self.near(it, "volume", turn * Mx, 1e-9)
                self.near(it, "area", turn * Lx + (0 if st["angle"] == "360" else 2 * A), 1e-9)

    def test_blend(self):
        n = 400
        for it in ITEMS:
            if it["family"] != "freeform.blend" or it["axes"]["scale"] != "1":
                continue
            case = it["params"]["case"]
            st = next(s for s in it["build"] if "profile" in s)
            last = it["build"][1 if case != "mouth" else 2]
            h = float(Q(st["d1"]) + Q(st["d2"]))
            r = float(Q(last.get("r") or last.get("t") or last["d1"]))
            A, L, _, _ = measure(st["profile"])
            if case == "shell":
                Ai, Li, _, _ = measure(st["profile"], -r)
                v, a = A * h - Ai * (h - r), 2 * A + L * h + Li * (h - r)
            else:
                # the worked rim in n thin steps along its section, from the wall to the top
                sign = 1 if case == "mouth" else -1
                steps = []
                for k in range(n + 1):
                    t = k / n
                    if case == "chamfer":
                        steps.append((r * t, r * (1 - t)))
                    else:
                        steps.append((r * (1 - math.cos(math.pi * t / 2)), r * (1 - math.sin(math.pi * t / 2))))
                rings = [measure(st["profile"], sign * d)[:2] for d, _ in steps[::20]]
                # a moved outline's area is a quadratic in the distance: through three of the rings
                xs = [steps[0][0], steps[200][0], steps[400][0]]
                fit = [[y[i] for y in (rings[0], rings[10], rings[20])] for i in (0, 1)]

                def ring(d, i):
                    out = 0.0
                    for j in range(3):
                        w = 1.0
                        for m in range(3):
                            if m != j:
                                w *= (d - xs[m]) / (xs[j] - xs[m])
                        out += w * fit[i][j]
                    return out
                for (d, _), (Ad, Ld) in zip(steps[::20], rings):
                    self.assertAlmostEqual(ring(d, 0) / Ad, 1, delta=1e-6)
                    self.assertAlmostEqual(ring(d, 1) / Ld, 1, delta=1e-6)
                body = skin = 0.0
                for (d0, e0), (d1, e1) in zip(steps, steps[1:]):
                    m = (d0 + d1) / 2
                    body += ring(m, 0) * (e0 - e1)
                    skin += ring(m, 1) * math.hypot(d1 - d0, e1 - e0)
                top = ring(r, 0)
                ends = 2 if case == "round_both" else 1
                if case == "mouth":
                    w = [float(Q(x)) for x in it["build"][0]["size"]]
                    block, sides = w[0] * w[1] * w[2], 2 * (w[0] * w[1] + w[1] * w[2] + w[2] * w[0])
                    v = block - A * (h - r) - body
                    a = sides - A - top + L * (h - r) + skin
                else:
                    v = A * (h - ends * r) + ends * body
                    a = (2 - ends) * A + ends * top + L * (h - ends * r) + ends * skin
            self.near(it, "volume", v, 3e-6)
            self.near(it, "area", a, 5e-6)

    def test_every_pick_is_on_an_edge_and_clear(self):
        for it in ITEMS:
            for st in it["build"]:
                if st["op"] not in ("fillet", "chamfer") or it["axes"] != {"scale": "1", "pose": "origin"}:
                    continue
                prof = next(s["profile"] for s in it["build"] if "profile" in s)
                curves = pieces(prof)
                for pick in st["edges"]:
                    x, y, _ = [float(Q(v)) for v in pick["point"]]
                    far = []
                    for pts in curves:
                        far.append(min(math.dist((x, y), _bezier(pts, k / 2000)[0]) for k in range(2001)))
                    far.sort()
                    self.assertLess(far[0], 1e-6, it["id"])
                    self.assertGreater(far[1], float(Q(pick["margin"])) * 0.999, it["id"])


class Solids(unittest.TestCase):
    def test_json_round_trip_and_the_cells(self):
        o = F.outline("oval", Q(1))
        for n in (S.prism(o, 5), S.rim(o, 5, "round", 2), S.rim(o, 5, "chamfer", 2), S.rim(o, 5, "flare", 2),
                  S.rim(o, 5, "inset", 2)):
            self.assertEqual(S.from_json(S.to_json(n)), n)
            self.assertTrue(S.contains(n, (11, 12, 1)))
            self.assertFalse(S.contains(n, (11, 12, 6)))
            self.assertFalse(S.contains(n, (60, 12, 1)))
        self.assertFalse(S.contains(S.rim(o, 5, "round", 2), (Q(11), Q(1, 100), Q(499, 100))))
        self.assertTrue(S.contains(S.rim(o, 5, "flare", 2), (Q(11), Q(-1, 100), Q(499, 100))))

    def test_leaving_far_pieces_out_changes_no_bracket(self):
        cuts = [S.cyl(1, 4, base=(3 * i, 3 * j, 0)) for i in range(4) for j in range(4)]
        n = S.diff(S.box((-2, -2, 0), (11, 11, 4)), S.union(*cuts))
        lo, hi = S.volume_bounds(n, 3000)
        want = Q(13 * 13 * 4) - 64 * Q(355, 113)
        self.assertTrue(lo <= want <= hi)
        cells = [((Q(-2), Q(-2), Q(0)), (Q(2), Q(2), Q(4))), ((Q(5), Q(5), Q(0)), (Q(6), Q(6), Q(1)))]
        for c in cells:
            self.assertEqual(S.classify(n, c), S.classify(S._narrow(n, c), c))
            self.assertLess(S._pieces(S._narrow(n, c)), S._pieces(n))


if __name__ == "__main__":
    unittest.main()
