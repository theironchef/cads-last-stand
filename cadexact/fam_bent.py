"""Sheet metal with several bends: strips folded over and over, trays, and brackets with holes.

About one part in seventy of a large set of real assemblies is a bent sheet, typically with
two to eight bends. Each part here is a flat base and one or more chains of flanges, each
flange bent from the far edge of the one before, towards either face of the sheet.

As in cadexact/fam_sheet.py, a flange's outer virtual sharp lies on the edge it is bent from,
and its height H runs from that sharp to its far edge along its outer face. A flat between
two bends is then shorter than its H by the setback (R + t) tan(a / 2) of each, whichever way
either turns, and every bend is a sector of a ring of radii R and R + t:

    volume    = t F + sum over the bends of w a ((R + t)^2 - R^2) / 2
    flat area =   F + sum over the bends of w a (R + K t)
    skin      = 2 F + sum of w a (2 R + t) + the cut edges

with F the area of the flats that are left. A hole of radius r through a flat takes pi r^2 t,
pi r^2 and 2 pi r^2 - 2 pi r t. The bends turn through 90 degrees and through angles with
exact decimal sines, so every edge to pick has exact decimal coordinates. No two flanges
touch, no bend ends inside the sheet, and the corners of a tray are notched deeper than its
bends reach, so no program has a relief to cut. A flat shorter than its setbacks has no
solid: it must be refused. One placement and one size per design.
"""
import math
from fractions import Fraction as Q

from . import solid as S
from .exact import PI, q
from .fam_base import family, fmt
from .fam_sheet import _angle
from .item import Core, D, P, pick, TAU

SUB = "sheet"
LABEL = "modeler"
ONE = {"_scales": ["1"], "_poses": ["origin"], "_since": "0.11.0"}
# the base's edges: (the way out, the edge's own direction)
EDGES = {"N": ((0, 1, 0), "y = %s"), "S": ((0, -1, 0), "y = 0"), "E": ((1, 0, 0), "x = %s"), "W": ((-1, 0, 0), "x = 0")}
CORNERS = ("SW", "SE", "NE", "NW")


def _v(a, *more):
    """a + k1 b1 + k2 b2 ..."""
    out = tuple(Q(x) for x in a)
    for k, b in more:
        out = tuple(x + k * y for x, y in zip(out, b))
    return out


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _frame(x, y, z):
    """The rotation that takes the axes to these three."""
    return tuple(tuple(Q(a[i]) for a in (x, y, z)) for i in range(3))


class Sheet:
    """A folded part under construction."""

    def __init__(self, A, B, t, R, K, notch=None):
        self.A, self.B, self.t, self.R, self.K = (Q(x) for x in (A, B, t, R, K))
        self.notch = {c: (Q(n[0]), Q(n[1])) for c, n in (notch or {}).items()}
        n = lambda c: self.notch.get(c, (Q(0), Q(0)))                     # noqa: E731
        a, b = self.A, self.B
        # each edge between its notches: (its middle, its width, how deep the arm behind it is)
        spans = {"S": (n("SW")[0], a - n("SE")[0]), "N": (n("NW")[0], a - n("NE")[0]),
                 "W": (n("SW")[1], b - n("NW")[1]), "E": (n("SE")[1], b - n("NE")[1])}
        self.edge = {}
        for e, (lo, hi) in spans.items():
            m = (lo + hi) / 2
            at = {"S": (m, 0, 0), "N": (m, b, 0), "W": (0, m, 0), "E": (a, m, 0)}[e]
            self.edge[e] = (_v(at), hi - lo)
        pts = []
        for c, (x, y) in zip(CORNERS, ((0, 0), (a, 0), (a, b), (0, b))):
            if c not in self.notch:
                pts.append((x, y))
                continue
            nx, ny = self.notch[c]
            ix, iy = (nx if x == 0 else a - nx), (ny if y == 0 else b - ny)
            three = [(x, iy), (ix, iy), (ix, y)]
            pts += three if c in ("SW", "NE") else three[::-1]
        self.outline = [(Q(x), Q(y)) for x, y in pts]
        self.build = [{"op": "sheet_base", "name": "A",
                       "plane": {"point": P(0, 0, 0), "x": P(1, 0, 0), "normal": P(0, 0, 1)},
                       "profile": {"kind": "polygon", "points": [P(*p) for p in self.outline]},
                       "t": D(self.t), "R": D(self.R), "k": D(self.K)}]
        self.F = a * b - sum(x * y for x, y in self.notch.values())        # the flats' area, one side
        self.rim = 2 * (a + b)                                             # the length of the cut edges on flats
        self.bent = q(0)                                                   # sum of w a over the bends
        self.ends = q(0)                                                   # sum of a: the bends' own cut edges
        self.cuts, self.trim, self.solids = [], [], []
        self.holes = q(0), q(0)                                            # sum of r^2, sum of r
        self.volumes = [self.volume()]
        self.flats = {}
        self.turns = []

    def ring(self):
        return (self.R + self.t) ** 2 - self.R ** 2

    def volume(self):
        return self.t * self.F + self.bent * self.ring() / 2 - PI * self.holes[0] * self.t

    def flat_area(self):
        return self.F + self.bent * (self.R + self.K * self.t) - PI * self.holes[0]

    def area(self):
        r2, r1 = self.holes
        return (2 * self.F + self.bent * (2 * self.R + self.t) + self.rim * self.t + self.ends * self.ring()
                - 2 * PI * r2 + 2 * PI * r1 * self.t)

    def chain(self, e, flanges):
        """Flanges one after another from the base's edge e; each (which way, tan(a/2), H)."""
        at, w = self.edge[e]
        d, n = _v(EDGES[e][0]), _v((0, 0, 1))                              # the way out, the face up
        x = _cross(d, n)                                                   # across the sheet
        before, prev, room = None, Q(0), None                              # the flat behind this bend
        for k, (way, th, H) in enumerate(flanges):
            th, H = Q(th), Q(H)
            c, s, a, said = _angle(th)
            back = (self.R + self.t) * th
            up = 1 if way == "+" else -1
            top = _v(at, (self.t, n))
            inner, outer = (top, at) if up > 0 else (at, top)              # the edges on the inside and the outside
            self.build.append({"op": "sheet_flange", "body": "A", "edge": pick(inner, min(self.t, w / 2)),
                               "side": "upper" if up > 0 else "lower", "tan_half": D(th), "H": D(H)})
            if before is None:
                self.trim.append((outer, d, back, w))
                reach = self.A if d[0] else self.B
                deep = min([reach] + [v[0 if d[0] else 1] for cn, v in self.notch.items() if e in cn])
                if self.notch and deep < back:
                    raise ValueError("the bend reaches past the notch")
            else:
                before[3] -= back
            # the bend: its axis on the inner side, square to the flat where the flat ends
            start = _v(outer, (-back, d))
            axis = _v(start, (up * (self.R + self.t), n))
            d2, n2 = _v((0, 0, 0), (c, d), (up * s, n)), _v((0, 0, 0), (c, n), (-up * s, d))
            M = _frame(x, _cross(n, x), n)
            tube = S.diff(S.cyl(self.R + self.t, w, base=(-w / 2, 0, 0), axis="+x"),
                          S.cyl(self.R, w, base=(-w / 2, 0, 0), axis="+x"))
            self.solids.append(S.inter(S.place(tube, axis, M), S.half(tuple(-v for v in d), -_dot(d, axis)),
                                       S.half(d2, _dot(d2, axis))))
            self.turns.append((axis, d, d2))
            base = outer if up > 0 else _v(outer, (-self.t, n2))           # the lower face's edge, at the sharp
            before = [base, d2, n2, H - back, back, w, x]
            self.flats[e, k] = before
            self.F += (H - 2 * back) * w
            self.rim += 2 * (H - 2 * back)
            self.bent += a * w
            self.ends += a
            self.volumes.append(self.volume())
            at, d, n = _v(base, (H, d2)), d2, n2

    def fits(self):
        """Whether something is left of every flat between its bends."""
        for f in self.flats.values():
            if f[3] <= 0:
                return False
        for d in ((0, 1, 0), (1, 0, 0)):
            took = sum(b for _, o, b, _ in self.trim if abs(_dot(o, d)))
            if took >= (self.A if d[0] else self.B):
                return False
        return True

    def hole(self, where, u, v, r):
        """A hole of radius r square through a flat: of the base at (u, v), of a flange u from
        its outer sharp and v across from its middle."""
        u, v, r = Q(u), Q(v), Q(r)
        if where == "base":
            c, n = _v((u, v, 0)), _v((0, 0, 1))
        else:
            base, d, n, left, back, w, x = self.flats[where]
            if u - r <= back or u + r >= back + left or abs(v) + r >= w / 2:
                raise ValueError("the hole leaves the flat")
            c = _v(base, (u, d), (v, x))
        k = [i for i in range(3) if n[i]]
        if len(k) != 1:
            raise ValueError("a hole square to a leaning flange")
        axis = ("+" if n[k[0]] > 0 else "-") + "xyz"[k[0]]
        axis, foot = ("+" + axis[1], _v(c, (-self.t, n))) if axis[0] == "+" else ("+" + axis[1], _v(c, (2 * self.t, n)))
        name = "H%d" % (len(self.cuts) + 1)
        self.build.append({"op": "cylinder", "name": name, "mode": "cut", "target": "A", "base": P(*foot), "axis": axis,
                           "r": D(r), "h": D(3 * self.t)})
        self.cuts.append(S.cyl(r, 3 * self.t, base=foot, axis=axis))
        self.holes = self.holes[0] + r * r, self.holes[1] + r
        self.volumes.append(self.volume())

    def bbox(self):
        """The corners of the flats, and each bend's outer round where it faces along an axis."""
        cut = {d: back for _, d, back, _ in self.trim}
        lo, hi = [cut.get(_v((-1, 0, 0)), 0), cut.get(_v((0, -1, 0)), 0), 0], [
            self.A - cut.get(_v((1, 0, 0)), 0), self.B - cut.get(_v((0, 1, 0)), 0), self.t]
        pts = [lo, hi]
        for base, d, n, left, back, w, x in self.flats.values():
            pts += [_v(base, (a, d), (b, n), (c, x)) for a in (back, back + left) for b in (0, self.t) for c in (-w / 2, w / 2)]
        for axis, d, d2 in self.turns:
            for i in range(3):
                for k in (-1, 1):
                    u = tuple(Q(k) if j == i else Q(0) for j in range(3))
                    if _dot(u, d) >= 0 >= _dot(u, d2) and (_dot(u, d) or _dot(u, d2)):
                        pts.append(_v(axis, (self.R + self.t, u)))
        return tuple(min(p[i] for p in pts) for i in range(3)), tuple(max(p[i] for p in pts) for i in range(3))

    def solid(self):
        base = S.box((0, 0, 0), (self.A, self.B, self.t))
        gone = []
        for c, (nx, ny) in self.notch.items():
            x0, y0 = (0 if "W" in c else self.A - nx), (0 if "S" in c else self.B - ny)
            gone.append(S.box((x0, y0, -1), (x0 + nx, y0 + ny, self.t + 1)))
        for _, d, back, _ in self.trim:                                    # the base ends where its bends start
            far = max(_dot(d, (0, 0, 0)), _dot(d, (self.A, self.B, 0)))
            base = S.inter(base, S.half(d, far - back))
        parts = [S.diff(base, *gone) if len(gone) == 1 else S.diff(base, S.union(*gone)) if gone else base] + self.solids
        for f in self.flats.values():
            b, d, n, left, back, w, x = f
            parts.append(S.place(S.box((-w / 2, back, 0), (w / 2, back + left, self.t)), b, _frame(x, d, n)))
        whole = S.union(*parts)
        return S.diff(whole, S.union(*self.cuts) if len(self.cuts) > 1 else self.cuts[0]) if self.cuts else whole


# name: ((A, B, t, R, K), {corner: notch}, {edge: flanges}, holes). The base lies on (0, 0) to
# (A, B); a flange is (which face it bends towards, tan(a/2), H): 1 is 90 degrees, 1/2
# and 2 the 3-4-5 angle and its supplement, 3/4 the 7-24-25 one
def _all(x, y=None):
    return {c: (x, x if y is None else y) for c in CORNERS}


UP, DN = ("+", 1), ("-", 1)
A4, D4 = ("+", "1/2"), ("-", "1/2")                   # 53.13 degrees
A3, D3 = ("+", "3/4"), ("-", "3/4")                   # 73.74 degrees
BENDS = {
    "z": ((60, 40, 2, 3, "0.5"), {}, {"N": [UP + (30,), DN + (25,)]}),
    "u_deep": ((40, 30, 1, 1, "0.4"), {}, {"N": [UP + (60,)], "S": [UP + (60,)]}),
    "down": ((60, 50, 2, 2, "0.45"), {}, {"N": [DN + (30,)]}),
    "zed_ends": ((80, 60, "1.5", 2, "0.4"), {}, {"N": [UP + (25,)], "S": [DN + (25,)]}),
    "jogged": ((50, 45, 2, 3, "0.5"), {}, {"N": [A4 + (20,), D4 + (30,)]}),
    "lipped_c": ((100, 60, "1.5", "1.5", "0.42"), {}, {"N": [UP + (40,), UP + (15,)], "S": [UP + (40,), UP + (15,)]}),
    "hat": ((120, 50, 2, 3, "0.5"), {}, {"N": [UP + (35,), DN + (25,)], "S": [UP + (35,), DN + (25,)]}),
    "hat_open": ((90, 40, "1.2", "2.4", "0.44"), {}, {"N": [A4 + (30,), D4 + (20,)], "S": [A4 + (30,), D4 + (20,)]}),
    "hat_steep": ((70, 60, 1, 2, "0.4"), {}, {"N": [("+", 2, 30), ("-", 2, 30)], "S": [("+", 2, 30), ("-", 2, 30)]}),
    "square_hook": ((40, 50, 2, 2, "0.5"), {}, {"N": [UP + (40,), UP + (30,), UP + (20,)]}),
    "stairs": ((80, 30, 2, 2, "0.5"), {}, {"N": [UP + (18,), DN + (28,), UP + (18,), DN + (28,), UP + (18,), DN + (28,)]}),
    "waves": ((60, 24, 1, 2, "0.45"), {}, {"N": [A4 + (20,), D4 + (20,), D4 + (20,), A4 + (20,)] * 2}),
    "rail": ((150, 80, "1.5", 2, "0.4"), {}, {"N": [UP + (50,), UP + (25,), UP + (15,)], "S": [UP + (50,), UP + (25,), UP + (15,)]}),
    "gutter": ((200, 70, 1, 1, "0.38"), {}, {"N": [A3 + (40,), D4 + (12,)], "S": [UP + (55,), UP + (12,), UP + (8,)]}),
    "purlin": ((180, 80, 2, 4, "0.43"), {}, {"N": [UP + (45,), A3 + (20,)], "S": [DN + (45,), D3 + (20,)]}),
    "sigma": ((120, 40, "1.5", "2.5", "0.4"), {}, {"N": [D4 + (25,), A4 + (30,), UP + (35,), UP + (15,)],
                                                    "S": [D4 + (25,), A4 + (30,), UP + (35,), UP + (15,)]}),
    "polygon": ((60, 40, 2, 5, "0.5"), {}, {"N": [A4 + (40,)] * 4, "S": [A4 + (40,)]}),
    "short_web": ((60, 40, 2, 3, "0.5"), {}, {"N": [UP + (9,), DN + (25,)]}),
    "short_lip": ((100, 60, "1.5", "1.5", "0.42"), {}, {"N": [UP + (40,), UP + ("2.5",)]}),
    "short_sharp": ((60, 40, 1, 2, "0.4"), {}, {"N": [("+", 2, 11), ("-", 2, 30)]}),
}
TRAYS = {
    "tray": ((120, 80, 2, 3, "0.5"), _all(6), {e: [UP + (20,)] for e in "NSEW"}),
    "deep": ((90, 90, 1, 1, "0.4"), _all(3), {e: [UP + (60,)] for e in "NSEW"}),
    "shallow": ((200, 140, "1.5", 2, "0.42"), _all(5), {e: [UP + (12,)] for e in "NSEW"}),
    "flared": ((100, 70, 2, 3, "0.5"), _all(5), {e: [A4 + (25,)] for e in "NSEW"}),
    "leaning_in": ((140, 120, 1, 2, "0.4"), _all(20), {e: [("+", 2, 20)] for e in "NSEW"}),
    "cover": ((110, 60, "1.2", "1.2", "0.4"), _all(4), {e: [DN + (18,)] for e in "NSEW"}),
    "two_up_two_down": ((80, 80, 2, 2, "0.45"), _all(10), {"N": [UP + (25,)], "S": [UP + (25,)], "E": [DN + (25,)], "W": [DN + (25,)]}),
    "uneven": ((130, 90, 2, 3, "0.5"), _all(8), {"N": [UP + (40,)], "S": [UP + (15,)], "E": [UP + (30,)], "W": [A4 + (22,)]}),
    "three_sides": ((100, 80, 2, 2, "0.5"), {"NE": (6, 6), "NW": (6, 6)}, {e: [UP + (30,)] for e in "NEW"}),
    "corner": ((70, 70, 3, 3, "0.45"), {"NE": (10, 10)}, {"N": [UP + (40,)], "E": [UP + (40,)]}),
    "tabs": ((100, 100, 2, 3, "0.5"), _all(35), {e: [UP + (20,)] for e in "NSEW"}),
    "rim_out": ((120, 90, "1.5", 2, "0.42"), _all(20), {e: [UP + (30,), DN + (15,)] for e in "NSEW"}),
    "rim_in": ((160, 120, 1, 1, "0.4"), _all(22), {e: [UP + (30,), UP + (18,)] for e in "NSEW"}),
    "rim_two": ((140, 80, "1.5", "1.5", "0.4"), _all(16), {"N": [UP + (25,), UP + (12,)], "S": [UP + (25,), UP + (12,)],
                                                            "E": [UP + (25,)], "W": [UP + (25,)]}),
    "hemmed": ((180, 140, 1, 1, "0.4"), _all(25), {e: [UP + (40,), UP + (20,), UP + (10,)] for e in "NSEW"}),
    "feet": ((120, 80, 2, 3, "0.5"), _all(30, 20), {e: [DN + (25,), UP + (20,)] for e in "NSEW"}),
    "funnel": ((60, 60, 1, 2, "0.4"), _all(8), {e: [A4 + (40,), A4 + (30,)] for e in "NSEW"}),
    "drawer": ((150, 100, "1.2", "1.8", "0.4"), _all(15), {"N": [UP + (45,), UP + (12,), UP + (8,)], "S": [UP + (45,), UP + (12,), UP + (8,)],
                                                            "E": [UP + (45,)], "W": [UP + (45,), DN + (12,)]}),
    "short_side": ((120, 80, 2, 3, "0.5"), _all(6), {"N": [UP + (20,)], "S": [UP + (20,)], "E": [UP + (20,)], "W": [UP + (4,)]}),
    "short_rim": ((120, 90, "1.5", 2, "0.42"), _all(20), {"N": [UP + (30,), DN + (15,)], "S": [UP + ("6.5",), DN + (15,)]}),
}


def _row(where, n, u, v0, step, r):
    return [(where, u, Q(v0) + k * Q(step), r) for k in range(n)]


BRACKETS = {
    "angle": ((60, 40, 3, 3, "0.45"), {}, {"N": [UP + (40,)]}, [("base", 15, 15, 4), ("base", 45, 15, 4), (("N", 0), 25, 0, 6)]),
    "angle_down": ((50, 50, 2, 2, "0.5"), {}, {"N": [DN + (50,)]}, [("base", 25, 20, 5), (("N", 0), 30, -12, 3), (("N", 0), 30, 12, 3)]),
    "z_clip": ((40, 30, 2, 2, "0.4"), {}, {"N": [UP + (25,), DN + (30,)]}, [("base", 20, 12, "3.5"), (("N", 1), 18, 0, "3.5")]),
    "u_yoke": ((40, 50, 4, 4, "0.45"), {}, {"N": [UP + (70,)], "S": [UP + (70,)]},
               [("base", 20, 25, 8), (("N", 0), 50, 0, 10), (("S", 0), 50, 0, 10)]),
    "hat_rail": ((160, 35, "1.5", 2, "0.42"), {}, {"N": [UP + (20,), DN + (22,)], "S": [UP + (20,), DN + (22,)]},
                 _row(("N", 1), 4, 13, -60, 40, "2.75") + _row(("S", 1), 4, 13, -60, 40, "2.75")),
    "strut": ((200, 41, "2.5", "2.5", "0.44"), {}, {"N": [UP + (41,), UP + (10,)], "S": [UP + (41,), UP + (10,)]},
              [("base", 25 + 50 * k, "20.5", "6.75") for k in range(4)]),
    "step_plate": ((90, 40, 2, 3, "0.5"), {}, {"N": [UP + (30,), DN + (40,), UP + (30,), DN + (40,)]},
                   [("base", 45, 15, 6), (("N", 1), 20, 0, 6), (("N", 3), 22, 0, 6), (("N", 2), 15, 20, 3)]),
    "louvre": ((80, 30, 1, 1, "0.4"), {}, {"N": [A4 + (20,), D4 + (30,), D4 + (20,), A4 + (30,)]},
               [("base", 20, 15, 4), ("base", 60, 15, 4), (("N", 1), 15, 0, 5), (("N", 3), 15, 0, 5)]),
    "box_four": ((120, 80, 2, 3, "0.5"), _all(6), {e: [UP + (40,)] for e in "NSEW"},
                 [("base", 20, 20, 4), ("base", 100, 20, 4), ("base", 100, 60, 4), ("base", 20, 60, 4)]),
    "box_sides": ((100, 100, "1.5", 2, "0.42"), _all(5), {e: [UP + (35,)] for e in "NSEW"},
                  [((e, 0), 20, v, 5) for e in "NSEW" for v in (-20, 20)]),
    "vented": ((160, 100, 1, 1, "0.4"), _all(4), {e: [UP + (25,)] for e in "NSEW"},
               [("base", 40 + 16 * i, 26 + 16 * j, 5) for j in range(4) for i in range(6)]),
    "rim_holes": ((140, 100, 2, 2, "0.45"), _all(26), {e: [UP + (30,), DN + (22,)] for e in "NSEW"},
                  [((e, 1), 13, v, "2.5") for e in "NSEW" for v in (-15, 15)]),
    "shelf": ((180, 90, 2, 3, "0.5"), {"NE": (8, 8), "NW": (8, 8)}, {"N": [UP + (60,)], "E": [DN + (25,)], "W": [DN + (25,)]},
              _row(("N", 0), 5, 35, -70, 35, 4) + [(("E", 0), 15, 0, 3), (("W", 0), 15, 0, 3)]),
    "corner_clip": ((60, 60, 3, 3, "0.45"), {"NE": (12, 12)}, {"N": [UP + (35,)], "E": [UP + (35,)]},
                    [("base", 22, 22, 6), (("N", 0), 20, 0, 5), (("E", 0), 20, 0, 5)]),
    "four_feet": ((120, 120, 2, 3, "0.5"), _all(45), {e: [DN + (50,), UP + (25,)] for e in "NSEW"},
                  [("base", 60, 60, 18)] + [((e, 1), 15, 0, 4) for e in "NSEW"]),
    "card_guide": ((70, 40, 1, 1, "0.4"), {}, {"N": [UP + (30,), UP + (12,), UP + (10,)], "S": [UP + (30,)]},
                   [("base", 35, 20, 8), (("N", 0), 15, -20, 4), (("N", 0), 15, 20, 4), (("S", 0), 15, 0, 6)]),
    "tray_drain": ((100, 60, "1.2", 2, "0.4"), _all(18), {e: [UP + (22,), UP + (12,)] for e in "NSEW"},
                   [("base", 50, 30, 10), ("base", 25, 30, 3), ("base", 75, 30, 3)]),
    "motor_mount": ((80, 80, 4, 5, "0.45"), {}, {"N": [DN + (40,)], "S": [UP + (80,)]},
                    [("base", 40, 40, 11)] + [("base", 40 + i * 15, 40 + j * 15, "2.5") for j in (-1, 1) for i in (-1, 1)]
                    + [(("N", 0), 25, v, 4) for v in (-20, 20)] + [(("S", 0), 60, 0, 12)]),
    "hinge_box": ((120, 70, 2, 2, "0.5"), _all(12), {"N": [UP + (40,), DN + (20,)], "S": [UP + (40,)], "E": [UP + (30,)], "W": [UP + (30,)]},
                  _row(("N", 1), 3, 12, -30, 30, "2.5") + [(("S", 0), 22, 0, 8), (("E", 0), 18, 0, 5), (("W", 0), 18, 0, 5)]),
    "ladder": ((40, 300, 2, 2, "0.45"), {}, {"N": [UP + (50,), DN + (25,)], "S": [UP + (50,), DN + (25,)]},
               [("base", 20, 25 + 25 * k, 6) for k in range(11)] + [(("N", 1), 15, 0, 4), (("S", 1), 15, 0, 4)]),
}
WAYS = {"+": "up", "-": "down"}


def _words(e, flanges, first):
    out = []
    for k, (way, th, H) in enumerate(flanges):
        said = _angle(Q(th))[3]
        out.append("%s, towards the %s face, through %s, %s high"
                   % ("From the base's edge %s" % first if k == 0 else "then from that flange's far edge",
                      "upper" if way == "+" else "lower", said, fmt(Q(H))))
    return ", ".join(out) + "."


def _make(name, table, case):
    row = table[case]
    (A, B, t, R, K), notch, chains = row[:3]
    holes = row[3] if len(row) > 3 else []
    p = Sheet(A, B, t, R, K, notch)
    # the first flange of every chain, then the second of every chain, would leave the same
    # part; one chain is finished before the next starts
    for e, flanges in chains.items():
        p.chain(e, flanges)
    less = ""
    if notch:
        sizes = sorted({(fmt(x), fmt(y)) for x, y in p.notch.values()})
        assert len(sizes) == 1
        less = " less a %s x %s rectangle at " % sizes[0] + (
            "each of its corners" if len(notch) == 4 else "its corner%s " % ("s" if len(notch) > 1 else "") + " and ".join(
                "(%s, %s)" % ("0" if "W" in c else fmt(p.A), "0" if "S" in c else fmt(p.B)) for c in p.notch))
    text = ("A sheet %s thick on the rectangle (0, 0) to (%s, %s)%s, in the plane z = 0, on its +Z side, with inner bend radius "
            "%s and K-factor %s, and flanges bent along whole edges, one from another. A flange's height runs from its outer "
            "virtual sharp, which lies on the edge it is bent from (the outer faces, continued, meet there), to its far edge; the "
            "upper face is the one that starts at z = %s, followed round the bends. "
            % (fmt(p.t), fmt(p.A), fmt(p.B), less, fmt(p.R), fmt(p.K), fmt(p.t)))
    text += " ".join(_words(e, fl, EDGES[e][1] % (fmt(p.B if e == "N" else p.A),) if "%" in EDGES[e][1] else EDGES[e][1])
                      for e, fl in chains.items())
    ask = {"op": "measure", "what": ["flat_area"], "body": "A"}
    params = dict(case=case)
    tail = " Then report the flat pattern's area."
    if not p.fits():
        return Core(name, SUB, params, text + " One flat is shorter than the setbacks of its bends." + tail, p.build + [ask], "invalid")
    for h in holes:
        p.hole(*h)
    if holes:
        text += " Then %d round holes square through the flats, as in the steps." % len(holes)
    v = p.volume()
    wide = max([w for _, w in p.edge.values()])
    measures = {"flat_area": (p.flat_area(), TAU * 2 * (p.rim + 4 * wide) + Q(1, 10 ** 5))}
    return Core(name, SUB, params, text + tail, p.build + [ask], ref=p.solid(), volume=v, area=p.area(), bbox=p.bbox(),
                stages=p.volumes, measures=measures, traps={"the last step missing": p.volumes[-2]})


def _cases(table):
    return [dict(ONE, case=c) for c in table]


@family("sheet.bends", SUB, [], _cases(BENDS),
        "A strip of sheet bent one to eight times, each flange from the far edge of the last, towards either face: "
        "Z, hat, lipped channel, rail, stairs, waves, purlin and sigma sections. Volume and the flat pattern's area; a flat "
        "shorter than the setbacks of its bends must be refused.", label=LABEL)
def sheet_bends(case):
    return _make("sheet.bends", BENDS, case)


@family("sheet.tray", SUB, [], _cases(TRAYS),
        "A rectangle with notched corners folded up, down or both along two, three or four sides into a tray, a cover or "
        "a box, plain or with rims of one or two more bends, up to twelve bends in all. Volume and the flat pattern's area; a "
        "side or rim too short for its bends must be refused.", label=LABEL)
def sheet_tray(case):
    return _make("sheet.tray", TRAYS, case)


@family("sheet.bracket", SUB, [], _cases(BRACKETS),
        "Folded brackets, rails, boxes and mounts of one to eight bends with 2 to 24 round holes cut through their flats "
        "after the folding, which the flat pattern must show as well.", label=LABEL)
def sheet_bracket(case):
    return _make("sheet.bracket", BRACKETS, case)
