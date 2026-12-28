"""The large parts measured again from their recipes, step by step, by a second reading that
shares nothing with cadexact/fam_part.py: what each step adds or takes away, in floats, and
that no two features meet, which is what makes the sum the answer.
"""
import math
import unittest
from fractions import Fraction as Q

from cadexact import judge
from cadexact.exact import parse
from cadexact.families import FAMILIES
from tests import independent as I
from tests.test_freeform import measure, pieces

ITEMS = [i for i in judge.load_items().values() if i["subsystem"] == "part"]


def num(v):
    return float(Q(v))


def disc(x, y, r):
    return {"box": (x - r, y - r, x + r, y + r), "disc": (x, y, r), "A": math.pi * r * r, "L": 2 * math.pi * r}


def rect(x0, y0, w, l):
    return {"box": (x0, y0, x0 + w, y0 + l), "A": w * l, "L": 2 * (w + l)}


def outline(prof):
    pts = [p for c in pieces(prof) for p in c]
    A, L, _, _ = measure(prof)
    return {"box": (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)),
            "A": A, "L": L}


def apart(a, b):
    """Whether two footprints keep clear of each other."""
    if "disc" in a and "disc" in b:
        (x, y, r), (u, v, s) = a["disc"], b["disc"]
        return math.hypot(x - u, y - v) > r + s
    p, q = a["box"], b["box"]
    return p[2] < q[0] or q[2] < p[0] or p[3] < q[1] or q[3] < p[1]


def within(a, b):
    """Whether footprint a lies strictly inside footprint b."""
    if "disc" in a and "disc" in b:
        (x, y, r), (u, v, s) = a["disc"], b["disc"]
        return math.hypot(x - u, y - v) + r < s
    p, q = a["box"], b["box"]
    return q[0] < p[0] and q[1] < p[1] and p[2] < q[2] and p[3] < q[3]


class Parts(unittest.TestCase):
    def total(self, it, v, a):
        for key, got in (("volume", v), ("area", a)):
            want = I.mid(it["expected"][key])
            self.assertLess(abs(got - want), 1e-9 * want, "%s %s: %.12g, closed form %.12g" % (it["id"], key, got, want))

    def clear(self, it, prints):
        for i, a in enumerate(prints):
            for b in prints[:i]:
                self.assertTrue(apart(a, b), "%s: %s meets %s" % (it["id"], a, b))

    def test_plates(self):
        for it in (i for i in ITEMS if i["family"] == "part.plate"):
            block, rounds, *steps = it["build"]
            a, b, t = map(num, block["size"])
            r = num(rounds["r"])
            self.assertEqual(len(rounds["edges"]), 4)
            lost = (4 - math.pi) * r * r
            v, s = (a * b - lost) * t, 2 * (a * b - lost) + (2 * (a + b) - 8 * r + 2 * math.pi * r) * t
            prints, tops = [], {}
            for st in steps:
                if st["op"] == "hole":
                    x, y, z = map(num, st["at"]["point"])
                    self.assertEqual(st["dir"], ["0", "0", "-1"])
                    d = num(st["d"]) / 2
                    if z != t:                          # in the top of a boss, and it stays in it
                        boss, top = tops[x, y]
                        self.assertEqual(z, top)
                        self.assertTrue(within(disc(x, y, d), boss))
                        self.assertLess(num(st["depth"]), top - t)
                        deep = num(st["depth"])
                        v, s = v - math.pi * d * d * deep, s + 2 * math.pi * d * deep
                        continue
                    deep = t if st["depth"] is None else num(st["depth"])
                    wide = d
                    v, s = v - math.pi * d * d * deep, s + 2 * math.pi * d * deep
                    if st["depth"] is None:
                        s -= 2 * math.pi * d * d
                    if st["kind"] == "counterbore":
                        wide, e = num(st["cb_d"]) / 2, num(st["cb_depth"])
                        v -= math.pi * (wide ** 2 - d ** 2) * e
                        s += 2 * math.pi * (wide - d) * e
                    elif st["kind"] == "countersink":
                        wide = num(st["cs_d"]) / 2
                        k = wide - d
                        self.assertLess(k, t)
                        v -= math.pi * k * (wide ** 2 + wide * d + d * d) / 3 - math.pi * d * d * k
                        s += math.pi * (wide + d) * math.hypot(k, k) - 2 * math.pi * d * k - math.pi * (wide ** 2 - d ** 2)
                    prints.append(disc(x, y, wide))
                    continue
                if st["op"] == "box":
                    x, y, z = map(num, st["min"])
                    w, l, h = map(num, st["size"])
                    f = rect(x, y, w, l)
                elif st["op"] == "cylinder":
                    x, y, z = map(num, st["base"])
                    f, h = disc(x, y, num(st["r"])), num(st["h"])
                    tops[x, y] = (f, z + h)
                else:
                    self.assertEqual(st["op"], "extrude")
                    f, h = outline(st["profile"]), num(st["d1"]) + num(st["d2"])
                    z = num(st["plane"]["point"][2]) - num(st["d2"])
                if st["mode"] == "join":
                    self.assertEqual(z, t)
                    v += f["A"] * h
                else:
                    self.assertAlmostEqual(z + h, t)
                    v -= f["A"] * h
                    if abs(h - t) < 1e-12:              # through
                        s -= 2 * f["A"]
                s += f["L"] * h
                prints.append(f)
            self.assertEqual(len(prints), int(it["params"]["cols"]) * int(it["params"]["rows"]))
            self.clear(it, prints)
            for f in prints:                            # inside the plate, clear of its rounded corners
                x0, y0, x1, y1 = f["box"]
                self.assertTrue(0 < x0 and 0 < y0 and x1 < a and y1 < b)
                for x, y, cx, cy in ((x0, y0, r, r), (x1, y0, a - r, r), (x0, y1, r, b - r), (x1, y1, a - r, b - r)):
                    if (x - cx) * (cx - a / 2) > 0 and (y - cy) * (cy - b / 2) > 0:
                        self.assertLess(math.hypot(x - cx, y - cy), r)
            self.total(it, v, s)

    def test_flanges(self):
        for it in (i for i in ITEMS if i["family"] == "part.flange"):
            plate, hub, rim, lip, groove, island, bore, *steps = it["build"]
            R, t, rh, hh, r0 = (num(plate["r"]), num(plate["h"]), num(hub["r"]), num(hub["h"]), num(bore["r"]))
            # the outline of half a section, turned about the axis: a ring at a time, by Pappus
            k, c = num(rim.get("r") or rim["d1"]), num(lip["d1"])
            g2, g1, dg = num(groove["r"]), num(island["r"]), num(groove["h"])
            self.assertTrue(r0 < g1 < g2 < rh < R)
            top = t + hh
            section = [(r0, 0.0), (g1, 0.0), (g1, dg), (g2, dg), (g2, 0.0), (R, 0.0), (R, t - k)]
            if rim["op"] == "fillet":
                m = 20000
                section += [(R - k + k * math.cos(math.pi * i / 2 / m), t - k + k * math.sin(math.pi * i / 2 / m))
                            for i in range(1, m + 1)]
            else:
                section.append((R - k, t))
            section += [(rh, t), (rh, top - c), (rh - c, top), (r0, top)]
            v = s = 0.0
            for (x, y), (u, w) in zip(section, section[1:] + section[:1]):
                v += math.pi * (w - y) * (x * x + x * u + u * u) / 3
                s += math.pi * (x + u) * math.hypot(u - x, w - y)
            rows = {}
            self.assertEqual(len(steps) % 2, 0)
            for cut, turn in zip(steps[::2], steps[1::2]):
                self.assertEqual((turn["op"], turn["feature"], turn["count"], turn["axis"]["point"]),
                                 ("pattern_circular", cut["name"], 4, ["0", "0", "0"]))
                x, y, z = map(num, cut["base"])
                rows.setdefault((x, y), []).append((num(cut["r"]), z, num(cut["h"])))
            prints = []
            for (x, y), cuts in rows.items():
                r, z, h = cuts[0]
                self.assertAlmostEqual(z + h, t)
                v -= 4 * math.pi * r * r * h
                s += 4 * (2 * math.pi * r * h - (2 * math.pi * r * r if z == 0 else 0))
                if len(cuts) == 2:
                    wide, z, h = cuts[1]
                    self.assertAlmostEqual(z + h, t)
                    self.assertGreater(z, 0)
                    v -= 4 * math.pi * (wide ** 2 - r * r) * h
                    s += 4 * 2 * math.pi * (wide - r) * h
                    r = wide
                self.assertTrue(rh < math.hypot(x, y) - r and math.hypot(x, y) + r < R - k)
                prints += [disc(x, y, r), disc(-y, x, r), disc(-x, -y, r), disc(y, -x, r)]
            self.clear(it, prints)
            want = I.mid(it["expected"]["volume"])
            self.assertLess(abs(v - want), 2e-9 * want, it["id"])
            want = I.mid(it["expected"]["area"])
            self.assertLess(abs(s - want), 2e-9 * want, it["id"])

    def test_housings(self):
        for it in (i for i in ITEMS if i["family"] == "part.housing"):
            block, rounds, shell, *steps = it["build"]
            a, b, c = map(num, block["size"])
            r, t = num(rounds["r"]), num(shell["t"])

            def slab(w, l, q):
                return w * l - (4 - math.pi) * q * q, 2 * (w + l) - (8 - 2 * math.pi) * q
            (A, L), (Ai, Li) = slab(a, b, r), slab(a - 2 * t, b - 2 * t, r - t)
            v, s = A * c - Ai * (c - t), 2 * A + L * c + Li * (c - t)
            floor, tops, vents, ports, feet = [], {}, [], [], []
            for st in steps:
                if st["op"] == "hole":
                    x, y, z = map(num, st["at"]["point"])
                    d = num(st["d"]) / 2
                    if st["depth"] is None:             # through a foot
                        foot, h = tops[x, y]
                        v, s = v - math.pi * d * d * h, s + 2 * math.pi * d * h - 2 * math.pi * d * d
                    else:
                        foot, top = tops[x, y]
                        h = num(st["depth"])
                        self.assertEqual(z, top)
                        self.assertLess(h, top - t)
                        v, s = v - math.pi * d * d * h, s + 2 * math.pi * d * h
                    self.assertTrue(within(disc(x, y, d), foot))
                elif st["op"] == "cylinder" and st["mode"] == "join":
                    x, y, z = map(num, st["base"])
                    f, h = disc(x, y, num(st["r"])), num(st["h"])
                    self.assertEqual(z, t)
                    v, s = v + f["A"] * h, s + f["L"] * h
                    tops[x, y] = (f, z + h)
                    floor.append(f)
                elif st["op"] == "cylinder":            # a port
                    x, y, z = map(num, st["base"])
                    q = num(st["r"])
                    self.assertEqual(st["axis"], "+x")
                    self.assertEqual(num(st["h"]), t)
                    self.assertIn(x, (0, a - t))
                    self.assertTrue(r <= y - q and y + q <= b - r and t < z - q and z + q < c)
                    v, s = v - math.pi * q * q * t, s + 2 * math.pi * q * t - 2 * math.pi * q * q
                    ports.append(disc(y + (0 if x == 0 else 10 * b), z, q))
                else:
                    x, y, z = map(num, st["min"])
                    w, l, h = map(num, st["size"])
                    if st["mode"] == "cut":             # a vent
                        self.assertEqual(l, t)
                        self.assertIn(y, (0, b - t))
                        self.assertTrue(r <= x and x + w <= a - r and t < z and z + h < c)
                        v, s = v - w * l * h, s + 2 * (w + h) * t - 2 * w * h
                        vents.append(rect(x + (0 if y == 0 else 10 * a), z, w, h))
                    elif z == t:                        # a rib
                        v, s = v + w * l * h, s + 2 * (w + l) * h
                        floor.append(rect(x, y, w, l))
                    else:                               # a foot, one side on a short wall
                        self.assertEqual(z, 0)
                        self.assertTrue(x + w == 0 or x == a)
                        self.assertTrue(r <= y and y + l <= b - r)
                        v, s = v + w * l * h, s + 2 * (w * l + l * h + h * w) - 2 * l * h
                        f = rect(x, y, w, l)
                        tops[x + w / 2, y + l / 2] = (f, h)
                        feet.append(f)
            for prints in (floor, vents, ports, feet):
                self.clear(it, prints)
            for f in floor:
                self.assertTrue(within(f, rect(t, t, a - 2 * t, b - 2 * t)))
                x0, y0, x1, y1 = f["box"]
                for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
                    cx, cy = min(max(x, r), a - r), min(max(y, r), b - r)
                    self.assertLessEqual(math.hypot(x - cx, y - cy), r - t)
            self.total(it, v, s)

    def test_sizes(self):
        names = {i["family"] for i in ITEMS}
        self.assertEqual(names, {"part.plate", "part.flange", "part.housing"})
        self.assertTrue(all(sum(i["family"] == n for i in ITEMS) == 20 for n in names))
        self.assertGreater(max(len(i["build"]) for i in ITEMS), 250)

    def test_a_ring_that_does_not_keep_clear_is_refused(self):
        make = {f["name"]: f["make"] for f in FAMILIES}["part.flange"]
        size = dict(R=parse("100"), t=parse("12"), rh=parse("40"), hh=parse("30"), r0=parse("25"), rim="2")
        for rings in ("95/4/5/h", "42/4/5/h", "70/12/5/h", "85/4/5/b 80/4/5/h"):
            with self.assertRaises(ValueError):
                make(rings=rings, **size)


if __name__ == "__main__":
    unittest.main()
