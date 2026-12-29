"""The designs with rounds of several sizes measured again from their recipes: slices square
to Z. A slice through a round is the same rounded rectangle (or disc) moved in or out by what
the round's quarter circle leaves at that height, so the volume and the area are integrals of
one variable, taken here in floats by Gauss's rule from the radii the recipe asks for."""
import math
import unittest

from fractions import Fraction as Q

from cadexact import judge
from tests import independent as I

ITEMS = [i for i in judge.load_items().values() if i["family"].startswith("blend.mixed_")]
NODES = I.gauss_legendre(40)


def num(v):
    return float(Q(v))


def at_origin(it):
    """The steps with an item's far placement taken off and its last turn left out."""
    off = [0.0, 0.0, 0.0]
    first = it["build"][0]
    if it["axes"]["pose"] == "far":
        p = first.get("min") or first["base"]
        off = [num(x) for x in p]
    return [s for s in it["build"] if s["op"] != "move"], off


def slices(section, k, out):
    """(volume, area) of a round k high. section(e) gives the slice's area and perimeter with
    its wall moved out by e; the round leaves the wall at one end and runs out (out = 1) or in
    (-1) by k at the other."""
    v = a = 0.0
    for x, w in zip(*NODES):
        f = math.pi / 2 * x                          # the angle along the quarter circle
        e, dz, ds = out * k * (1 - math.cos(f)), k * math.cos(f), k
        A, L = section(e)
        v += w * math.pi / 2 * A * dz
        a += w * math.pi / 2 * L * ds
    return v, a


def rounded(w, l, rs):
    def section(e):
        W, H = w + 2 * e, l + 2 * e
        RS = [r + e for r in rs]
        return (W * H - (1 - math.pi / 4) * sum(r * r for r in RS),
                2 * (W + H) - (2 - math.pi / 2) * sum(RS))
    return section


def disc(R):
    return lambda e: (math.pi * (R + e) ** 2, 2 * math.pi * (R + e))


def corner_radii(posts, lo, hi, off):
    """The radius each vertical edge was given, counter-clockwise from the lowest corner."""
    want = [(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])]
    got = {}
    for st in posts:
        for e in st["edges"]:
            x, y = (num(c) - o for c, o in zip(e["point"][:2], off))
            i = min(range(4), key=lambda j: math.dist(want[j], (x, y)))
            assert math.dist(want[i], (x, y)) < 1e-9 * max(hi) and i not in got
            got[i] = num(st["r"])
    return [got[i] for i in range(4)]


class Mixed(unittest.TestCase):
    def check(self, it, v, a):
        for key, got in (("volume", v), ("area", a)):
            want = float(I.mid(it["expected"][key]))
            self.assertLess(abs(got - want), 2e-10 * want, "%s %s: slices %.13g, closed form %.13g" % (it["id"], key, got, want))

    def box(self, st, off):
        lo = [num(x) - o for x, o in zip(st["min"], off)]
        size = [num(x) for x in st["size"]]
        return lo, [p + s for p, s in zip(lo, size)], size

    def test_blocks(self):
        seen = 0
        for it in ITEMS:
            if it["family"] not in ("blend.mixed_edges", "blend.mixed_block"):
                continue
            (blk, *steps), off = at_origin(it)
            lo, hi, (w, l, h) = self.box(blk, off)
            loops = [s for s in steps if len(s["edges"]) == 8]
            rs = corner_radii([s for s in steps if len(s["edges"]) < 8], lo, hi, off)
            sec = rounded(w, l, rs)
            v, a, tall = 0.0, 0.0, h
            ends = {True: 0.0, False: 0.0}
            for st in loops:
                zs = {round(num(e["point"][2]) - off[2], 9) for e in st["edges"]}
                self.assertEqual(len(zs), 1)
                k = num(st["r"])
                ends[zs.pop() > h / 2] = k
                dv, da = slices(sec, k, -1)
                v, a, tall = v + dv, a + da, tall - k
            for k in ends.values():
                a += sec(-k)[0]
            self.assertEqual(sum(1 for k in ends.values() if k), len(loops))
            self.check(it, v + sec(0)[0] * tall, a + sec(0)[1] * tall)
            seen += 1
        self.assertGreaterEqual(seen, 66)

    def test_pockets_and_pads(self):
        seen = 0
        for it in ITEMS:
            if it["family"] not in ("blend.mixed_pocket", "blend.mixed_pad"):
                continue
            (blk, feat, *steps), off = at_origin(it)
            _, _, (A, B, C) = self.box(blk, off)
            lo, hi, (w, l, h) = self.box(feat, off)
            pocket = feat["mode"] == "cut"
            *posts, foot, rim = steps
            rs = corner_radii(posts, lo, hi, off)
            sec, kf, kr = rounded(w, l, rs), num(foot["r"]), num(rim["r"])
            # the foot is where the feature starts from: a pocket's floor, a pad's foot
            zf = lo[2]
            self.assertTrue(all(abs(num(e["point"][2]) - off[2] - zf) < 1e-9 * C for e in foot["edges"]))
            self.assertTrue(all(abs(num(e["point"][2]) - off[2] - hi[2]) < 1e-9 * C for e in rim["edges"]))
            f, r = (-1, 1) if pocket else (1, -1)       # which way each round moves the wall
            vf, af = slices(sec, kf, f)
            vr, ar = slices(sec, kr, r)
            v = vf + vr + sec(0)[0] * (h - kf - kr)
            a = af + ar + sec(0)[1] * (h - kf - kr)
            skin = 2 * (A * B + B * C + C * A)
            if pocket:
                self.check(it, A * B * C - v, skin + a + sec(-kf)[0] - sec(kr)[0])
            else:
                self.check(it, A * B * C + v, skin + a + sec(-kr)[0] - sec(kf)[0])
            seen += 1
        self.assertGreaterEqual(seen, 60)

    def test_shafts(self):
        seen = 0
        for it in ITEMS:
            if it["family"] != "blend.mixed_shaft":
                continue
            steps, off = at_origin(it)
            cyls, rounds = steps[:3], steps[3:]
            R, h = [num(s["r"]) for s in cyls], [num(s["h"]) for s in cyls]
            z = [0.0, h[0], h[0] + h[1], sum(h)]
            foot, rim = [0.0] * 3, [0.0] * 3
            for st in rounds:
                (e,) = st["edges"]
                x, y, u = (num(c) - o for c, o in zip(e["point"], off))
                i = min(range(3), key=lambda j: abs(math.hypot(x, y) - R[j]))
                self.assertLess(abs(math.hypot(x, y) - R[i]), 1e-9 * R[0])
                (rim if abs(u - z[i + 1]) < 1e-9 * z[3] else foot)[i] = num(st["r"])
            self.assertEqual(sum(1 for k in foot + rim if k), 5)
            v, a = 0.0, disc(R[0])(0)[0]
            for i in range(3):
                sec = disc(R[i])
                v += sec(0)[0] * (h[i] - foot[i] - rim[i])
                a += sec(0)[1] * (h[i] - foot[i] - rim[i])
                for k, way in ((foot[i], 1), (rim[i], -1)):
                    if k:
                        dv, da = slices(sec, k, way)
                        v, a = v + dv, a + da
                a += sec(-rim[i])[0] - (disc(R[i + 1])(foot[i + 1])[0] if i < 2 else 0.0)
            self.check(it, v, a)
            seen += 1
        self.assertGreaterEqual(seen, 30)


if __name__ == "__main__":
    unittest.main()
