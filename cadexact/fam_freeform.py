"""Bodies with free-form walls: outlines drawn with Bezier curves, extruded, turned, cut,
hollowed, rounded and written to a file.

About a third of the parts in a large set of real assemblies have a free-form face, most of
them of the kind a cubic outline leaves when it is extruded (docs/DERIVATIONS.md, Free-form
outlines). The curves here are ones whose length is rational as well as their area
(cadexact/bezier.py), so walls, hollowings, rounds and chamfers along them keep a closed form:

  - a wall raised on an outline of length L has area L h, whatever the outline's shape;
  - moving a smooth closed outline inward by t, less than its least radius of curvature, takes
    its area from A to A - L t + pi t^2 and its length from L to L - 2 pi t: an outline turns
    through 2 pi once round;
  - so a cross-section swept along a rim, its centroid a distance d inside the wall, removes
    (its area) x (L - 2 pi d).
"""
from fractions import Fraction as Q

from . import bezier as B
from . import solid as S
from .exact import PI, sqrt, q
from .item import Core, D, P, pick
from .fam_base import family, box_step, cyl_step, box_area, fmt
from .fam_sketch import MERIDIAN, XY, extrude_step, polygon, revolve_step, sketch_plane, wedge

SUB = "freeform"
ONE = {"_scales": ["1"]}
NEW = {"_since": "0.8.0"}


# --- the outlines, for a unit u -----------------------------------------------------------

def _turned(ws):
    """The coefficients ws, then i times them: a quarter turn of w is a half turn of the curve,
    so the outline closes and is its own image under a half turn."""
    end = (-ws[0][1], ws[0][0])
    seq = ws + [end]
    return seq + [(-b, a) for a, b in seq[1:]]


def _pairs(seq):
    return [seq[i:i + 2] for i in range(len(seq) - 1)]


def _mirrored(half):
    """Curves from a point on the axis x = (their start) back to it, and their mirror image."""
    x0 = half[0][0][0]
    return half + [tuple((2 * x0 - p[0], p[1]) for p in reversed(piece)) for piece in reversed(half)]


def _side(start, s):
    """An S-shaped quintic that ends straight along +x from its start, (118/15) s away."""
    return B.curve(start, [(3, 1), (3, -2), (3, 1)], s)


def _shape(shape, u):
    s = 3 * u
    if shape == "oval":
        return B.chain((0, 0), _pairs(_turned([(3, 0), (3, 1)])), s)
    if shape == "long_oval":
        return B.chain((0, 0), _pairs(_turned([(4, -1), (4, 1)])), s / 2)
    if shape == "bean":
        return B.chain((0, 0), _pairs(_turned([(3, 0), (3, -1), (2, 2)])), s)
    if shape == "wavy":
        return B.chain((0, 0), _pairs(_turned([(3, 1), (3, -1), (3, 1), (1, 2)])), s)
    if shape == "egg":
        return _mirrored(B.chain((0, 0), [[(4, 0), (2, 1)], [(2, 1), (0, 5)]], s))
    if shape == "quintic_oval":
        half = [(3, 0), (2, 2), (0, 3)]
        return B.chain((0, 0), [half, [(-b, a) for a, b in half]], 3 * u)
    if shape == "dome":                 # square to its base at both ends
        c = B.curve((20 * u, 0), [(1, 1), (-1, 1)], 30 * u)
        return [((0, 0), (20 * u, 0)), c]
    if shape == "bulb":                 # wider than its base
        c = B.curve((9 * u, 0), [(3, 2), (-3, 2)], 9 * u)
        return [((0, 0), (9 * u, 0)), c]
    if shape == "lens":                 # two curves that meet in two corners
        up = B.curve((33 * u, 0), [(1, 2), (-1, 2)], 9 * u)
        return [B.curve((0, 0), [(2, -1), (2, 1)], 9 * u), up]
    if shape == "wave":                 # a strip between an S and the same S raised
        lo = _side((0, 0), 5 * u)
        up = tuple((x, y + 12 * u) for x, y in lo)
        return [lo, (lo[-1], up[-1]), tuple(reversed(up)), (up[0], lo[0])]
    if shape == "plate":                # a rectangle with one corner run off in a curve
        c = B.curve((20 * u, 0), [(2, 0), (1, 1)], s)
        end = c[-1]
        return [((0, 0), (20 * u, 0)), c, (end, (end[0], 25 * u)), ((end[0], 25 * u), (0, 25 * u)),
                ((0, 25 * u), (0, 0))]
    raise ValueError(shape)


def outline(shape, u):
    return B.closed(_shape(shape, u))


WORDS = {
    "oval": "an oval of four cubic curves", "long_oval": "a long oval of four cubic curves",
    "bean": "a bean of six cubic curves, hollow on two sides", "wavy": "a wavy loop of eight cubic curves",
    "egg": "an egg of four cubic curves", "quintic_oval": "an oval of two quintic curves",
    "dome": "a dome: a cubic curve on a straight base", "bulb": "a bulb: a cubic curve wider than its straight base",
    "lens": "a lens: two cubic curves that meet in two corners",
    "wave": "a strip whose two long sides are one S-shaped quintic curve, one above the other",
    "plate": "a rectangle with one corner run off in a cubic curve",
}
SMOOTH = ("oval", "long_oval", "bean", "wavy", "egg")


def profile(o):
    """The outline as a recipe's profile."""
    segs = []
    for piece in o:
        segs.append({"kind": "line", "to": P(*piece[1])} if len(piece) == 2 else
                    {"kind": "bezier", "control": [P(*p) for p in piece[1:-1]], "to": P(*piece[-1])})
    return {"kind": "outline", "start": P(*o[0][0]), "segments": segs}


def _centre(o):
    """The middle of an outline that is its own image under a half turn."""
    a, b = o[0][0], o[len(o) // 2][0]
    return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2


def _clear(o, p):
    """A lower bound on the distance from the point p to the outline."""
    return S._sqrt_bounds(B.distance2(o, p[0], p[1], p[0], p[1])[0])[0]


def _least_radius(o):
    """The least radius of curvature of a smooth outline of cubics, to the inside, squared
    speeds and all exact: s |w|^4 / (2 w0 x w1) at the point where |w| is least."""
    best = None
    for piece in o:
        d = [(3 * (b[0] - a[0]), 3 * (b[1] - a[1])) for a, b in zip(piece, piece[1:])]
        # P' x P'' is 2 (w0 x w1) s^2 |w|^2 and |P'| is s |w|^2: the radius is |P'|^3 / (P' x P'')
        speed = B._speed(piece)                         # s |w|^2, a quadratic
        turn = 2 * B.cross(d[0], d[1])                  # P' x P'' where t = 0: 2 (w0 x w1) s |w0|^2 s
        if turn <= 0:
            continue                                    # bends the other way: no limit inside
        k = turn / speed[0]                             # 2 (w0 x w1) s
        a, b, c = speed[0] - 2 * speed[1] + speed[2], 2 * (speed[1] - speed[0]), speed[0]
        at = [Q(0), Q(1)] + ([-b / (2 * a)] if a > 0 and 0 < -b / (2 * a) < 1 else [])
        low = min(a * t * t + b * t + c for t in at)
        r = low * low / k
        best = r if best is None or r < best else best
    return best


# =====================================================================================
# extrude
# =====================================================================================

def _extrude_cases():
    out = [dict(shape=s, u="1", h1=h1, h2=h2) for s, h1, h2 in (
        ("oval", "12", "0"), ("dome", "15", "0"), ("wave", "8", "0"), ("lens", "6", "9"))]
    out += [dict(ONE, shape=s, u=u, h1=h1, h2=h2) for s, u, h1, h2 in (
        ("long_oval", "1", "20", "0"), ("bean", "1", "10", "0"), ("wavy", "1", "5", "5"), ("egg", "1", "18", "0"),
        ("quintic_oval", "1", "14", "0"), ("bulb", "2", "7", "0"), ("plate", "1", "4", "0"), ("oval", "0.5", "120", "0"),
        ("wave", "1", "0", "60"), ("lens", "2", "0.5", "0"), ("dome", "3", "2", "1"), ("bean", "2", "90", "0"))]
    return [dict(c, **NEW) for c in out]


def _extruded(o, h1, h2):
    """(volume, area, centroid) of the outline extruded h1 up and h2 down."""
    A, h = B.area(o), h1 + h2
    mx, my = B.first_moments(o)
    return A * h, B.perimeter(o) * h + 2 * A, (mx / A, my / A, (h1 - h2) / 2)


@family("freeform.extrude", SUB, ["u", "h1", "h2"], _extrude_cases(),
        "An outline of Bezier curves, cubic and quintic, alone or with straight sides, extruded on one "
        "side or on both: smooth loops, loops with corners, loops that bend inward. Its walls are the "
        "most common free-form faces there are.")
def freeform_extrude(shape, u, h1, h2):
    o = outline(shape, u)
    v, area, cen = _extruded(o, h1, h2)
    text = "In the plane z = 0, %s (unit %s), extruded%s%s." % (
        WORDS[shape], fmt(u), " %s up" % fmt(h1) if h1 else "",
        (" and" if h1 else "") + " %s down" % fmt(h2) if h2 else "")
    return Core("freeform.extrude", SUB, dict(shape=shape, u=u, h1=h1, h2=h2), text,
                [extrude_step("A", sketch_plane(*XY), profile(o), h1, h2)], ref=S.prism(o, h1 + h2, base=(0, 0, -h2)),
                volume=v, area=area, centroid=cen)


# =====================================================================================
# revolve
# =====================================================================================

TURNED = {
    "nose": "a nose: from the axis out to a straight base, and back to the axis in one cubic curve square to both",
    "vase": "the profile of a vase: a straight base and top and an S-shaped quintic side",
    "tube": "the profile of a tube whose inner and outer walls are one S-shaped quintic curve",
    "oval_ring": "an oval of four cubic curves clear of the axis",
    "egg_ring": "an egg of four cubic curves clear of the axis",
    "bowl": "the profile of a bowl: a quarter curve inside and the same curve moved out and down, closed by two straight ends",
    "dome_ring": "a dome (a cubic curve on a straight side) with its base toward the axis",
}


def _meridian(shape, u):
    """An outline in the half plane: x the distance from the axis, y the height."""
    if shape == "nose":
        c = B.curve((9 * u, 0), [(2, 2), (0, 1)], 9 * u)
        return [((0, 0), (9 * u, 0)), c, (c[-1], (0, 0))]
    if shape in ("vase", "tube"):
        # the S-shaped side stood on end: w times 1 + i turns the curve a quarter and doubles it
        side = B.curve((12 * u, 0), [B.mul(w, (1, 1)) for w in ((3, 1), (3, -2), (3, 1))], Q(5, 2) * u)
        r = Q(3, 2) * u if shape == "tube" else 12 * u
        if shape == "tube":
            inner = tuple((x - r, y) for x, y in side)
            return [(inner[0], side[0]), side, (side[-1], inner[-1]), tuple(reversed(inner))]
        top = (Q(0), side[-1][1])
        return [((0, 0), side[0]), side, (side[-1], top), (top, (0, 0))]
    if shape == "oval_ring":
        return B.moved(_shape("oval", u), 30 * u, 0)
    if shape == "egg_ring":
        return B.moved(_shape("egg", u / 2), 50 * u, 0)
    if shape == "bowl":
        outer = B.curve((6 * u, 0), [(2, 0), (2, 2)], 3 * u)
        inner = tuple((x - 2 * u, y + 2 * u) for x, y in outer)
        return [outer, (outer[-1], inner[-1]), tuple(reversed(inner)), (inner[0], outer[0])]
    if shape == "dome_ring":
        c = B.curve((15 * u, 0), [(1, 0), (0, 2)], 6 * u)
        return [c, (c[-1], c[0])]
    raise ValueError(shape)


def _revolve_cases():
    out = [dict(shape=s, u="1", angle="360") for s in ("nose", "vase", "oval_ring")] + [dict(shape="tube", u="1", angle="90")]
    out += [dict(ONE, shape=s, u=u, angle=a) for s, u, a in (
        ("nose", "2", "180"), ("vase", "1", "270"), ("tube", "1", "360"), ("oval_ring", "1", "135"),
        ("egg_ring", "1", "360"), ("egg_ring", "1", "45"), ("bowl", "1", "360"), ("bowl", "1", "180"),
        ("dome_ring", "1", "360"), ("dome_ring", "1", "90"))]
    return [dict(c, **NEW) for c in out]


def _revolved(o, angle):
    """(volume, area) of the outline turned about x = 0 by `angle` degrees, by Pappus."""
    part = Q(angle) / 360
    v = PI * (2 * B.first_moments(o)[0] * part)
    skin = sum((B.x_moment_of_length(p) for p in o), q(0)) * PI * (2 * part)
    return v, skin if angle == 360 else skin + 2 * B.area(o)


@family("freeform.revolve", SUB, ["u"], _revolve_cases(),
        "An outline of Bezier curves turned about an axis, all the way round or part of it: a nose that "
        "closes on the axis, a vase, a tube of even thickness along the axis's normal, a bowl, and rings "
        "clear of the axis.")
def freeform_revolve(shape, u, angle):
    o = B.closed(_meridian(shape, u))
    v, area = _revolved(o, angle)
    text = ("In the plane y = 0, %s (unit %s), turned %s about Z."
            % (TURNED[shape], fmt(u), "all the way" if angle == 360 else "%s degrees" % fmt(angle)))
    return Core("freeform.revolve", SUB, dict(shape=shape, u=u, angle=angle), text,
                [revolve_step("A", sketch_plane(*MERIDIAN), profile(o), angle)], ref=wedge(S.turn(o), angle),
                volume=v, area=area)


# =====================================================================================
# features with free-form outlines, and features on free-form bodies
# =====================================================================================

def _cut_cases():
    out = [dict(case=c, shape="oval", u="1") for c in ("window", "pocket", "drilled", "halved")]
    out += [dict(ONE, case=c, shape=s, u=u) for c, s, u in (
        ("window", "bean", "1"), ("window", "lens", "1"), ("pocket", "egg", "0.5"), ("pocket", "wave", "0.6"),
        ("boss", "oval", "1"), ("boss", "dome", "1"), ("boss", "wavy", "0.8"), ("drilled", "long_oval", "1"),
        ("halved", "long_oval", "1"), ("refilled", "oval", "1"), ("refilled", "bean", "1"), ("island", "oval", "1"),
        ("stepped", "oval", "1"), ("six_pockets", "oval", "0.4"), ("common", "long_oval", "1"), ("mirrored", "dome", "1"),
        ("mirrored", "bulb", "2"))]
    return [dict(c, a="90" if c["case"] == "six_pockets" else "80", b="60", c="20", **NEW) for c in out]


def _shrunk(o, k):
    """The outline drawn k times its size about its middle."""
    cx, cy = _centre(o)
    return tuple(tuple((cx + k * (x - cx), cy + k * (y - cy)) for x, y in piece) for piece in o)


def _amid(o, x, y):
    """The outline moved so that the box of its control points is centred on (x, y)."""
    xs, ys = [p[0] for c in o for p in c], [p[1] for c in o for p in c]
    return B.moved(o, x - (min(xs) + max(xs)) / 2, y - (min(ys) + max(ys)) / 2)


def _flipped(o):
    """The outline's mirror image in the line y = 0."""
    return B.closed([tuple((x, -y) for x, y in reversed(piece)) for piece in reversed(o)])


def _inside(o, x0, y0, x1, y1):
    """Refuses an outline that does not lie clear inside the rectangle."""
    X0, Y0, X1, Y1 = B.hull_box(o)
    if not (x0 < X0 and y0 < Y0 and X1 < x1 and Y1 < y1):
        raise ValueError("the outline reaches the edge of the block")


@family("freeform.cut", SUB, ["u", "a", "b", "c"], _cut_cases(),
        "Free-form outlines as features, and features on free-form bodies: windows, pockets and bosses on a "
        "block, a window filled again by the plug that fits it (every wall coincident with a free-form "
        "wall), an island in a pocket, a stepped window, six pockets in two rows, a free-form body "
        "drilled, cut in half, cut out of a block, and joined to its mirror image.")
def freeform_cut(case, shape, u, a, b, c):
    params = dict(case=case, shape=shape, u=u, a=a, b=b, c=c)
    what = "%s (unit %s)" % (WORDS[shape], fmt(u))
    block = [box_step("A", (0, 0, 0), (a, b, c))]
    solid, vb, ab = S.box((0, 0, 0), (a, b, c)), q(a * b * c), q(box_area(a, b, c))
    host = "A %s x %s x %s block with a corner at the origin; " % (fmt(a), fmt(b), fmt(c))
    top = sketch_plane((0, 0, c))

    def core(text, build, ref, v, area, **kw):
        return Core("freeform.cut", SUB, params, text, build, ref=ref, volume=v, area=area, **kw)

    def cut(name, o, d, plane=top):
        return extrude_step(name, plane, profile(o), 0, d, mode="cut", target="A")

    if case in ("window", "pocket", "boss", "refilled", "island", "stepped"):
        o = _amid(outline(shape, u), a / 2, b / 2)
        _inside(o, 0, 0, a, b)
        A, L = B.area(o), B.perimeter(o)
    if case == "window":
        return core(host + "%s, in the middle of its top, cut through it." % what, block + [cut("W", o, c)],
                    S.diff(solid, S.prism(o, c)), vb - A * c, ab - 2 * A + L * c, traps={"no_feature": vb})
    if case == "pocket":
        d = c / 2
        return core(host + "%s, in the middle of its top, cut %s deep." % (what, fmt(d)), block + [cut("W", o, d)],
                    S.diff(solid, S.prism(o, d, base=(0, 0, c - d))), vb - A * d, ab + L * d, traps={"no_feature": vb})
    if case == "boss":
        d = c / 4
        return core(host + "%s, in the middle of its top, extruded %s up and joined." % (what, fmt(d)),
                    block + [extrude_step("W", top, profile(o), d, mode="join", target="A")],
                    S.union(solid, S.prism(o, d, base=(0, 0, c))), vb + A * d, ab + L * d, traps={"no_feature": vb})
    if case == "refilled":
        return core(host + "%s, in the middle of its top, cut through it, and the same outline extruded over the "
                    "same height and joined: the block again, whole." % what,
                    block + [cut("W", o, c), extrude_step("F", top, profile(o), 0, c, mode="join", target="A")],
                    solid, vb, ab, klass="degenerate", traps={"not filled": vb - A * c})
    if case == "island":
        i, d = _shrunk(o, Q(1, 2)), c / 2
        return core(host + "%s, in the middle of its top, cut %s deep; and the same outline at half its size about "
                    "its middle extruded from the pocket's floor to the block's top and joined." % (what, fmt(d)),
                    block + [cut("W", o, d), extrude_step("I", sketch_plane((0, 0, c - d)), profile(i), d, mode="join", target="A")],
                    S.union(S.diff(solid, S.prism(o, d, base=(0, 0, c - d))), S.prism(i, d, base=(0, 0, c - d))),
                    vb - A * d * Q(3, 4), ab + L * d * Q(3, 2), traps={"no island": vb - A * d})
    if case == "stepped":
        i, d = _shrunk(o, Q(4, 5)), c / 4
        return core(host + "%s, in the middle of its top, cut %s deep, and the same outline at four fifths of its size "
                    "about its middle cut through what is left." % (what, fmt(d)),
                    block + [cut("W", o, d), cut("I", i, c - d, sketch_plane((0, 0, c - d)))],
                    S.diff(solid, S.union(S.prism(o, d, base=(0, 0, c - d)), S.prism(i, c - d))),
                    vb - A * d - A * Q(16, 25) * (c - d), ab + L * d + L * Q(4, 5) * (c - d) - 2 * A * Q(16, 25),
                    traps={"no step": vb - A * d})
    if case == "six_pockets":
        d, build, tools = c / 2, list(block), []
        for k, (i, j) in enumerate((i, j) for j in range(2) for i in range(3)):
            o = _amid(outline(shape, u), a * (2 * i + 1) / 6, b * (2 * j + 1) / 4)
            _inside(o, a * i / 3, b * j / 2, a * (i + 1) / 3, b * (j + 1) / 2)
            build.append(cut("W%d" % k, o, d))
            tools.append(S.prism(o, d, base=(0, 0, c - d)))
        A, L = B.area(o), B.perimeter(o)
        return core(host + "%s cut %s deep into its top six times, one step at a time, in the middle of each cell of "
                    "a grid of 3 x 2." % (what, fmt(d)), build, S.diff(solid, S.union(*tools)), vb - 6 * A * d,
                    ab + 6 * L * d, traps={"one pocket missing": vb - 5 * A * d})
    o = outline(shape, u)
    A, L = B.area(o), B.perimeter(o)
    body = [extrude_step("A", sketch_plane(*XY), profile(o), c)]
    full, vo, ao = S.prism(o, c), q(A * c), L * c + 2 * A
    grown = "In the plane z = 0, %s, extruded %s up; " % (what, fmt(c))
    if case == "drilled":
        cx, cy = _centre(o)
        r = 4 * u
        if _clear(o, (cx, cy)) <= r:
            raise ValueError("the hole reaches the wall")
        return core(grown + "a hole of radius %s cut through it along Z, in its middle at (%s, %s)." % (fmt(r), fmt(cx), fmt(cy)),
                    body + [cyl_step("H", (cx, cy, 0), r, c, mode="cut", target="A")],
                    S.diff(full, S.cyl(r, c, base=(cx, cy, 0))), vo - PI * r * r * c, ao - PI * 2 * r * r + PI * 2 * r * c,
                    traps={"no_feature": vo})
    if case == "halved":
        # the half turn takes the first curve's middle to the third's: the line through both
        # passes through the centre and halves the area and the length
        p1, p2 = B.middle(o[0]), B.middle(o[len(o) // 2])
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        far = [(p1[0] - dx, p1[1] - dy), (p2[0] + dx, p2[1] + dy)]
        side = [(x + 2 * dy, y - 2 * dx) for x, y in reversed(far)]
        tool = [far[1], far[0], side[1], side[0]]
        if sum(B.cross(m, n) for m, n in zip(tool, tool[1:] + tool[:1])) < 0:
            tool.reverse()
        n = (dy, -dx)
        chord = sqrt(dx * dx + dy * dy)
        return core(grown + "then a rectangle with one side on the line through (%s, %s) and (%s, %s), which passes through "
                    "its middle, cut from it: one half is left." % (fmt(p1[0]), fmt(p1[1]), fmt(p2[0]), fmt(p2[1])),
                    body + [extrude_step("T", sketch_plane(*XY), polygon(*tool), c, mode="cut", target="A")],
                    S.inter(full, S.half((n[0], n[1], 0), n[0] * p1[0] + n[1] * p1[1])), vo / 2, ao / 2 + chord * c,
                    traps={"no_feature": vo})
    if case == "common":
        o = _amid(o, a / 2, b / 2)
        _inside(o, 0, 0, a, b)
        return core(host + "%s, in the middle of its top, extruded %s down to %s below its bottom face; what the two "
                    "share is kept." % (what, fmt(2 * c), fmt(c)),
                    block + [extrude_step("W", top, profile(o), 0, 2 * c, mode="intersect", target="A")],
                    S.prism(o, c), vo, ao, traps={"no_feature": vb})
    if case == "mirrored":
        w = o[0][1][0]                                  # the straight base, on y = 0 from x = 0
        return core(grown + "then joined to its mirror image in the plane y = 0, where its straight side lies.",
                    body + [{"op": "mirror", "body": "A", "plane": {"point": P(0, 0, 0), "normal": P(0, 1, 0)}, "join": True}],
                    S.union(full, S.prism(_flipped(o), c)),
                    2 * vo, 2 * ao - 2 * w * c, traps={"not mirrored": vo})
    raise ValueError(case)


# =====================================================================================
# hollowing, rounding and chamfering along a free-form wall
# =====================================================================================

def _blend_cases():
    out = [dict(case=c, shape="oval", u="1", h="20", r=r) for c, r in (("shell", "2"), ("round", "3"), ("chamfer", "2"))]
    out += [dict(ONE, case=c, shape=s, u=u, h=h, r=r) for c, s, u, h, r in (
        ("shell", "egg", "0.5", "15", "1"), ("shell", "bean", "1", "12", "1"), ("shell", "long_oval", "1", "30", "0.5"),
        ("round", "egg", "0.5", "15", "1.5"), ("round", "bean", "1", "12", "1"), ("round", "long_oval", "1", "8", "1"),
        ("chamfer", "egg", "0.5", "15", "1.5"), ("chamfer", "bean", "1", "12", "1"),
        ("round_both", "oval", "1", "10", "2"), ("round_both", "long_oval", "1", "25", "1"),
        ("mouth", "oval", "1", "10", "3"), ("mouth", "egg", "0.5", "10", "1.5"))]
    return [dict(c, **NEW) for c in out]


@family("freeform.blend", SUB, ["u", "h", "r"], _blend_cases(),
        "A smooth free-form loop extruded, then hollowed with its top open, or its rim rounded or "
        "chamfered, at the top or at both ends; and the mouth of a free-form hole rounded. The "
        "offset, the round and the chamfer of such a wall are surfaces with no simple form of their "
        "own, and their volumes are exact all the same.")
def freeform_blend(case, shape, u, h, r):
    if shape not in SMOOTH:
        raise ValueError("the outline has corners")
    o = outline(shape, u)
    if _least_radius(o) <= r:
        raise ValueError("the wall bends tighter than %s" % r)
    A, L = q(B.area(o)), B.perimeter(o)
    params = dict(case=case, shape=shape, u=u, h=h, r=r)
    x0, y0, x1, y1 = B.hull_box(o)

    def rims(o, z, near=None):
        """A pick in the middle of each curve round the rim at height z; `near` a box whose
        edges are other edges of the body."""
        out = []
        for k, piece in enumerate(o):
            p = B.middle(piece)
            rest = min(B.distance2((other,), p[0], p[1], p[0], p[1])[0] for j, other in enumerate(o) if j != k)
            out.append(pick((p[0], p[1], z), min([S._sqrt_bounds(rest)[0], h] + ([] if near is None else [
                p[0] - near[0], p[1] - near[1], near[2] - p[0], near[3] - p[1]]))))
        return out

    def removed(off, sign=1):
        """A cross-section (area, first moment about the wall) taken off all along the rim, on the
        inside of the outline (sign 1) or the outside (-1)."""
        return L * off[0] - PI * 2 * sign * off[1]
    corner = (r * r * (1 - PI / 4), r ** 3 * (Q(5, 6) - PI / 4))       # a square less a quarter disc
    # the round's own area: r dtheta swept at a depth r (1 - cos theta) inside the wall
    skin = lambda sign: L * (PI * r / 2) - PI * 2 * sign * r * r * (PI / 2 - 1)     # noqa: E731
    inward = lambda d: (A - L * d + PI * d * d, L - PI * 2 * d)                       # noqa: E731
    body = [extrude_step("A", sketch_plane(*XY), profile(o), h)]
    text = "In the plane z = 0, %s (unit %s), extruded %s up; " % (WORDS[shape], fmt(u), fmt(h))
    v0, a0 = A * h, 2 * A + L * h

    def core(text, build, ref, v, area, before):
        return Core("freeform.blend", SUB, params, text, build, ref=ref, volume=v, area=area, traps={"no_feature": before})
    if case == "shell":
        t = r                                           # the wall
        m = B.first_moments(o)
        mid = tuple(Q(round(v / B.area(o) / u), 1) * u for v in m)      # near the middle, a short decimal
        Ai, Li = inward(t)
        face = pick((mid[0], mid[1], h), min(_clear(o, mid), h))
        return core(text + "then hollowed to a wall %s thick, its top face removed." % fmt(t),
                    body + [{"op": "shell", "body": "A", "open": [face], "t": D(t)}],
                    S.diff(S.prism(o, h), S.rim(o, h, "inset", t, base=(0, 0, t))),
                    v0 - Ai * (h - t), a0 + Li * (h - t), v0)
    if case in ("round", "round_both"):
        At, _ = inward(r)
        n = 2 if case == "round_both" else 1
        edges = rims(o, h) + (rims(o, 0) if n == 2 else [])
        ref = S.rim(o, h, "round", r)
        if n == 2:
            half = S.rim(o, h / 2, "round", r)
            ref = S.union(S.place(half, (0, 0, h / 2)),
                          S.place(S.rim(_flipped(o), h / 2, "round", r), (0, 0, h / 2), S.rot_axis("x", -1, 0)))
        return core(text + "then the edges round its %s rounded with radius %s in one step."
                    % ("top" if n == 1 else "top and its bottom", fmt(r)),
                    body + [{"op": "fillet", "body": "A", "edges": edges, "r": D(r)}], ref,
                    v0 - n * removed(corner), (2 - n) * A + n * At + L * (h - n * r) + n * skin(1), v0)
    if case == "chamfer":
        At, _ = inward(r)
        tri = (r * r / 2, r ** 3 / 6)
        return core(text + "then the edges round its top chamfered by %s on both faces in one step." % fmt(r),
                    body + [{"op": "chamfer", "body": "A", "edges": rims(o, h), "d1": D(r), "d2": D(r)}],
                    S.rim(o, h, "chamfer", r), v0 - removed(tri),
                    A + At + L * (h - r) + sqrt(2) * (L * r - PI * r * r), v0)
    if case == "mouth":
        e = 5 * u + r                                   # the block's margin round the hole
        lo, size = (x0 - e, y0 - e, 0), (x1 - x0 + 2 * e, y1 - y0 + 2 * e, h)
        lo = tuple(Q(D(v)) for v in lo)
        solid = S.box(lo, tuple(p + s for p, s in zip(lo, size)))
        vb = size[0] * size[1] * h
        through = vb - A * h
        out = A + L * r + PI * r * r                    # the mouth, r wider than the hole all round
        return core("A %s x %s x %s block with its lowest corner at (%s); %s (unit %s) cut through it along Z; then the "
                    "edges round the hole's top rounded with radius %s in one step."
                    % (tuple(map(fmt, size)) + (", ".join(map(fmt, lo)), WORDS[shape], fmt(u), fmt(r))),
                    [box_step("A", lo, size), extrude_step("W", sketch_plane((0, 0, h)), profile(o), 0, h, mode="cut", target="A"),
                     {"op": "fillet", "body": "A", "edges": rims(o, h, lo[:2] + (lo[0] + size[0], lo[1] + size[1])), "r": D(r)}],
                    S.diff(solid, S.rim(o, h, "flare", r)), through - removed(corner, -1),
                    box_area(*size) - A - out + L * (h - r) + skin(-1), through)
    raise ValueError(case)


# =====================================================================================
# written to a file and read back
# =====================================================================================

@family("freeform.step", SUB, ["u"],
        [dict(body=b, u="1", **NEW) for b in ("oval", "nose", "drilled", "shell")]
        + [dict(ONE, body=b, u="1", **NEW) for b in ("wave", "lens", "bean", "vase", "tube", "bowl", "window", "stepped",
                                                     "round", "chamfer")],
        "Free-form bodies of the families above written to one STEP file and read back: extruded "
        "and turned curves, a window, a stepped window, a drilled body, a hollowed one, a rounded and a "
        "chamfered one.", label="application")
def freeform_step(body, u):
    if body in ("oval", "wave", "lens", "bean"):
        c = freeform_extrude(body, u, 10 * u, Q(0))
    elif body in ("nose", "vase", "tube", "bowl"):
        c = freeform_revolve(body, u, Q(360))
    elif body in ("drilled", "window", "stepped"):
        c = freeform_cut(body, "oval", u, 80 * u, 60 * u, 20 * u)
    else:
        c = freeform_blend(body, "oval", u, 20 * u, 2 * u)
    return Core("freeform.step", SUB, dict(body=body, u=u), c.brief, c.build + [{"op": "roundtrip", "format": "step"}], c.klass, ref=c.ref,
                volume=c.volume, area=c.area, centroid=c.centroid, traps=c.traps)
