"""Angled work: holes, bosses, pockets and pads whose axis is not square to the face they
are on.

About one part in eight of a large set of real assemblies has a flat face at an angle to
its main one, and holes drilled on a slant come with them. The direction d of a feature is
a unit vector whose components are short decimals (from the 3-4-5 triangle and its
multiples), so the recipe says exactly where it points. Its closed form rests on one fact:
a prism or a cylinder cut off by a slanting plane holds as much, and has as much wall, as
the straight one whose length is taken along the axis through the middle of its section.
docs/DERIVATIONS.md ("Angled work") has the argument for every family.
"""
from fractions import Fraction as Q

from . import bezier as B
from . import solid as S
from .exact import PI, sqrt, q
from .item import Core, D, P
from .fam_base import family, box_step, cyl_step, box_area, fmt, rational_sqrt
from .fam_freeform import outline, profile
from .fam_sketch import extrude_step, polygon, rect

SUB = "angled"
BASE = dict(a="60", b="40", c="25")
# (sine, cosine) of the lean from the face's own normal: the 3-4-5 angle times five, less a
# half turn (4.35 degrees), twice (16.26), four times (32.52), once (36.87), six times
# (48.81) and its complements
LEAN = {"4": ("0.07584", "0.99712"), "16": ("0.28", "0.96"), "33": ("0.5376", "0.8432"), "37": ("0.6", "0.8"),
        "49": ("0.752192", "0.658944"), "53": ("0.8", "0.6")}
# (cosine, sine) of the way it leans, seen from above
HEAD = {"0": ("1", "0"), "37": ("0.8", "0.6"), "90": ("0", "1"), "127": ("-0.6", "0.8"), "180": ("-1", "0"),
        "196": ("-0.96", "-0.28"), "307": ("0.6", "-0.8")}


def _turn(lean, head):
    """(the rotation that takes +Z to the direction, and +X to the way it leans down)."""
    s, c = map(Q, LEAN[lean])
    u, v = map(Q, HEAD[head])
    return S.matmul(S.rot_axis("z", u, v), S.rot_axis("y", c, s))


def _col(M, k):
    return tuple(M[i][k] for i in range(3))


def _along(p, d, t):
    return tuple(x + y * t for x, y in zip(p, d))


def _tool(r, h, base, M):
    return S.place(S.cyl(r, h), base, M)


def _clear(p, reach, a, b):
    """The section round p stays inside the a x b face."""
    if not (reach < p[0] < a - reach and reach < p[1] < b - reach):
        raise ValueError("the feature leaves its face")


def _up(v):
    """v rounded up to a whole number of quarters of its leading digit: a short decimal."""
    step = Q(1)
    while step > v:
        step /= 10
    while step * 10 <= v:
        step *= 10
    step /= 4
    return step * (-(-v // step))


def _lean_words(d):
    return "along (%s)" % ", ".join(P(*d))


def _block(a, b, c):
    return box_step("A", (0, 0, 0), (a, b, c)), "A %s x %s x %s block with a corner at the origin" % (fmt(a), fmt(b), fmt(c))


# =====================================================================================
# a slanted hole right through, plain or counterbored
# =====================================================================================

def _holes(rows, keys):
    return [dict(BASE, **{k: v for k, v in zip(keys, row) if v is not None}) for row in rows]


@family("angle.hole", SUB, ["a", "b", "c", "x", "y", "r", "R", "e"],
        _holes([("33", "0", "40", "20", "5"), ("4", "0", "30", "20", "5"), ("16", "90", "30", "25", "4"),
                ("37", "37", "40", "28", "4"), ("49", "0", "45", "20", "4"), ("53", "0", "48", "20", "3"),
                ("33", "180", "18", "20", "6"), ("37", "307", "40", "10", "2.5"), ("49", "196", "12", "10", "1"),
                ("16", "0", "35", "20", "5", "9", "6"), ("33", "0", "40", "20", "3", "6", "8"),
                ("37", "0", "42", "20", "3", "5", "10"), ("4", "127", "30", "20", "4", "8", "3"),
                ("49", "0", "44", "20", "2", "4", "12"), ("37", "90", "30", "29", "2.5", "5", "8")],
               ("lean", "head", "x", "y", "r", "R", "e")),
        "A block with a hole right through it that leans 4 to 53 degrees from the square: it opens in an "
        "ellipse on both faces. Some have a counterbore on the same slanted axis, whose floor is square to "
        "the axis and not to the face.")
def angle_hole(a, b, c, lean, head, x, y, r, R=None, e=None):
    lean, head = str(lean), str(head)
    M = _turn(lean, head)
    d = _col(M, 2)
    cz, sz = Q(LEAN[lean][1]), Q(LEAN[lean][0])
    m = (x, y, c)
    n = c / cz                                          # the axis inside the block
    wide = R if R is not None else r
    out = _up(wide * sz / cz + wide)                    # how far each tool starts clear of the block
    _clear(m, wide / cz, a, b)
    _clear(_along(m, d, -n), r / cz, a, b)
    down = _up(n + out)
    base = _along(m, d, -down)
    blk, text = _block(a, b, c)
    build = [blk, cyl_step("H", base, r, down + out, axis=d, mode="cut", target="A")]
    tool = _tool(r, down + out, base, M)
    vol, area = PI * r * r * n, PI * (2 * r * n - 2 * r * r / cz)
    v0 = a * b * c
    stages = [v0, v0 - vol]
    traps = {"length taken square to the face": v0 - PI * r * r * c}
    text += "; then a hole of radius %s cut right through it %s, its axis through (%s)" % (
        fmt(r), _lean_words(d), ", ".join(P(*m)))
    params = dict(a=a, b=b, c=c, lean=lean, head=head, x=x, y=y, r=r)
    if R is not None:
        if not (e * cz > R * sz and e * cz + R * sz < c):
            raise ValueError("the counterbore's floor leaves the block")
        params.update(R=R, e=e)
        at = _along(m, d, -e)
        build.append(cyl_step("K", at, R, e + out, axis=d, mode="cut", target="A"))
        tool = S.union(tool, _tool(R, e + out, at, M))
        vol = PI * (r * r * (n - e) + R * R * e)
        area = PI * (2 * r * (n - e) + 2 * R * e + R * R - r * r - R * R / cz - r * r / cz)
        stages.append(v0 - vol)
        text += "; then a counterbore of radius %s on the same axis, %s deep measured along it" % (fmt(R), fmt(e))
    return Core("angle.hole", SUB, params, text + ".", build, ref=S.diff(S.box((0, 0, 0), (a, b, c)), tool),
                volume=v0 - vol, area=box_area(a, b, c) + area, bbox=((0, 0, 0), (a, b, c)), stages=stages, traps=traps)


# =====================================================================================
# a slanted hole with a flat bottom
# =====================================================================================

@family("angle.blind", SUB, ["a", "b", "c", "x", "y", "r", "n"],
        _holes([("33", "0", "25", "20", "5", "15"), ("4", "0", "30", "20", "5", "12"), ("16", "90", "30", "15", "6", "18"),
                ("37", "37", "25", "18", "4", "12"), ("49", "0", "25", "20", "4", "14"), ("53", "0", "25", "20", "3", "20"),
                ("33", "180", "40", "20", "8", "16"), ("37", "307", "35", "15", "3", "25"), ("49", "196", "20", "15", "2", "20"),
                ("53", "0", "20", "20", "6", "8.5"), ("16", "127", "35", "20", "10", "10"), ("49", "0", "40", "20", "1", "30")],
               ("lean", "head", "x", "y", "r", "n")),
        "A block with a flat-bottomed hole that leans 4 to 53 degrees from the square. Its depth is measured "
        "along the axis, its floor is square to the axis, and one side of its wall is longer than the other.")
def angle_blind(a, b, c, lean, head, x, y, r, n):
    lean, head = str(lean), str(head)
    M = _turn(lean, head)
    d = _col(M, 2)
    cz, sz = Q(LEAN[lean][1]), Q(LEAN[lean][0])
    m = (x, y, c)
    _clear(m, r / cz, a, b)
    at = _along(m, d, -n)
    _clear(at, r, a, b)
    if not (n * cz > r * sz and n * cz + r * sz < c):
        raise ValueError("the hole's floor leaves the block")
    out = _up(r * sz / cz + r)
    blk, text = _block(a, b, c)
    v0 = a * b * c
    vol = PI * r * r * n
    text += ("; then a flat-bottomed hole of radius %s cut into its top %s, its axis through (%s), %s deep measured "
             "along the axis." % (fmt(r), _lean_words(d), ", ".join(P(*m)), fmt(n)))
    return Core("angle.blind", SUB, dict(a=a, b=b, c=c, lean=lean, head=head, x=x, y=y, r=r, n=n), text,
                [blk, cyl_step("H", at, r, n + out, axis=d, mode="cut", target="A")],
                ref=S.diff(S.box((0, 0, 0), (a, b, c)), _tool(r, n + out, at, M)), volume=v0 - vol,
                area=box_area(a, b, c) + PI * (2 * r * n + r * r - r * r / cz), bbox=((0, 0, 0), (a, b, c)),
                stages=[v0, v0 - vol], traps={"depth taken square to the face": v0 - vol / cz})


# =====================================================================================
# a slanted boss, plain or with a hole down it
# =====================================================================================

@family("angle.boss", SUB, ["a", "b", "c", "x", "y", "r", "n", "ri", "k"],
        _holes([("33", "0", "25", "20", "6", "20"), ("4", "0", "30", "20", "8", "15"), ("16", "90", "30", "15", "5", "30"),
                ("37", "37", "25", "15", "6", "15"), ("49", "0", "25", "20", "5", "20"), ("53", "0", "25", "20", "4", "25"),
                ("33", "180", "35", "20", "10", "18"), ("49", "196", "40", "22", "3", "40"),
                ("16", "0", "25", "20", "8", "20", "4", "12"), ("33", "0", "25", "20", "8", "20", "5", "14"),
                ("37", "307", "25", "25", "6", "18", "3", "30"), ("49", "0", "25", "20", "6", "22", "2.5", "10"),
                ("4", "127", "30", "18", "10", "12", "6", "20"), ("53", "0", "28", "20", "5", "20", "2", "32")],
               ("lean", "head", "x", "y", "r", "n", "ri", "k")),
        "A block with a round boss on its top that leans 4 to 53 degrees from the square, sunk into the block "
        "so that all of its foot is inside. Some have a flat-bottomed hole down the boss's own axis, "
        "and some of those run on into the block.")
def angle_boss(a, b, c, lean, head, x, y, r, n, ri=None, k=None):
    lean, head = str(lean), str(head)
    M = _turn(lean, head)
    d = _col(M, 2)
    cz, sz = Q(LEAN[lean][1]), Q(LEAN[lean][0])
    m = (x, y, c)
    _clear(m, r / cz, a, b)
    sunk = _up(r * sz / cz + r / 4)                     # deep enough to bury the foot
    base = _along(m, d, -sunk)
    _clear(base, r, a, b)
    if not (sunk * cz + r * sz < c and n * cz > r * sz):
        raise ValueError("the boss's ends leave their places")
    blk, text = _block(a, b, c)
    v0 = a * b * c
    vol = PI * r * r * n
    area = PI * (2 * r * n + r * r - r * r / cz)
    build = [blk, cyl_step("B", base, r, sunk + n, axis=d, mode="join", target="A")]
    ref = S.union(S.box((0, 0, 0), (a, b, c)), _tool(r, sunk + n, base, M))
    stages = [v0, v0 + vol]
    text += ("; then a round boss of radius %s joined to its top, leaning %s: its axis goes through (%s), and it runs "
             "from %s below that point, inside the block, to %s above it, both measured along the axis"
             % (fmt(r), _lean_words(d), ", ".join(P(*m)), fmt(sunk), fmt(n)))
    params = dict(a=a, b=b, c=c, lean=lean, head=head, x=x, y=y, r=r, n=n)
    if ri is not None:
        # a flat-bottomed hole from the boss's end; past the block's top it is still inside material
        at = _along(m, d, n - k)
        if k > n and not ((k - n) * cz + ri * sz < c and ri < at[0] < a - ri and ri < at[1] < b - ri):
            raise ValueError("the hole leaves the block")
        params.update(ri=ri, k=k)
        build.append(cyl_step("H", at, ri, k, axis=d, mode="cut", target="A"))
        ref = S.diff(ref, _tool(ri, k, at, M))
        vol -= PI * ri * ri * k
        area += PI * 2 * ri * k
        stages.append(v0 + vol)
        text += "; then a flat-bottomed hole of radius %s down the boss's axis from its end, %s deep" % (fmt(ri), fmt(k))
    return Core("angle.boss", SUB, params, text + ".", build, ref=ref, volume=v0 + vol,
                area=box_area(a, b, c) + area, stages=stages,
                traps={"length taken square to the face": v0 + vol + PI * r * r * n * (1 / cz - 1)})


# =====================================================================================
# a pocket or a pad drawn on a slanted plane
# =====================================================================================

def _shape(kind, w, l):
    """(the profile's step form, its solid outline, area, perimeter, half its reach along x and
    along y), centred on the sketch's origin."""
    if kind == "rect":
        o = ((((-w / 2, -l / 2), (w / 2, -l / 2))), ((w / 2, -l / 2), (w / 2, l / 2)),
             ((w / 2, l / 2), (-w / 2, l / 2)), ((-w / 2, l / 2), (-w / 2, -l / 2)))
        return rect(-w / 2, -l / 2, w / 2, l / 2), o, w * l, 2 * (w + l), w / 2, l / 2
    if kind == "hex":                                   # a six-sided outline, w across its points along x
        pts = [(-w / 2, 0), (-w / 4, -l / 2), (w / 4, -l / 2), (w / 2, 0), (w / 4, l / 2), (-w / 4, l / 2)]
        o = tuple((pts[i], pts[(i + 1) % 6]) for i in range(6))
        return (polygon(*pts), o, w * l * Q(3, 4), w + 4 * sqrt(w * w / 16 + l * l / 4), w / 2, l / 2)
    o = outline("oval", w / 80)
    xs, ys = [p[0] for c in o for p in c], [p[1] for c in o for p in c]
    o = B.moved(o, -(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2)
    return profile(o), o, B.area(o), B.perimeter(o), (max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2


SHAPE_WORDS = {"rect": "a rectangle %s along the sketch's x and %s along its y",
               "hex": "a six-sided outline %s across its points along the sketch's x and %s across its flats, its top and "
                      "bottom sides half that length",
               "oval": "an oval of four cubic curves (its control points are in the recipe; it is drawn in a box %s by %s)"}


def _drawn(fam, a, b, c, lean, head, x, y, shape, w, l, n, join):
    lean, head = str(lean), str(head)
    M = _turn(lean, head)
    d, ex = _col(M, 2), _col(M, 0)
    cz, sz = Q(LEAN[lean][1]), Q(LEAN[lean][0])
    m = (x, y, c)
    prof, o, A, L, hx, hy = _shape(shape, w, l)
    reach = hx / cz + hy
    _clear(m, reach, a, b)
    ends = hx * sz
    if join:
        near = _up(hx * sz / cz + hx / 4)               # how far the foot is sunk
        low = _along(m, d, -near)
        if not (near * cz + ends < c and n * cz > ends):
            raise ValueError("the pad's ends leave their places")
        at, span = low, near + n
        step = extrude_step("F", {"point": P(*low), "x": P(*ex), "normal": P(*d)}, prof, span, mode="join", target="A")
    else:
        near = _up(hx * sz / cz + hx)                   # how far outside the sketch is
        if not (n * cz > ends and n * cz + ends < c):
            raise ValueError("the pocket's floor leaves the block")
        low, at, span = _along(m, d, -n), _along(m, d, near), near + n
        step = extrude_step("F", {"point": P(*at), "x": P(*ex), "normal": P(*d)}, prof, 0, span, mode="cut", target="A")
    if not all(hx + hy < v < s - hx - hy for v, s in zip(low, (a, b))):
        raise ValueError("the far end leaves the block")
    tool = S.place(S.prism(o, span), low, M)
    blk, text = _block(a, b, c)
    v0, vol = a * b * c, A * n
    say = SHAPE_WORDS[shape] % (fmt(2 * hx), fmt(2 * hy))
    text += ("; then, in a sketch plane through (%s) with its x along (%s) and its normal along (%s), %s, centred on that "
             "point and %s"
             % (", ".join(P(*at)), ", ".join(P(*ex)), ", ".join(P(*d)), say,
                "pushed %s along the normal and joined: it starts inside the block and leaves it through the top" % fmt(span)
                if join else "cut %s deep against the normal: it starts outside the block and goes in through the top" % fmt(span)))
    sign = 1 if join else -1
    box = S.box((0, 0, 0), (a, b, c))
    return Core(fam, SUB, dict(a=a, b=b, c=c, lean=lean, head=head, x=x, y=y, shape=shape, w=w, l=l, n=n), text + ".",
                [blk, step], ref=S.union(box, tool) if join else S.diff(box, tool), volume=v0 + sign * vol,
                area=q(box_area(a, b, c)) + L * n + A - A / cz, stages=[v0, v0 + sign * vol],
                bbox=None if join else ((0, 0, 0), (a, b, c)),
                traps={"length taken square to the face": v0 + sign * vol / cz})


_PLATE = dict(a="100", b="80", c="30")


def _sketches(rows):
    return [dict(_PLATE, **dict(zip(("lean", "head", "x", "y", "shape", "w", "l", "n"), r))) for r in rows]


@family("angle.pocket", SUB, ["a", "b", "c", "x", "y", "w", "l", "n"],
        _sketches([("33", "0", "40", "40", "rect", "20", "12", "16"), ("4", "0", "50", "40", "rect", "30", "20", "10"),
                   ("16", "90", "50", "35", "rect", "20", "30", "15"), ("37", "37", "40", "35", "rect", "12", "8", "14"),
                   ("49", "0", "45", "40", "rect", "10", "20", "15"), ("53", "0", "45", "40", "rect", "8", "16", "18"),
                   ("16", "0", "45", "40", "hex", "24", "16", "14"), ("33", "180", "55", "40", "hex", "16", "12", "20"),
                   ("37", "307", "42", "45", "hex", "12", "10", "15"), ("49", "0", "45", "40", "hex", "8", "8", "20"),
                   ("16", "0", "45", "40", "oval", "20", "0", "15"), ("33", "90", "50", "35", "oval", "16", "0", "14"),
                   ("37", "0", "42", "40", "oval", "16", "0", "16")]),
        "A block with a pocket drawn on a plane that leans 4 to 53 degrees and cut in square to that plane: a "
        "rectangle, a six-sided outline or an oval of cubic curves. Its walls are square to its floor and "
        "neither is square to the block.")
def angle_pocket(a, b, c, lean, head, x, y, shape, w, l, n):
    return _drawn("angle.pocket", a, b, c, lean, head, x, y, shape, w, l, n, False)


@family("angle.pad", SUB, ["a", "b", "c", "x", "y", "w", "l", "n"],
        _sketches([("33", "0", "40", "40", "rect", "20", "12", "20"), ("4", "0", "50", "40", "rect", "30", "20", "10"),
                   ("16", "90", "50", "35", "rect", "20", "30", "25"), ("37", "37", "40", "35", "rect", "12", "8", "18"),
                   ("49", "0", "45", "40", "rect", "10", "20", "30"), ("53", "0", "45", "40", "rect", "8", "16", "25"),
                   ("16", "0", "45", "40", "hex", "24", "16", "20"), ("33", "180", "55", "40", "hex", "16", "12", "25"),
                   ("37", "307", "42", "45", "hex", "12", "10", "30"), ("49", "0", "45", "40", "hex", "8", "8", "40"),
                   ("16", "0", "45", "40", "oval", "20", "0", "20"), ("33", "90", "50", "35", "oval", "16", "0", "18"),
                   ("37", "0", "42", "40", "oval", "16", "0", "22")]),
        "A block with a pad drawn on a plane that leans 4 to 53 degrees, sunk inside the block, and pushed out "
        "through its top: a rectangle, a six-sided outline or an oval of cubic curves.")
def angle_pad(a, b, c, lean, head, x, y, shape, w, l, n):
    return _drawn("angle.pad", a, b, c, lean, head, x, y, shape, w, l, n, True)


# =====================================================================================
# a slanted face with work square to it
# =====================================================================================

@family("angle.face", SUB, ["a", "b", "c", "p", "k", "r", "n", "R", "e"],
        [dict(a=a, b=b, c=c, p=p, k=k, work=w, r=r, n=n, **({} if R is None else dict(R=R, e=e)))
         for a, b, c, p, k, w, r, n, R, e in (
             ("80", "40", "40", "24", "18", "hole", "4", "12", None, None), ("80", "40", "40", "18", "24", "hole", "5", "15", None, None),
             ("80", "40", "40", "28.8", "8.4", "hole", "6", "10", None, None), ("80", "40", "40", "8.4", "28.8", "hole", "3", "20", None, None),
             ("80", "40", "40", "24", "18", "boss", "6", "12", None, None), ("80", "40", "40", "18", "24", "boss", "8", "10", None, None),
             ("80", "40", "40", "28.8", "8.4", "boss", "5", "25", None, None),
             ("80", "40", "40", "24", "18", "bore", "3", "16", "6", "5"), ("80", "40", "40", "18", "24", "bore", "4", "14", "8", "3"),
             ("80", "40", "40", "28.8", "8.4", "bore", "2.5", "18", "5", "8"),
             ("80", "40", "40", "24", "18", "stud", "7", "10", "3", "18"), ("80", "40", "40", "18", "24", "stud", "9", "8", "5", "20"),
             ("80", "40", "40", "25.296", "16.128", "hole", "5", "14", None, None),
             ("80", "40", "40", "16.128", "25.296", "stud", "6", "20", "2.5", "12"))],
        "A block with one top edge cut away to a slanted flat face, and then work square to that face: a blind "
        "hole, a counterbored one, a round boss, or a boss with a hole down it. The feature is square "
        "to the face it is on and to nothing else in the part.")
def angle_face(a, b, c, p, k, work, r, n, R=None, e=None):
    """p along X and k along Z are cut away; the slanted face runs from (a - p, c) to (a, c - k)."""
    g = rational_sqrt(p * p + k * k)
    s, z = k / g, p / g                                 # the face's normal is (s, 0, z)
    M = S.rot_axis("y", z, s)
    d = (s, Q(0), z)
    m = (a - p / 2, b / 2, c - k / 2)
    wide = r if work in ("hole", "boss") else max(r, R)
    if not (2 * wide < min(g, b) and p < a and k < c):
        raise ValueError("the work does not fit its face")
    blk, text = _block(a, b, c)
    tri = extrude_step("W", {"point": P(0, 0, 0), "x": P(1, 0, 0), "normal": P(0, -1, 0)},
                       polygon((a, c - k), (a, c), (a - p, c)), 0, b, mode="cut", target="A")
    body = S.inter(S.box((0, 0, 0), (a, b, c)), S.half(d, s * m[0] + z * m[2]))
    v0 = a * b * c
    v1 = v0 - p * k * b / 2
    area = q(box_area(a, b, c) - (p + k) * b - p * k + g * b)
    build, v, stages = [blk, tri], q(v1), [v0, v1]
    text += ("; then the edge along Y at the top of X = %s cut away along all its length, %s back on the top and %s down "
             "the side, which leaves a slanted flat face" % (fmt(a), fmt(p), fmt(k)))
    at = "(%s)" % ", ".join(P(*m))
    deep = {"hole": n, "boss": Q(0), "bore": n, "stud": max(e - n, Q(0)) if e is not None else Q(0)}[work]
    low = _along(m, d, -deep)
    rad = r if work != "stud" else R
    if deep and not (low[0] - rad * z > 0 and low[2] - rad * s > 0 and low[0] + rad * z < a):
        raise ValueError("the hole leaves the block")

    def cut(name, rr, frm, h, body):
        build.append(cyl_step(name, _along(m, d, frm), rr, h, axis=d, mode="cut", target="A"))
        return S.diff(body, _tool(rr, h, _along(m, d, frm), M))

    if work in ("hole", "bore"):
        out = _up(wide / 2)
        body = cut("H", r, -n, n + out, body)
        v, area = v - PI * r * r * n, area + PI * 2 * r * n
        stages.append(v)
        text += "; then a flat-bottomed hole of radius %s, %s deep, square to that face at its middle %s" % (fmt(r), fmt(n), at)
        if work == "bore":
            body = cut("K", R, -e, e + out, body)
            v, area = v - PI * (R * R - r * r) * e, area + PI * 2 * (R - r) * e
            stages.append(v)
            text += "; then a counterbore of radius %s on the same axis, %s deep" % (fmt(R), fmt(e))
    else:
        build.append(cyl_step("B", m, r, n, axis=d, mode="join", target="A"))
        body = S.union(body, _tool(r, n, m, M))
        v, area = v + PI * r * r * n, area + PI * 2 * r * n
        stages.append(v)
        text += "; then a round boss of radius %s, %s high, joined square to that face at its middle %s" % (fmt(r), fmt(n), at)
        if work == "stud":
            body = cut("H", R, n - e, e, body)
            v, area = v - PI * R * R * e, area + PI * 2 * R * e
            stages.append(v)
            text += "; then a flat-bottomed hole of radius %s down the boss's axis from its end, %s deep" % (fmt(R), fmt(e))
    params = dict(a=a, b=b, c=c, p=p, k=k, work=work, r=r, n=n)
    if R is not None:
        params.update(R=R, e=e)
    return Core("angle.face", SUB, params, text + ".", build, ref=body, volume=v, area=area, stages=stages,
                bbox=((0, 0, 0), (a, b, c)) if work in ("hole", "bore") else None, traps={"only the slanted face": v1})


# =====================================================================================
# two slanted holes that cross
# =====================================================================================

@family("angle.cross", SUB, ["a", "b", "c", "r"],
        [dict(BASE, lean=l, r=r) for l, r in (("33", "5"), ("37", "4"), ("37", "7"), ("49", "4"), ("49", "8"),
                                              ("53", "3"), ("53", "6"), ("33", "2"), ("16", "3"), ("33", "6.5"))],
        "A block with two holes of one radius right through it, leaning equal and opposite ways and crossing in "
        "its middle: an X. What they share is a slanted Steinmetz solid, counted once. The openings on the "
        "top and on the bottom stay apart.")
def angle_cross(a, b, c, lean, r):
    lean = str(lean)
    s, z = map(Q, LEAN[lean])
    mid = (a / 2, b / 2, c / 2)
    n = c / z
    if not (r / s < c / 2 and r / z < c / 2 * s / z and c / 2 * s / z + r / z < a / 2 and r < b / 2):
        raise ValueError("the holes do not cross clear of the faces")
    half = _up(n / 2 + r * s / z + r)
    v0 = a * b * c
    both = Q(16) * r ** 3 / (3 * 2 * s * z)             # sin of the angle between them is 2 s z
    one = PI * r * r * n
    blk, text = _block(a, b, c)
    build, tools = [blk], []
    for name, sg in (("H", 1), ("K", -1)):
        d = (sg * s, Q(0), z)
        base = _along(mid, d, -half)
        build.append(cyl_step(name, base, r, 2 * half, axis=d, mode="cut", target="A"))
        tools.append(_tool(r, 2 * half, base, S.rot_axis("y", z, sg * s)))
    area = q(box_area(a, b, c)) + 2 * PI * (2 * r * n - 2 * r * r / z) - 16 * r * r / (2 * s * z)
    text += ("; then two holes of radius %s cut right through it, one after the other, along (%s) and (%s), their axes "
             "crossing at the block's centre."
             % (fmt(r), ", ".join(P(s, 0, z)), ", ".join(P(-s, 0, z))))
    v = v0 - 2 * one + both
    return Core("angle.cross", SUB, dict(a=a, b=b, c=c, lean=lean, r=r), text, build,
                ref=S.diff(S.box((0, 0, 0), (a, b, c)), S.union(*tools)), volume=v, area=area,
                bbox=((0, 0, 0), (a, b, c)), centroid=mid, stages=[v0, v0 - one, v],
                traps={"the crossing taken away twice": v0 - 2 * one})


# =====================================================================================
# a ring of slanted holes, patterned
# =====================================================================================

@family("angle.ring", SUB, ["R", "t", "at", "r"],
        [dict(R=R, t=t, at=at, r=r, lean=l, way=w, count=n) for R, t, at, r, l, w, n in (
            ("50", "12", "30", "4", "33", "out", "4"), ("50", "12", "30", "4", "33", "in", "4"),
            ("50", "12", "32", "4", "33", "round", "4"), ("50", "20", "25", "5", "37", "out", "4"),
            ("60", "10", "35", "5", "49", "in", "4"), ("60", "10", "40", "3", "53", "round", "4"),
            ("40", "15", "25", "6", "16", "out", "4"), ("40", "15", "25", "6", "4", "round", "4"),
            ("50", "12", "30", "6", "33", "out", "2"), ("80", "25", "50", "8", "37", "round", "2"),
            ("80", "8", "60", "2", "53", "out", "4"), ("50", "30", "20", "3", "37", "in", "4"))],
        "A disc with two or four slanted holes: one is cut and that cut is patterned round the disc's axis. "
        "They lean outward, inward, or round the axis like the blades of a fan, so the pattern has to turn "
        "the hole's direction and not only move it.", label="modeler")
def angle_ring(R, t, at, r, lean, way, count):
    lean, count = str(lean), int(count)
    s, z = map(Q, LEAN[lean])
    head = {"out": "0", "in": "180", "round": "90"}[way]
    M = _turn(lean, head)
    d = _col(M, 2)
    m = (at, Q(0), t)
    n = t / z
    low = _along(m, d, -n)
    reach = r / z
    for px, py in (m[:2], low[:2]):
        far, gap = px * px + py * py, reach
        # clear of the rim, and of its neighbour a quarter turn away (whose centre is sqrt 2 as far off)
        if not (far < (R - gap) ** 2 and far > 2 * gap * gap):
            raise ValueError("the ring's holes do not keep clear")
    out = _up(r * s / z + r)
    down = _up(n + out)
    base = _along(m, d, -down)
    build = [cyl_step("A", (0, 0, 0), R, t), cyl_step("H", base, r, down + out, axis=d, mode="cut", target="A"),
             {"op": "pattern_circular", "feature": "H", "count": count, "axis": {"point": P(0, 0, 0), "dir": P(0, 0, 1)}}]
    turn = {4: ((1, 0), (0, 1), (-1, 0), (0, -1)), 2: ((1, 0), (-1, 0))}[count]
    tool = _tool(r, down + out, base, M)
    tools = [S.place(tool, (0, 0, 0), S.rot_axis("z", u, v)) for u, v in turn]
    v0, one = PI * R * R * t, PI * r * r * n
    text = ("A disc of radius %s and thickness %s standing on the origin along +Z; then a hole of radius %s cut right "
            "through it %s, its axis through (%s); then that cut patterned %d times round the Z axis, evenly."
            % (fmt(R), fmt(t), fmt(r), _lean_words(d), ", ".join(P(*m)), count))
    return Core("angle.ring", SUB, dict(R=R, t=t, at=at, r=r, lean=lean, way=way, count=str(count)), text, build,
                ref=S.diff(S.cyl(R, t), S.union(*tools)), volume=v0 - count * one,
                area=PI * (2 * R * R + 2 * R * t) + count * PI * (2 * r * n - 2 * r * r / z),
                bbox=((-R, -R, 0), (R, R, t)),
                stages=[v0, v0 - one, v0 - count * one],
                traps={"length taken square to the face": v0 - count * PI * r * r * t})
