"""The folded sheets of cadexact/fam_bent.py walked again from their recipes, in floats.

The walk keeps the middle of each sheet, not its faces: every flat and every bend is t thick
about it, so the volume is t times the width times its length, and the flat pattern takes the line
at K t from the inside of each bend. It also finds where every edge must be, so an edge picked
on the wrong face or off the part shows.
"""
import math
import unittest
from fractions import Fraction as Q

from cadexact import judge
from tests import independent as I
from tests.test_text import inside

FAMILIES = ("sheet.bends", "sheet.tray", "sheet.bracket")
ITEMS = [i for i in judge.load_items().values() if i["family"] in FAMILIES]


def num(v):
    return float(Q(v))


def shoelace(pts):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) / 2


class Walk:
    def __init__(self, build):
        base = build[0]
        self.t, self.R, self.K = num(base["t"]), num(base["R"]), num(base["k"])
        self.pts = [tuple(map(num, p)) for p in base["profile"]["points"]]
        t = self.t
        # every free edge: (its middle on the lower face, its half width, the way across, out, up, room behind it)
        self.edges = []
        for a, b in zip(self.pts, self.pts[1:] + self.pts[:1]):
            w = math.dist(a, b)
            along = ((b[0] - a[0]) / w, (b[1] - a[1]) / w, 0.0)
            self.edges.append([((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0.0), w / 2, along, (along[1], -along[0], 0.0), (0.0, 0.0, 1.0), None])
        self.mid = shoelace(self.pts)                       # the middle sheet's area
        self.flat = self.mid
        self.rim = sum(math.dist(a, b) for a, b in zip(self.pts, self.pts[1:] + self.pts[:1])) * t
        self.both = 2 * self.mid                            # the two faces
        self.r2 = self.r1 = 0.0
        self.volumes = [self.mid * t]
        self.places = []
        self.short = False

    def flange(self, st):
        p = tuple(map(num, st["edge"]["point"]))
        hits = []
        for e in self.edges:
            m, half, along, out, up, _ = e
            for upper in (False, True):
                q = tuple(a + (self.t * u if upper else 0) for a, u in zip(m, up))
                d = tuple(a - b for a, b in zip(p, q))
                x = sum(a * b for a, b in zip(d, along))
                if abs(x) < half and math.sqrt(max(sum(a * a for a in d) - x * x, 0)) < 1e-9:
                    hits.append((e, upper, q))
        assert len(hits) == 1, "the pick is on %d edges" % len(hits)
        e, upper, _ = hits[0]
        assert st["side"] == ("upper" if upper else "lower")
        m, half, along, out, up, before = e
        a = 2 * math.atan(num(st["tan_half"]))
        back, H, w = (self.R + self.t) * math.tan(a / 2), num(st["H"]), 2 * half
        sgn = 1 if upper else -1
        out2 = tuple(math.cos(a) * o + sgn * math.sin(a) * u for o, u in zip(out, up))
        up2 = tuple(math.cos(a) * u - sgn * math.sin(a) * o for o, u in zip(out, up))
        # the sharp is on the edge of the face away from the bend
        sharp = m if upper else tuple(a + self.t * u for a, u in zip(m, up))
        low = sharp if upper else tuple(a - self.t * u for a, u in zip(sharp, up2))
        rest = H - back
        if rest <= 0 or (before is not None and before[0] - back <= 0):
            self.short = True
        if before is not None:
            before[0] -= back
        room = [rest]
        self.edges.remove(e)
        self.edges.append([tuple(a + H * o for a, o in zip(low, out2)), half, along, out2, up2, room])
        self.places.append((low, along, out2, up2, half, back, room))
        self.mid += w * (H - 2 * back + a * (self.R + self.t / 2))
        self.flat += w * (H - 2 * back + a * (self.R + self.K * self.t))
        self.both += w * (2 * (H - 2 * back) + a * (2 * self.R + self.t))
        self.rim += 2 * self.t * (H - 2 * back + a * (self.R + self.t / 2))
        self.volumes.append(self.mid * self.t)

    def hole(self, st):
        r, h = num(st["r"]), num(st["h"])
        k = "xyz".index(st["axis"][1])
        c = [num(v) for v in st["base"]]
        c[k] += h / 2                                       # the middle of the tool is the middle of the sheet
        flats = 0
        poly = self.pts
        if k == 2 and abs(c[2] - self.t / 2) < 1e-9:
            near = min(self._off(c, a, b) for a, b in zip(poly, poly[1:] + poly[:1]))
            flats += near > r and inside(c, poly)
        for low, along, out, up, half, back, room in self.places:
            d = [a - b for a, b in zip(c, low)]
            x, y, z = (sum(a * b for a, b in zip(d, v)) for v in (along, out, up))
            if abs(z - self.t / 2) < 1e-9 and abs(x) + r < half and back < y - r and y + r < back + room[0] and abs(up[k]) > 1 - 1e-12:
                flats += 1
        assert flats == 1, "the hole is in %d flats" % flats
        self.mid -= math.pi * r * r
        self.flat -= math.pi * r * r
        self.both -= 2 * math.pi * r * r
        self.rim += 2 * math.pi * r * self.t
        self.volumes.append(self.mid * self.t)

    @staticmethod
    def _off(p, a, b):
        w = math.dist(a, b)
        s = max(0.0, min(1.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / w / w))
        return math.dist(p[:2], (a[0] + s * (b[0] - a[0]), a[1] + s * (b[1] - a[1])))


class Bent(unittest.TestCase):
    def test_all(self):
        bends = {}
        for it in ITEMS:
            with self.subTest(it["id"]):
                w = Walk(it["build"])
                holes = []
                for st in it["build"][1:]:
                    if st["op"] == "sheet_flange":
                        w.flange(st)
                    elif st["op"] == "cylinder":
                        w.hole(st)
                        holes.append(([num(v) for v in st["base"]], st["axis"], num(st["r"])))
                    else:
                        self.assertEqual((st["op"], st["what"]), ("measure", ["flat_area"]))
                for i, (p, a, r) in enumerate(holes):
                    for q, b, s in holes[:i]:
                        self.assertTrue(a != b or math.dist(p, q) > r + s)
                n = len(w.places)
                bends[it["family"]] = max(n, bends.get(it["family"], 0))
                if it["class"] == "invalid":
                    self.assertTrue(w.short)
                    continue
                self.assertFalse(w.short)
                for got, want in zip(w.volumes, it["stages"]):
                    self.assertLess(abs(got - I.mid(want)), 1e-9 * got)
                self.assertEqual(len(w.volumes), len(it["stages"]))
                e = it["expected"]
                for got, want in ((w.volumes[-1], e["volume"]), (w.both + w.rim, e["area"]), (w.flat, e["measures"]["flat_area"])):
                    self.assertLess(abs(got - I.mid(want)), 1e-9 * got)
        self.assertEqual(bends, {"sheet.bends": 8, "sheet.tray": 12, "sheet.bracket": 8})


if __name__ == "__main__":
    unittest.main()
