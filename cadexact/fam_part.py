"""Large parts of mixed features: plates, flanges and housings of about 65 to 950 faces.

One part in ten of a large set of real assemblies has more than 80 faces, and it carries
different features side by side: counterbores next to countersinks next to pockets, bosses
with holes in them, standoffs inside a hollowed housing with vents in its walls. Every
feature here keeps clear of every other, so each answer is a sum: what each feature takes
away or adds, with its own closed form. What is tested is a program that keeps the right
answer to the last feature of a long history. One placement and one size per design, as in
cadexact/fam_many.py.
"""
from fractions import Fraction as Q

from . import bezier as B
from . import solid as S
from .exact import PI, sqrt, q
from .item import Core, D, P, pick
from .fam_base import family, box_step, cyl_step, box_area, fmt
from .fam_edit import hole_step
from .fam_freeform import WORDS, outline, profile
from .fam_sketch import extrude_step, sketch_plane

SUB = "part"
LABEL = "modeler"
ONE = {"_scales": ["1"], "_poses": ["origin"], "_since": "0.8.0"}
UP, DOWN = (0, 0, 1), (0, 0, -1)


def _tidy(x):
    """x cut to two decimals, so every coordinate is a short decimal."""
    return Q(int(x * 100), 100)


class Part:
    """A part under construction: its steps, its reference solid, volume, area and faces."""

    def __init__(self, build, solid, volume, area, faces):
        self.build, self.solid = build, solid
        self.v, self.a, self.faces = q(volume), q(area), faces
        self.cuts, self.joins = [], []
        self.last = None                # the volume before the last feature
        self.n = 0

    def name(self, tag):
        self.n += 1
        return "%s%d" % (tag, self.n)

    def take(self, step, solid, volume, area, faces):
        self._add(step, volume, area, faces)
        self.v -= volume
        self.cuts.append(solid)

    def give(self, step, solid, volume, area, faces):
        self._add(step, volume, area, faces)
        self.v += volume
        self.joins.append(solid)

    def _add(self, step, volume, area, faces):
        self.last = self.v
        self.build.append(step)
        self.a += area
        self.faces += faces

    def ref(self):
        """The body with everything joined to it, less every cut: no cut touches a joined
        piece but the one it is made in."""
        body = S.union(self.solid, *self.joins) if self.joins else self.solid
        return S.diff(body, S.union(*self.cuts)) if self.cuts else body

    # --- features on a face that looks up at height z -----------------------------------

    def hole(self, x, y, z, r, t):
        """A through hole where the body is t thick."""
        self.take(hole_step("A", (x, y, z), DOWN, 2 * r), S.cyl(r, t, base=(x, y, z - t)),
                  PI * r * r * t, PI * (2 * r * t - 2 * r * r), 1)

    def counterbore(self, x, y, z, r, R, e, t):
        self.take(hole_step("A", (x, y, z), DOWN, 2 * r, None, "counterbore", cb_d=2 * R, cb_depth=e),
                  S.union(S.cyl(r, t, base=(x, y, z - t)), S.cyl(R, e, base=(x, y, z - e))),
                  PI * (r * r * (t - e) + R * R * e), PI * (2 * r * (t - e) + 2 * R * e - 2 * r * r), 3)

    def countersink(self, x, y, z, r, R, t):
        k = R - r                       # the depth of the 90 degree cone
        self.take(hole_step("A", (x, y, z), DOWN, 2 * r, None, "countersink", cs_d=2 * R),
                  S.union(S.cyl(r, t, base=(x, y, z - t)), S.cone(r, R, k, base=(x, y, z - k))),
                  PI * (r * r * (t - k) + k * (R * R + R * r + r * r) / 3),
                  PI * (2 * r * (t - k) - r * r - R * R) + sqrt(2) * (PI * (R + r) * k), 2)

    def blind(self, x, y, z, r, d):
        self.take(hole_step("A", (x, y, z), DOWN, 2 * r, d), S.cyl(r, d, base=(x, y, z - d)),
                  PI * r * r * d, PI * 2 * r * d, 2)

    def box_cut(self, lo, size, skin, faces):
        """A box cut out; `skin` is what the cut does to the area."""
        self.take(box_step(self.name("K"), lo, size, "cut", "A"), S.box(lo, tuple(p + s for p, s in zip(lo, size))),
                  size[0] * size[1] * size[2], skin, faces)

    def box_join(self, lo, size, touch, faces=5):
        """A box joined, `touch` the area of the face it shares with the body."""
        self.give(box_step(self.name("B"), lo, size, "join", "A"), S.box(lo, tuple(p + s for p, s in zip(lo, size))),
                  size[0] * size[1] * size[2], box_area(*size) - 2 * touch, faces)

    def pocket(self, x, y, z, w, l, d):
        self.box_cut((x - w / 2, y - l / 2, z - d), (w, l, d), 2 * (w + l) * d, 5)

    def pad(self, x, y, z, w, l, h):
        self.box_join((x - w / 2, y - l / 2, z), (w, l, h), w * l)

    def boss(self, x, y, z, r, h):
        self.give(cyl_step(self.name("C"), (x, y, z), r, h, mode="join", target="A"), S.cyl(r, h, base=(x, y, z)),
                  PI * r * r * h, PI * 2 * r * h, 2)

    def curve_cut(self, o, z, d):
        self.take(extrude_step(self.name("F"), sketch_plane((0, 0, z)), profile(o), 0, d, mode="cut", target="A"),
                  S.prism(o, d, base=(0, 0, z - d)), B.area(o) * d, B.perimeter(o) * d, len(o) + 1)

    def curve_join(self, o, z, h):
        self.give(extrude_step(self.name("F"), sketch_plane((0, 0, z)), profile(o), h, mode="join", target="A"),
                  S.prism(o, h, base=(0, 0, z)), B.area(o) * h, B.perimeter(o) * h, len(o) + 1)

    def core(self, fam, params, text, traps):
        traps = dict(traps, **{"the last feature missing": self.last})
        return Core(fam, SUB, params, text + " Every step is one feature of the part, in this order.", self.build,
                    ref=self.ref(), volume=self.v, area=self.a, traps=traps)


def _slab(x0, y0, x1, y1, r, z0, z1):
    """A box with its four vertical edges rounded."""
    out = [S.box((x0 + r, y0, z0), (x1 - r, y1, z1)), S.box((x0, y0 + r, z0), (x1, y1 - r, z1))]
    out += [S.cyl(r, z1 - z0, base=(x, y, z0)) for x in (x0 + r, x1 - r) for y in (y0 + r, y1 - r)]
    return S.union(*out)


def _rounded_block(a, b, c, r):
    """A box from the origin with its vertical edges rounded in one step."""
    build = [box_step("A", (0, 0, 0), (a, b, c)),
             {"op": "fillet", "body": "A", "r": D(r),
              "edges": [pick((x, y, c / 2), min(a, b, c / 2)) for x in (Q(0), a) for y in (Q(0), b)]}]
    lost = (4 - PI) * r * r             # of the box's cross-section
    return Part(build, _slab(Q(0), Q(0), a, b, r, Q(0), c), a * b * c - lost * c,
                q(box_area(a, b, c)) - 2 * lost - (8 * r - PI * 2 * r) * c, 10)


def _placed(shape, u, x, y, reach):
    """An outline with its box of control points centred on (x, y) and inside `reach` of it."""
    o = outline(shape, u)
    xs, ys = [p[0] for c in o for p in c], [p[1] for c in o for p in c]
    if max(xs) - min(xs) >= 2 * reach or max(ys) - min(ys) >= 2 * reach:
        raise ValueError("the outline does not fit its cell")
    return B.moved(o, x - (min(xs) + max(xs)) / 2, y - (min(ys) + max(ys)) / 2)


# =====================================================================================
# a plate
# =====================================================================================

CELL = {
    "h": "h, a through hole of diameter 0.3 p",
    "b": "b, a through hole of diameter 0.2 p with a counterbore of diameter 0.4 p, 0.3 t deep",
    "s": "s, a through hole of diameter 0.2 p with a 90 degree countersink of diameter 0.4 p",
    "d": "d, a flat-bottomed hole of diameter 0.4 p, 0.5 t deep",
    "p": "p, a pocket 0.6 p along X by 0.4 p along Y, 0.4 t deep",
    "o": "o, a round boss of diameter 0.4 p, 0.3 p high",
    "t": "t, a round boss of diameter 0.5 p, 0.3 p high, with a flat-bottomed hole of diameter 0.2 p, 0.2 p deep, in its top",
    "r": "r, a block 0.4 p along X by 0.6 p along Y, 0.25 p high",
    "f": "f, a pocket in the shape of an oval of four cubic curves, 0.4 t deep",
    "g": "g, a boss in the shape of a dome (a cubic curve on a straight base), 0.2 p high",
    "w": "w, a window in the shape of a lens (two cubic curves), cut through",
}


def _plate_cases():
    # columns, rows, pitch, thickness, the letters of the features, the shift from row to row
    rows = [("6", "4", "20", "10", "hbsdpotrfg", "3"), ("8", "5", "20", "8", "hhbbssdd", "3"),
            ("5", "5", "24", "12", "potr", "1"), ("7", "4", "20", "10", "fgw", "1"),
            ("9", "6", "16", "8", "hbsdpo", "5"), ("10", "4", "20", "10", "ph", "1"),
            ("6", "6", "20", "10", "tbts", "1"), ("8", "8", "20", "10", "hdorp", "2"),
            ("12", "3", "16", "6", "hsfho", "2"), ("5", "4", "40", "20", "hbsdpotrfgw", "4"),
            ("10", "8", "16", "8", "hbsdpotrfgw", "4"), ("7", "7", "20", "10", "bp", "1"),
            ("4", "4", "30", "15", "ftgw", "1"), ("6", "5", "20", "6", "sso", "1"),
            ("9", "5", "20", "12", "dtdr", "1"), ("8", "6", "24", "10", "wphg", "1"),
            ("11", "5", "16", "8", "bosf", "3"), ("7", "6", "20", "15", "prpo", "1"),
            ("5", "8", "20", "10", "hgbtsf", "5"), ("12", "8", "16", "8", "hbsdpotr", "3")]
    return [dict(ONE, cols=a, rows=b, p=c, t=d, mix=m, shift=k) for a, b, c, d, m, k in rows]


@family("part.plate", SUB, ["p", "t"], _plate_cases(),
        "A plate with rounded corners that carries 16 to 96 different features side by side: through, "
        "counterbored, countersunk and blind holes, pockets, bosses, bosses with holes in them, and "
        "free-form pockets, bosses and windows. 66 to 298 faces.", label=LABEL)
def part_plate(cols, rows, p, t, mix, shift):
    cols, rows, shift = int(cols), int(rows), int(shift)
    a, b = cols * p, rows * p
    part = _rounded_block(a, b, t, p * Q(3, 10))
    before = part.v
    for j in range(rows):
        for i in range(cols):
            x, y, k = p * (2 * i + 1) / 2, p * (2 * j + 1) / 2, mix[(i + shift * j) % len(mix)]
            if k == "h":
                part.hole(x, y, t, p * Q(3, 20), t)
            elif k == "b":
                part.counterbore(x, y, t, p / 10, p / 5, t * Q(3, 10), t)
            elif k == "s":
                part.countersink(x, y, t, p / 10, p / 5, t)
            elif k == "d":
                part.blind(x, y, t, p / 5, t / 2)
            elif k == "p":
                part.pocket(x, y, t, p * Q(3, 5), p * Q(2, 5), t * Q(2, 5))
            elif k == "o":
                part.boss(x, y, t, p / 5, p * Q(3, 10))
            elif k == "t":
                part.boss(x, y, t, p / 4, p * Q(3, 10))
                part.blind(x, y, t + p * Q(3, 10), p / 10, p / 5)
            elif k == "r":
                part.pad(x, y, t, p * Q(2, 5), p * Q(3, 5), p / 4)
            elif k == "f":
                part.curve_cut(_placed("oval", p / 80, x, y, p * Q(7, 20)), t, t * Q(2, 5))
            elif k == "g":
                part.curve_join(_placed("dome", p / 40, x, y, p * Q(7, 20)), t, p / 5)
            elif k == "w":
                part.curve_cut(_placed("lens", p / 80, x, y, p * Q(7, 20)), t, t)
                part.a -= 2 * B.area(outline("lens", p / 80))        # a window has no floor
                part.faces -= 1
            else:
                raise ValueError(k)
    text = ("A %s x %s x %s plate with a corner at the origin, its four vertical edges rounded with radius %s in one step; "
            "then %d x %d features in a grid %s apart, one at a time, centred at (%s + %s i, %s + %s j) for i = 0..%d, "
            "j = 0..%d (j the outer loop). Which feature comes from the letters \"%s\", counted from 0 and read round "
            "and round: number i + %d j. With p = %s and t = %s they are: %s."
            % (fmt(a), fmt(b), fmt(t), fmt(p * Q(3, 10)), cols, rows, fmt(p), fmt(p / 2), fmt(p), fmt(p / 2), fmt(p),
               cols - 1, rows - 1, mix, shift, fmt(p), fmt(t), "; ".join(CELL[k] for k in CELL if k in mix)))
    return part.core("part.plate", dict(cols=str(cols), rows=str(rows), p=p, t=t, mix=mix, shift=str(shift)), text,
                     {"no features": before})


# =====================================================================================
# a flange
# =====================================================================================

# directions on a circle whose sine and cosine are short decimals; a pattern of 4 turns each
# into four, so their holes need no angle that is not exact
SPOTS = [(Q(1), Q(0)), (Q(3, 5), Q(4, 5)), (Q(24, 25), Q(7, 25)), (Q(4, 5), Q(3, 5)), (Q(7, 25), Q(24, 25))]


def _flange_cases():
    # plate radius and thickness, hub radius and height, bore; for each ring of holes its
    # radius, its hole radius, how many fours and its kind; the rim's round, or its chamfer
    # where it is below zero
    rows = [("100", "12", "40", "30", "25", "85/4/5/b 70/3/5/h 55/3/3/d", "2"),
            ("80", "10", "25", "20", "15", "65/3/5/b 45/4/3/h", "1"),
            ("150", "20", "60", "40", "40", "130/6/5/b 105/5/5/d 80/4/5/b", "3"),
            ("60", "8", "20", "25", "12", "50/2.5/5/h 38/2.5/4/h 28/2/3/d", "1"),
            ("200", "25", "80", "60", "50", "180/8/5/b 150/6/5/b 120/6/5/h 95/4/5/d", "4"),
            ("120", "15", "45", "10", "30", "100/5/5/b 80/4/4/b 60/3/4/h", "-2"),
            ("90", "12", "30", "35", "20", "75/4/4/b 55/4/4/d 40/2/3/d", "-1.5"),
            ("70", "10", "30", "15", "20", "57/4/4/h 42/2.5/4/b", "2"),
            ("110", "14", "35", "50", "22", "95/5/5/d 78/4/5/d 62/4/4/d 46/3/4/d", "3"),
            ("130", "16", "50", "24", "35", "112/5/5/b 90/5/5/h 66/3/5/b", "-3"),
            ("75", "9", "25", "12", "10", "64/3/5/b 50/3/5/h 36/2.5/3/h", "1.5"),
            ("160", "18", "55", "45", "35", "140/6/4/b 112/6/4/b 84/5/4/b 64/3/4/h", "2.5"),
            ("50", "6", "15", "10", "8", "42/2/5/h 32/2/5/h 22/1.5/3/h", "0.5"),
            ("180", "22", "90", "30", "70", "160/7/5/b 135/6/5/b 108/5/5/b", "-4"),
            ("100", "30", "50", "30", "40", "85/4/5/d 70/3/5/b 58/2.5/4/d", "5"),
            ("140", "10", "30", "80", "18", "125/5/5/h 100/5/5/h 75/5/4/h 50/4/3/h", "2"),
            ("95", "12", "42", "18", "33", "82/4/5/b 64/3/5/b 50/2/5/d", "-1"),
            ("85", "11", "28", "28", "16", "72/3/5/b 55/2.5/5/b 38/2/4/h", "2"),
            ("220", "28", "100", "50", "75", "200/8/5/b 175/6/5/d 150/6/5/b 122/5/5/h", "6"),
            ("65", "7", "22", "14", "14", "55/3/4/h 43/2.5/4/b 30/2/3/h", "-0.5")]
    return [dict(ONE, R=a, t=b, rh=c, hh=d, r0=e, rings=f, rim=g) for a, b, c, d, e, f, g in rows]


KIND = {"h": "a through hole of radius %s", "d": "a flat-bottomed hole of radius %s, 0.5 t deep",
        "b": "a through hole of radius %s, and then a wider hole of radius %s, 0.4 t deep, on the same axis"}


def _rimmed(part, R, base, h, c, near):
    """The top edge of a disc of radius R and height h standing at `base` rounded by c, or
    chamfered by -c: (step, solid of the disc)."""
    k, L = abs(c), PI * 2 * R
    edge = [pick((R * Q(3, 5), R * Q(4, 5), base + h), near)]
    part.last = part.v
    top = L * k - PI * k * k                            # what the disc's top loses
    part.faces += 1
    if c > 0:
        part.build.append({"op": "fillet", "body": "A", "edges": edge, "r": D(k)})
        part.v -= L * ((1 - PI / 4) * k * k) - PI * 2 * k ** 3 * (Q(5, 6) - PI / 4)
        part.a += L * (PI * k / 2) - PI * 2 * k * k * (PI / 2 - 1) - top - L * k
        return S.union(S.cyl(R, h - k, base=(0, 0, base)), S.cyl(R - k, h, base=(0, 0, base)),
                       S.torus(R - k, k, (0, 0, base + h - k)))
    part.build.append({"op": "chamfer", "body": "A", "edges": edge, "d1": D(k), "d2": D(k)})
    part.v -= L * (k * k / 2) - PI * k ** 3 / 3
    part.a += sqrt(2) * top - top - L * k
    return S.union(S.cyl(R, h - k, base=(0, 0, base)), S.cone(R, R - k, k, base=(0, 0, base + h - k)))


@family("part.flange", SUB, ["R", "t", "rh", "hh", "r0"], _flange_cases(),
        "A flange: a disc with a hub and a bore through both, a rounded or chamfered rim, a groove for a "
        "seal in its bottom face, and two to four rings of 12 to 20 through, counterbored or blind "
        "holes, each drilled once and patterned four at a time. 64 to 192 faces.", label=LABEL)
def part_flange(R, t, rh, hh, r0, rings, rim):
    c = Q(rim)
    g1, g2, dg = r0 + (rh - r0) * Q(3, 10), r0 + (rh - r0) * Q(7, 10), t / 10
    build = [cyl_step("A", (0, 0, 0), R, t), cyl_step("U", (0, 0, t), rh, hh, mode="join", target="A")]
    part = Part(build, None, PI * (R * R * t + rh * rh * hh), PI * (2 * R * R + 2 * R * t + 2 * rh * hh), 5)
    disc = _rimmed(part, R, Q(0), t, c, min(t, R - rh, R * Q(3, 5)))
    hub = _rimmed(part, rh, t, hh, -abs(c) / 2, min(hh, rh * Q(3, 5)))
    part.solid = S.union(disc, hub)
    # the groove: a disc cut from the bottom, and a smaller one put back
    part.build += [cyl_step("G", (0, 0, 0), g2, dg, mode="cut", target="A"),
                   cyl_step("I", (0, 0, 0), g1, dg, mode="join", target="A")]
    part.v -= PI * (g2 * g2 - g1 * g1) * dg
    part.a += PI * 2 * (g1 + g2) * dg
    part.faces += 4                                     # its two walls, its floor, and the disc inside it
    part.cuts.append(S.diff(S.cyl(g2, dg), S.cyl(g1, dg)))
    part.take(cyl_step("O", (0, 0, 0), r0, t + hh, mode="cut", target="A"), S.cyl(r0, t + hh), PI * r0 * r0 * (t + hh),
              PI * (2 * r0 * (t + hh) - 2 * r0 * r0), 1)
    before, words, inner, outer = part.v, [], rh, R - abs(c)
    for n, ring in enumerate(rings.split()):
        at, r, fours, kind = ring.split("/")
        at, r, fours = Q(at), Q(r), int(fours)
        wide = r * Q(8, 5) if kind == "b" else r
        spots = SPOTS[:fours]
        apart = min((x0 - x1) ** 2 + (y0 - y1) ** 2 for k, (x0, y0) in enumerate(spots)
                    for x1, y1 in spots[k + 1:] + [(-y, x) for x, y in spots] + [(y, -x) for x, y in spots])
        if at - wide <= inner or at + wide >= outer or apart * at * at <= 4 * wide * wide:
            raise ValueError("ring %s does not keep clear" % ring)
        outer = at - wide                               # the rings run inward
        for k, (cx, cy) in enumerate(spots):
            x, y = at * cx, at * cy
            deep = t / 2 if kind == "d" else t
            for m, (rad, z, h, less, skin) in enumerate(
                    [(r, t - deep, deep, r * r * deep, 2 * r * deep - (2 * r * r if kind != "d" else 0))]
                    + ([(wide, t * Q(3, 5), t * Q(2, 5), (wide * wide - r * r) * t * Q(2, 5), 2 * (wide - r) * t * Q(2, 5))]
                       if kind == "b" else [])):
                tag = "R%d_%d_%d" % (n, k, m)
                part.build += [cyl_step(tag, (x, y, z), rad, h, mode="cut", target="A"),
                               {"op": "pattern_circular", "feature": tag, "count": 4,
                                "axis": {"point": P(0, 0, 0), "dir": P(0, 0, 1)}}]
                part.v -= PI * 4 * less
                part.last = part.v + PI * 3 * less      # the last pattern left undone
                part.a += PI * 4 * skin
                part.cuts += [S.cyl(rad, h, base=(u, v, z)) for u, v in ((x, y), (-y, x), (-x, -y), (y, -x))]
        part.faces += 4 * fours * {"h": 1, "d": 2, "b": 3}[kind]
        words.append("on the circle of radius %s, at the first %d of the directions, %s"
                     % (fmt(at), fours, KIND[kind] % ((fmt(r), fmt(wide)) if kind == "b" else fmt(r))))
    text = ("A disc of radius %s and thickness t = %s standing on the origin along +Z, and a hub of radius %s, %s high, "
            "joined on its top on the same axis; the top edge of the disc %s by %s, then the top edge of the hub "
            "chamfered by %s; a groove in the bottom face, %s deep from radius %s to %s, made by cutting a disc and "
            "joining a smaller one; a bore of radius %s through all of it. Then rings of holes drilled from the disc's "
            "top along -Z: %s. The directions are (1, 0), (0.6, 0.8), (0.96, 0.28), (0.8, 0.6) and (0.28, 0.96); each "
            "hole is cut once and that cut patterned 4 times round the Z axis."
            % (fmt(R), fmt(t), fmt(rh), fmt(hh), "rounded" if c > 0 else "chamfered", fmt(abs(c)), fmt(abs(c) / 2),
               fmt(dg), fmt(g1), fmt(g2), fmt(r0), "; ".join(words)))
    return part.core("part.flange", dict(R=R, t=t, rh=rh, hh=hh, r0=r0, rings=rings, rim=rim), text, {"no rings": before})


# =====================================================================================
# a housing
# =====================================================================================

def _housing_cases():
    # outer size, wall, corner radius; standoffs along X and Y; vents on each long side, rows
    # of them; holes through each short side; ribs on the floor
    rows = [("120", "80", "40", "3", "8", "4", "3", "10", "1", "4", "3"), ("100", "60", "30", "2", "6", "3", "2", "12", "1", "3", "2"),
            ("200", "120", "60", "4", "12", "6", "4", "20", "2", "6", "5"), ("80", "80", "25", "2", "5", "4", "4", "8", "1", "5", "3"),
            ("150", "100", "50", "3", "10", "5", "3", "15", "3", "5", "4"), ("300", "200", "80", "5", "15", "8", "5", "25", "2", "8", "7"),
            ("60", "40", "20", "1.5", "4", "3", "2", "8", "1", "2", "2"), ("180", "90", "45", "3", "9", "7", "3", "18", "2", "4", "0"),
            ("120", "120", "60", "4", "10", "5", "5", "0", "0", "6", "4"), ("250", "100", "40", "3", "10", "10", "3", "24", "1", "4", "9"),
            ("90", "70", "50", "2.5", "7", "3", "3", "9", "4", "3", "2"), ("160", "110", "35", "3", "8", "6", "4", "16", "1", "0", "5"),
            ("140", "60", "70", "2", "6", "5", "2", "14", "5", "2", "4"), ("220", "160", "55", "4", "14", "7", "6", "22", "2", "7", "6"),
            ("100", "100", "30", "2", "8", "6", "6", "10", "1", "5", "0"), ("75", "50", "25", "2", "5", "3", "2", "7", "1", "2", "2"),
            ("320", "180", "90", "6", "20", "9", "5", "28", "3", "9", "8"), ("130", "90", "45", "3", "9", "5", "4", "12", "2", "4", "4"),
            ("110", "70", "28", "1.5", "7", "5", "3", "20", "1", "6", "4"), ("240", "140", "70", "5", "15", "8", "6", "20", "4", "6", "7")]
    keys = ("a", "b", "c", "t", "r", "nx", "ny", "vents", "tiers", "ports", "ribs")
    return [dict(ONE, **dict(zip(keys, row))) for row in rows]


@family("part.housing", SUB, ["a", "b", "c", "t", "r"], _housing_cases(),
        "A housing: a block with rounded corners hollowed with its top open, standoffs with screw holes on its "
        "floor, ribs between them, rows of vents through both long walls, round ports through both short "
        "walls, and four mounting feet with a hole each. 133 to 949 faces.", label=LABEL)
def part_housing(a, b, c, t, r, nx, ny, vents, tiers, ports, ribs):
    nx, ny, vents, tiers, ports, ribs = map(int, (nx, ny, vents, tiers, ports, ribs))
    part = _rounded_block(a, b, c, r)
    whole = part.v
    # hollowed: the cavity's corners keep the same axes
    s, w, l, h = r - t, a - 2 * t, b - 2 * t, c - t
    hollow = w * l - (4 - PI) * s * s
    part.take({"op": "shell", "body": "A", "t": D(t), "open": [pick((a / 2, b / 2, c), min(a, b) / 2 if min(a, b) / 2 < c else c)]},
              _slab(t, t, a - t, b - t, s, t, c), hollow * h, (2 * (w + l) - 8 * s + PI * 2 * s) * h, 9)
    part.solid = S.diff(part.solid, part.cuts.pop())    # what is joined inside it stays
    empty = part.v
    px, py = w / nx, l / ny                             # the floor's cells
    cell = min(px, py)
    ro, ri, ho = cell * Q(1, 5), cell * Q(1, 10), c * Q(3, 10)
    ro, ri = _tidy(ro), _tidy(ri)
    px, py = _tidy(px), _tidy(py)
    x0, y0 = (a - px * nx) / 2, (b - py * ny) / 2
    for j in range(ny):
        for i in range(nx):
            x, y = x0 + px * (2 * i + 1) / 2, y0 + py * (2 * j + 1) / 2
            part.boss(x, y, t, ro, ho)
            part.blind(x, y, t + ho, ri, ho * Q(3, 5))
    wr, lr, hr = min(t, _tidy(px / 5)), _tidy(l * Q(7, 10)), _tidy(c / 5)
    if ribs > nx - 1:
        raise ValueError("a rib needs the gap between two columns")
    for i in range(ribs):
        part.pad(x0 + px * (i + 1), b / 2, t, wr, lr, hr)
    if vents:
        run = a - 2 * r
        pv, pt = _tidy(run / vents), _tidy((c - 2 * t) / tiers)
        wv, hv = _tidy(pv / 2), _tidy(pt * Q(3, 5))
        xv, zv = (a - pv * vents) / 2 + (pv - wv) / 2, 2 * t
        if xv < r or zv + pt * (tiers - 1) + hv >= c:
            raise ValueError("the vents leave the flat of the wall")
        for y in (Q(0), b - t):
            for m in range(tiers):
                for i in range(vents):
                    part.box_cut((xv + pv * i, y, zv + pt * m), (wv, t, hv), 2 * (wv + hv) * t - 2 * wv * hv, 4)
    if ports:
        pp = _tidy((b - 2 * r) / ports)
        rp = _tidy(min(pp / 4, c / 6))
        yp, zp = (b - pp * ports) / 2 + pp / 2, c * Q(7, 10)
        for x in (Q(0), a - t):
            for i in range(ports):
                y = yp + pp * i
                part.take(cyl_step(part.name("P"), (x, y, zp), rp, t, axis="+x", mode="cut", target="A"),
                          S.cyl(rp, t, base=(x, y, zp), axis="+x"), PI * rp * rp * t, PI * (2 * rp * t - 2 * rp * rp), 1)
    # feet on the short sides, flush with the bottom, a hole through each
    f, th = _tidy(b / 8), t
    for x in (-f, a):
        for y in (r, b - r - f):
            part.box_join((x, y, 0), (f, f, th), f * th, 4)
            part.hole(x + f / 2, y + f / 2, th, _tidy(f / 5), th)
    bits = ["then hollowed to a wall %s thick with its top face removed" % fmt(t),
            "%d x %d standoffs on its floor, one at a time, at (%s + %s i, %s + %s j) with j the outer loop: a cylinder of "
            "radius %s, %s high, joined, and then a flat-bottomed hole of radius %s, %s deep, drilled in its top"
            % (nx, ny, fmt(x0 + px / 2), fmt(px), fmt(y0 + py / 2), fmt(py), fmt(ro), fmt(ho), fmt(ri), fmt(ho * Q(3, 5)))]
    if ribs:
        bits.append("%d ribs on the floor, boxes %s x %s x %s centred on y = %s, at x = %s + %s i"
                    % (ribs, fmt(wr), fmt(lr), fmt(hr), fmt(b / 2), fmt(x0 + px), fmt(px)))
    if vents:
        bits.append("%d vents through each long wall, boxes %s wide and %s high, their lowest corners at x = %s + %s i and "
                    "z = %s + %s m for i = 0..%d and m = 0..%d"
                    % (vents * tiers, fmt(wv), fmt(hv), fmt(xv), fmt(pv), fmt(zv), fmt(pt), vents - 1, tiers - 1))
    if ports:
        bits.append("%d round ports of radius %s through each short wall along X at y = %s + %s i, z = %s"
                    % (ports, fmt(rp), fmt(yp), fmt(pp), fmt(zp)))
    bits.append("and four feet %s x %s x %s joined to the short walls, flush with the bottom, at y = %s and y = %s, "
                "each with a hole of radius %s through its middle"
                % (fmt(f), fmt(f), fmt(th), fmt(r), fmt(b - r - f), fmt(_tidy(f / 5))))
    text = ("A %s x %s x %s block with a corner at the origin, its four vertical edges rounded with radius %s in one step; "
            % (fmt(a), fmt(b), fmt(c), fmt(r)) + "; ".join(bits) + ".")
    return part.core("part.housing", dict(a=a, b=b, c=c, t=t, r=r, nx=str(nx), ny=str(ny), vents=str(vents),
                                          tiers=str(tiers), ports=str(ports), ribs=str(ribs)), text,
                     {"not hollowed": whole, "nothing in it": empty})
