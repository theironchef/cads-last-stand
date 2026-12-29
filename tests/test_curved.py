"""Sweeps along free-form paths and turned free-form work, measured again from their recipes.

A swept skin is taken as a surface of two parameters, the point of the section and the point of
the path: its area is the integral of the length of the normal, and the volume inside it the flow
of a third of the position through it, both by Gauss's rule and with nothing said about the path's
length or how it bends. A turned part is added up along its profile."""
import math
import unittest
from fractions import Fraction as Q

from cadexact import judge
from tests import independent as I
from tests.test_freeform import _bezier, pieces

FAMILIES = ("freeform.sweep.", "freeform.loop.", "freeform.channel.", "freeform.dome.")
ITEMS = [i for i in judge.load_items().values() if i["id"].startswith(FAMILIES)]
NODES = I.gauss_legendre(24)


def num(v):
    return float(Q(v))


def path_nodes(path):
    """(weight, point, velocity, acceleration) along the path, 4 x 24 to a piece."""
    out = []
    for pts in pieces(path):
        n = len(pts) - 1
        for part in range(4):
            for x, w in zip(*NODES):
                t = (part + x) / 4
                p, v = _bezier(pts, t)
                if n > 1:
                    d1 = [(n * (b[0] - a[0]), n * (b[1] - a[1])) for a, b in zip(pts, pts[1:])]
                    _, a = _bezier(d1, t)
                else:
                    a = (0.0, 0.0)
                out.append((w / 4, p, v, a))
    return out


def side(nodes, curve):
    """(area, flow of the position over 3) of one side of the section carried along the path.
    curve(s) gives, for s in 0..1, how far left of the path and how high the point is, and the
    derivatives of both; it runs so that the outside is on its right seen along the path."""
    area = flow = 0.0
    for wt, (px, py), (vx, vy), (ax, ay) in nodes:
        g = math.hypot(vx, vy)
        nx, ny = -vy / g, vx / g
        gd = (vx * ax + vy * ay) / g
        nxd, nyd = -ay / g + vy * gd / g ** 2, ax / g - vx * gd / g ** 2
        for s, ws in zip(*NODES):
            k, z, kd, zd = curve(s)
            x, y = px + k * nx, py + k * ny
            tx, ty = vx + k * nxd, vy + k * nyd                 # along the path
            ux, uy = kd * nx, kd * ny                           # along the section
            cx, cy, cz = uy * 0 - zd * ty, zd * tx - ux * 0, ux * ty - uy * tx      # u x t
            area += wt * ws * math.sqrt(cx * cx + cy * cy + cz * cz)
            flow += wt * ws * (x * cx + y * cy + z * cz) / 3
    return area, flow


def arc(r, a0, a1):
    def f(s):
        a = a0 + (a1 - a0) * s
        return r * math.cos(a), r * math.sin(a), -r * math.sin(a) * (a1 - a0), r * math.cos(a) * (a1 - a0)
    return f


def straight(p, q):
    return lambda s: (p[0] + (q[0] - p[0]) * s, p[1] + (q[1] - p[1]) * s, q[0] - p[0], q[1] - p[1])


def tube(path, section, half=None):
    """(volume, area without the flat side, area of the flat side, area of one end) of the
    section, or of its "low" or "high" half, carried along the path."""
    if section["kind"] == "ring":
        i = dict(kind="disc", r=str(Q(section["r"]) - Q(section["t"])))
        a, b = tube(path, dict(section, kind="disc")), tube(path, i)
        return a[0] - b[0], a[1] + b[1], 0.0, a[3] - b[3]
    nodes, flat = path_nodes(path), None
    if section["kind"] == "disc":
        r = num(section["r"])
        lo, hi = {None: (0, 2), "high": (0, 1), "low": (1, 2)}[half]
        curves = [arc(r, math.pi * (lo + j * (hi - lo) / 4), math.pi * (lo + (j + 1) * (hi - lo) / 4)) for j in range(4)]
        end = math.pi * r * r * (hi - lo) / 2
        ends = (-r, 0.0), (r, 0.0)
    else:
        w, h = num(section["w"]) / 2, num(section["h"]) / 2
        z0, z1 = (0.0 if half == "high" else -h), (0.0 if half == "low" else h)
        c = [(w, z0), (w, z1), (-w, z1), (-w, z0)]
        if half == "low":
            c = [(-w, z1), (-w, z0), (w, z0), (w, z1)]
        curves = [straight(p, q) for p, q in zip(c, c[1:])] + ([straight(c[3], c[0])] if half is None else [])
        end = 2 * w * (z1 - z0)
        ends = (-w, 0.0), (w, 0.0)
    got = [side(nodes, c) for c in curves]
    volume, area = sum(g[1] for g in got), sum(g[0] for g in got)
    if half:
        flat = side(nodes, straight(*(ends if half == "high" else ends[::-1])))
        volume += flat[1]
    # the flow through the ends: they stand square to the path, at its two ends
    for (_, p, v, _), sign in ((first(path), -1), (last(path), 1)):
        volume += sign * end * (p[0] * v[0] + p[1] * v[1]) / math.hypot(*v) / 3
    return volume, area, flat[0] if flat else 0.0, end


def first(path):
    pts = pieces(path)[0]
    return (0, *_bezier(pts, 0.0), None)


def last(path):
    pts = pieces(path)[-1]
    return (0, *_bezier(pts, 1.0), None)


def closed(path):
    return path["start"] == path["segments"][-1]["to"]


def clipped(path, a, b):
    """The path without the straight runs that lie outside the box 0..a x 0..b."""
    segs, at = list(path["segments"]), path["start"]
    out = lambda p: not (0 <= num(p[0]) <= a and 0 <= num(p[1]) <= b)              # noqa: E731
    if out(at):
        assert segs[0]["kind"] == "line"
        at = segs.pop(0)["to"]
    if out(segs[-1]["to"]):
        assert segs[-1]["kind"] == "line"
        segs.pop()
    return dict(path, start=at, segments=segs), len(segs) < len(path["segments"])


class Curve:
    """A turned profile's one curve, from its widest point on the base to its far end: its
    distance from the axis falls all the way."""
    def __init__(self, profile):
        (self.pts,) = [p for p in pieces(profile) if len(p) > 2]
        if abs(self.pts[0][1]) > abs(self.pts[-1][1]):
            self.pts = self.pts[::-1]

    def at(self, t):
        return _bezier(self.pts, t)[0]

    def where(self, test):
        lo, hi = 0.0, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if test(*self.at(mid)) else (lo, mid)
        return lo

    def turned(self, end=1.0):
        """(volume between the curve's start and `end` and the axis, skin there)."""
        v = a = 0.0
        for part in range(4):
            for x, w in zip(*NODES):
                (r, _), (dr, dy) = _bezier(self.pts, end * (part + x) / 4)
                v += w * end / 4 * math.pi * r * r * abs(dy)
                a += w * end / 4 * 2 * math.pi * r * math.hypot(dr, dy)
        return v, a


class Curved(unittest.TestCase):
    def check(self, it, v, a):
        for key, got in (("volume", v), ("area", a)):
            want = float(I.mid(it["expected"][key]))
            self.assertLess(abs(got - want), 1e-9 * abs(want), "%s %s: %.12g, closed form %.12g" % (it["id"], key, got, want))

    def plain(self, prefix):
        """The family's items, their steps without a last move, and how high they start: sketches
        carry their own planes, so a part drawn far away differs here only in its heights."""
        for it in ITEMS:
            if it["id"].startswith(prefix):
                steps = [s for s in it["build"] if s["op"] != "move"]
                at = steps[0]["min"] if "min" in steps[0] else (steps[0].get("path") or steps[0])["plane"]["point"]
                yield it, steps, Q(at[2])

    def test_sweeps_and_loops(self):
        for it, (st,), _ in [*self.plain("freeform.sweep."), *self.plain("freeform.loop.")]:
            v, a, _, end = tube(st["path"], st["section"])
            self.assertEqual(closed(st["path"]), it["family"] == "freeform.loop")
            self.check(it, v, a + (0 if closed(st["path"]) else 2 * end))

    def test_channels(self):
        seen = set()
        for it, (blk, st), up in self.plain("freeform.channel."):
            a, b, c = map(num, blk["size"])
            z, join = float(Q(st["path"]["plane"]["point"][2]) - up), st["mode"] == "join"
            path, through = clipped(st["path"], a, b)
            buried = z < c
            v, skin, flat, end = tube(path, st["section"], None if buried else "high" if join else "low")
            ends = 0 if closed(path) else -2 * end if through else 2 * end
            seen.add((buried, join, through, closed(path)))
            self.check(it, a * b * c + (v if join else -v), 2 * (a * b + b * c + c * a) + skin - flat + ends)
        self.assertEqual(len(seen), 6)

    def test_turned_work(self):
        seen = set()
        for it, steps, up in self.plain("freeform.dome."):
            kinds = tuple((s["op"], s.get("mode")) for s in steps)
            seen.add((kinds, len(steps[1].get("profile", {}).get("segments", ())) if len(steps) > 1 else 0))
            turned = [s for s in steps if s["op"] == "revolve"]
            cv = Curve(turned[0]["profile"])
            R = cv.at(0)[0]
            V, skin = cv.turned()
            if steps[0]["op"] == "box":
                a, b, c = map(num, steps[0]["size"])
                v, area = a * b * c, 2 * (a * b + b * c + c * a)
                tip = cv.at(1)[0]
                if tip > 1e-9:                                  # right through, open at both ends
                    self.check(it, v - V, area + skin - math.pi * (R * R + tip * tip))
                elif len(turned) == 2:
                    self.assertEqual(turned[0]["profile"], turned[1]["profile"])
                    self.check(it, v, area)
                else:
                    sign = 1 if turned[0]["mode"] == "join" else -1
                    v, area = v + sign * len(turned) * V, area + len(turned) * (skin - math.pi * R * R)
                    if steps[-1]["op"] == "cylinder":
                        r = num(steps[-1]["r"])
                        t = cv.where(lambda x, y: x > r)
                        z = abs(cv.at(t)[1])
                        low, lskin = cv.turned(t)
                        # what the hole takes: a cylinder through the block, and the dome's top
                        # or less the part the bowl had taken
                        wall = c + sign * z
                        v -= math.pi * r * r * wall + sign * (V - low)
                        area += lskin - skin + 2 * math.pi * r * wall - math.pi * r * r
                    self.check(it, v, area)
                continue
            base, last_step = math.pi * R * R, steps[1]
            if last_step["op"] == "mirror":
                self.check(it, 2 * V, 2 * skin)
            elif last_step["op"] == "revolve":
                v2, skin2 = Curve(last_step["profile"]).turned()
                r2 = Curve(last_step["profile"]).at(0)[0]
                self.check(it, V - v2, skin + skin2 + base - math.pi * r2 * r2)
            elif last_step["op"] == "cylinder":
                r = num(last_step["r"])
                t = cv.where(lambda x, y: x > r)
                low, lskin = cv.turned(t)
                z = cv.at(t)[1]
                self.check(it, low - math.pi * r * r * z, lskin + base - math.pi * r * r + 2 * math.pi * r * z)
            else:
                z = float(Q(last_step["min"][2]) - up)
                t = cv.where(lambda x, y: y < z)
                low, lskin = cv.turned(t)
                self.check(it, low, lskin + base + math.pi * cv.at(t)[0] ** 2)
        self.assertGreaterEqual(len(seen), 11)

    def test_no_path_comes_back_to_itself(self):
        """Two points of a path nearer each other than the section is wide lie close along it too."""
        for it in ITEMS:
            st = it["build"][-1] if it["build"][-1]["op"] != "move" else it["build"][-2]
            if st["op"] != "sweep":
                continue
            sec = st["section"]
            wide = 2 * num(sec["r"]) if "r" in sec else num(sec["w"])
            pts, s, at = [], 0.0, None
            for piece in pieces(st["path"]):
                for k in range(40):
                    p = _bezier(piece, k / 40)[0]
                    s += math.dist(p, at) if at else 0.0
                    pts.append((s, p))
                    at = p
            whole = s + math.dist(at, pts[0][1]) if closed(st["path"]) else math.inf
            for i, (s0, p) in enumerate(pts):
                for s1, q in pts[i + 1:]:
                    if math.dist(p, q) < wide:
                        self.assertLess(min(s1 - s0, whole - s1 + s0), math.pi / 2 * wide * 1.01, it["id"])


if __name__ == "__main__":
    unittest.main()
