"""Surface-surface intersections swept through their singular cases, and features placed
at the seams and poles of round faces.

Where a neighbour of a singular case has no closed form (two cylinders of unequal radius,
or with offset axes), its volume is given as a proven enclosure: `between(lo, hi, why)`.
docs/DERIVATIONS.md has each argument.
"""
from fractions import Fraction as Q

from . import solid as S
from . import quad
from .exact import PI, sqrt, acos, asin, between
from .item import Core, TAU
from .fam_base import (family, box_step, cyl_step, cone_step, sphere_step, torus_step, cap,
                       segment, strip, rational_sqrt, gap_class, fmt, ladder, GAPS)

KEYS = ["-0.00001", "0", "0.00001", "0.00002"]
POSITIVE = ["0.000001", "0.00001", "0.00002", "0.0001", "0.01"]
ONE = ["1"]


def _thin(g):
    return "subtol" if abs(g) <= TAU else "regular"


# =====================================================================================
# Two cylinders
# =====================================================================================

ANGLES = [("0.8", "0.6", "60"), ("0.6", "0.8", "60"), ("0.28", "0.96", "100"),
          ("0.07584", "0.99712", "300")]


@family("isect.cyl_angle", "intersection", ["r", "L"],
        [dict(r="5", L=L, sin=s, cos=c, mode="intersect") for s, c, L in ANGLES]
        + [dict(r="5", L=L, sin=s, cos=c, mode="join", _scales=ONE) for s, c, L in ANGLES]
        + [dict(r="5", L="60", sin="0.6", cos="0.8", mode="cut", _scales=ONE)],
        "Two equal cylinders whose axes cross at an angle, from 53 degrees down to 4.3. The "
        "surfaces meet in two ellipses that cross at two points of tangency; as the angle "
        "closes the ellipses grow long and the surfaces stay nearly tangent along them. The "
        "sine and cosine are exact decimals, and the shared volume is 16 r^3 / (3 sin).")
def isect_cyl_angle(r, L, sin, cos, mode):
    s, c = sin, cos
    if s * s + c * c != 1 or s <= 0 or c < 0:
        raise ValueError("sin and cos must be those of an angle between 0 and 90 degrees")
    if L / 2 <= r * (1 + c) / s + r:
        raise ValueError("the cylinders are too short: their ends would cut the shared part")
    u = (c, s, Q(0))
    M = ((-s, Q(0), c), (c, Q(0), s), (Q(0), Q(1), Q(0)))       # turns +Z onto u
    base = tuple(-L / 2 * x for x in u)
    A = S.cyl(r, L, base=(-L / 2, 0, 0), axis="+x")
    B = S.place(("cyl", Q(r), Q(L)), base, M)
    build = [cyl_step("A", (-L / 2, 0, 0), r, L, "+x"),
             cyl_step("B", base, r, L, u, mode=mode, target="A")]
    cv = PI * r * r * L
    one = 2 * PI * r * L + 2 * PI * r * r
    core = Q(16) * r ** 3 / (3 * s)
    skin = Q(16) * r * r / s
    params = dict(r=r, L=L, sin=s, cos=c, mode=mode)
    text = ("Two cylinders of radius %s and length %s through the origin, one along X and one "
            "along (%s, %s, 0); the sine of the angle between them is %s. "
            % (fmt(r), fmt(L), fmt(c), fmt(s), fmt(s)))
    if mode == "intersect":
        return Core("isect.cyl_angle", "intersection", params, text + "Keep what they share.", build,
                    ref=S.inter(A, B), volume=core, area=skin, centroid=(0, 0, 0), stages=[cv, core])
    if mode == "join":
        v = 2 * cv - core
        return Core("isect.cyl_angle", "intersection", params, text + "Join them.", build,
                    ref=S.union(A, B), volume=v, area=2 * one - skin, centroid=(0, 0, 0),
                    stages=[cv, v], deltas=[("shared", S.inter(A, B), core)])
    v = cv - core
    return Core("isect.cyl_angle", "intersection", params,
                text + "Cut the second from the first. The hole is as wide as the cylinder, so the "
                "two pieces that remain touch only at (0, 0, r) and (0, 0, -r).", build,
                "nonmanifold", ref=S.diff(A, B), volume=v, area=one, centroid=(0, 0, 0),
                alts={"split": {"bodies": 2}}, stages=[cv, v])


@family("isect.cyl_ratio", "intersection", ["r", "L"],
        ladder(dict(r="5", L="30", mode="intersect"), "dr")
        + ladder(dict(r="5", L="30", mode="cut"), "dr"),
        "Two cylinders crossing at right angles, the second with radius r + dr: dr sweeps "
        "through zero, where the two intersection loops pinch together into crossing "
        "ellipses. Cut from the first, the second leaves two walls |dr| thick (dr < 0), two "
        "pieces touching at two points (dr = 0), or two separate pieces (dr > 0). Away from "
        "dr = 0 the volume has no elementary closed form and is given between proven bounds.")
def isect_cyl_ratio(r, L, dr, mode):
    rb = r + dr
    a, b = max(r, rb), min(r, rb)
    if L <= 2 * a + r:
        raise ValueError("the cylinders are too short")
    A = S.cyl(r, L, base=(-L / 2, 0, 0), axis="+x")
    B = S.cyl(rb, L, base=(0, -L / 2, 0), axis="+y")
    build = [cyl_step("A", (-L / 2, 0, 0), r, L, "+x"),
             cyl_step("B", (0, -L / 2, 0), rb, L, "+y", mode=mode, target="A")]
    cv = PI * r * r * L
    one = 2 * PI * r * L + 2 * PI * r * r
    if dr == 0:
        core, skin = Q(16) * r ** 3 / 3, Q(16) * r * r
    else:
        vlo, vhi = quad.crossed_volume(a, b)
        wlo, whi = quad.crossed_wide_face(a, b)
        core = between(vlo, vhi, "unequal cylinders: the slice area 4 sqrt((a^2 - z^2)(b^2 - z^2)) is "
                       "concave in z, so the trapezoid rule is below its integral and the midpoint rule above")
        why = ("three times the volume is a times the area on the wide cylinder plus b times the "
               "area on the narrow one; the first is the integral of a concave function")
        # shared surface: wide + narrow, with narrow = (3 V - a wide) / b
        skin = between(3 * vlo / b - whi * (a - b) / b, 3 * vhi / b - wlo * (a - b) / b, why)
        # what a cut changes: minus the part of A inside B, plus the part of B inside A
        k = 1 + a / b
        if dr < 0:      # A is the wide one
            change = between(3 * vlo / b - whi * k, 3 * vhi / b - wlo * k, why)
        else:
            change = between(wlo * k - 3 * vhi / b, whi * k - 3 * vlo / b, why)
    params = dict(r=r, L=L, dr=dr, mode=mode)
    text = ("A cylinder of radius %s along X and one of radius %s along Y, both of length %s "
            "through the origin; " % (fmt(r), fmt(rb), fmt(L)))
    if mode == "intersect":
        return Core("isect.cyl_ratio", "intersection", params, text + "keep what they share.", build,
                    ref=S.inter(A, B), volume=core, area=skin, centroid=(0, 0, 0), stages=[cv, core])
    v = cv - core
    if dr < 0:
        return Core("isect.cyl_ratio", "intersection", params,
                    text + "cut the second from the first. The hole leaves two walls %s thick." % fmt(-dr),
                    build, _thin(dr), ref=S.diff(A, B), volume=v, area=one + change, centroid=(0, 0, 0),
                    alts={"snapped": {"bodies": 2}} if -dr <= TAU else None, stages=[cv, v])
    if dr == 0:
        return Core("isect.cyl_ratio", "intersection", params,
                    text + "cut the second from the first. The two pieces that remain touch at two points.",
                    build, "nonmanifold", ref=S.diff(A, B), volume=v, area=one, centroid=(0, 0, 0),
                    alts={"split": {"bodies": 2}}, stages=[cv, v])
    return Core("isect.cyl_ratio", "intersection", params,
                text + "cut the second from the first. Two separate pieces remain.", build,
                ref=S.diff(A, B), volume=v, area=one + change, centroid=(0, 0, 0), bodies=2, stages=[cv, v])


@family("isect.cyl_offset", "intersection", ["r", "L"],
        ladder(dict(r="5", L="30", mode="intersect"), "d", values=POSITIVE)
        + ladder(dict(r="5", L="30", mode="cut"), "d", values=POSITIVE),
        "Two equal cylinders at right angles whose axes miss each other by d. At d = 0 the "
        "intersection curve crosses itself; for small d it is two loops that almost touch. "
        "Cut from the first, the second leaves a wall d thick. The volume is given between "
        "proven bounds.")
def isect_cyl_offset(r, L, d, mode):
    if not 0 < d < r:
        raise ValueError("0 < d < r")
    A = S.cyl(r, L, base=(-L / 2, 0, 0), axis="+x")
    B = S.cyl(r, L, base=(0, -L / 2, d), axis="+y")
    build = [cyl_step("A", (-L / 2, 0, 0), r, L, "+x"),
             cyl_step("B", (0, -L / 2, d), r, L, "+y", mode=mode, target="A")]
    cv = PI * r * r * L
    one = 2 * PI * r * L + 2 * PI * r * r
    core = between(*quad.offset_volume(r, d),
                   "offset cylinders: the slice area 4 sqrt((r^2 - (w + d/2)^2)(r^2 - (w - d/2)^2)) is "
                   "concave in w, so the trapezoid rule is below its integral and the midpoint rule above")
    params = dict(r=r, L=L, d=d, mode=mode)
    text = ("Two cylinders of radius %s and length %s, one along X through the origin and one "
            "along Y through (0, 0, %s), so their axes are %s apart; " % (fmt(r), fmt(L), fmt(d), fmt(d)))
    if mode == "intersect":
        return Core("isect.cyl_offset", "intersection", params, text + "keep what they share.", build,
                    ref=S.inter(A, B), volume=core, area_hi=24 * r * r, stages=[cv, core])
    v = cv - core
    return Core("isect.cyl_offset", "intersection", params,
                text + "cut the second from the first. A wall %s thick is left under the hole." % fmt(d),
                build, _thin(d), ref=S.diff(A, B), volume=v, area_hi=one + 4 * PI * r * r,
                alts={"snapped": {"bodies": 2}} if d <= TAU else None, stages=[cv, v])


# =====================================================================================
# Sphere and cylinder; cone and sphere; torus and plane
# =====================================================================================

@family("isect.viviani", "intersection", ["a"],
        [dict(a="10", g="0", mode="intersect"), dict(a="10", g="0", mode="cut")]
        + ladder(dict(a="10", mode="cut"), "g", values=[v for v in GAPS if v != "0"])
        + [dict(a="10", g=v, mode="intersect", _scales=ONE)
           for v in ("-0.01", "-0.00002", "-0.00001", "0.00001", "0.00002", "0.01")],
        "A sphere of radius a and a cylinder of radius a/2 that passes through the sphere's "
        "axis and touches its equator from inside. The intersection curve is a figure of "
        "eight that crosses itself at the point of tangency and runs through both poles. At "
        "g = 0 the shared volume is (2 pi / 3 - 8/9) a^3; g moves the cylinder outward, and "
        "the volume is then given between proven bounds.")
def isect_viviani(a, g, mode):
    if abs(g) > a / 50:
        # the bounds below are first order in g: past this they are wider than the tolerance band
        raise ValueError("g is too large")
    cx = a / 2 + g
    K = S.sphere(a)
    C = S.cyl(a / 2, 3 * a, base=(cx, 0, -3 * a / 2))
    build = [sphere_step("A", (0, 0, 0), a),
             cyl_step("B", (cx, 0, -3 * a / 2), a / 2, 3 * a, "+z", mode=mode, target="A")]
    ball = PI * Q(4, 3) * a ** 3
    v0 = PI * Q(2, 3) * a ** 3 - Q(8, 9) * a ** 3
    # Moving the cylinder by g trades a sliver on its far side for one on its near side. To
    # first order the change is -(4/3) a^2 g; the slivers are g wide, and the height of the
    # sphere changes along them by at most (10/7) g on the near side and 2 sqrt(2 a g + g^2)
    # on the far side.
    t = abs(g)
    first = Q(4, 3) * a * a * t
    why = "moving the cylinder by g trades two slivers g wide; to first order the change is -(4/3) a^2 g"
    if g == 0:
        shared = v0
    elif g > 0:
        shared = between(v0 - first - 2 * a * t * sqrt(2 * a * t + t * t),
                         v0 - first + Q(20, 7) * t * t * (a + t), why)
    else:
        shared = between(v0 + first - Q(10, 7) * a * t * t - 2 * a * t * sqrt(2 * a * t),
                         v0 + first + Q(10, 7) * a * t * t, why)
    params = dict(a=a, g=g, mode=mode)
    text = ("A sphere of radius %s at the origin and a cylinder of radius %s along Z through "
            "(%s, 0, 0); " % (fmt(a), fmt(a / 2), fmt(cx)))
    if mode == "intersect":
        kw = dict(area=2 * PI * a * a) if g == 0 else dict(area_hi=PI * Q(5, 2) * a * a)
        return Core("isect.viviani", "intersection", params, text + "keep what they share.", build,
                    ref=S.inter(K, C), volume=shared, stages=[ball, shared], **kw)
    v = ball - shared
    kw = dict(area=(2 * PI + 8) * a * a) if g == 0 else dict(area_hi=6 * PI * a * a)
    if g == 0:
        klass, tail = "nonmanifold", "The hole touches the sphere's surface at the single point (a, 0, 0)."
    elif g < 0:
        klass, tail = _thin(g), "The hole stays %s inside the sphere's surface." % fmt(-g)
    else:
        klass, tail = _thin(g), "The hole breaks out through the sphere's surface by %s." % fmt(g)
    return Core("isect.viviani", "intersection", params, text + "cut the cylinder from the sphere. " + tail,
                build, klass, ref=S.diff(K, C), volume=v, stages=[ball, v], **kw)


@family("isect.cone_ball", "intersection", ["r0", "h", "R"],
        [dict(r0="30", h="40", R="20")]
        + ladder(dict(r0="30", h="40", at="base"), "g")
        + ladder(dict(r0="30", h="40", at="rim"), "g",
                 values=["-0.01", "-0.00001", "0", "0.00001", "0.00002", "0.0001", "0.01"]),
        "A cone and a sphere centred on its apex: the apex, where the cone's surface is "
        "singular, sits at the centre of the other surface. The shared part is a spherical "
        "sector. Two ladders: the sphere grows until it touches the cone's base from inside "
        "(radius h + g), and until it passes through the base rim (slant length - g), where "
        "it leaves a band of sphere g wide before the cone is swallowed whole.")
def isect_cone_ball(r0, h, R=None, g=None, at=None):
    s = rational_sqrt(r0 * r0 + h * h)
    cos, sin = h / s, r0 / s
    params = dict(r0=r0, h=h)
    if at is None:
        params["R"] = R
        klass, tail = "regular", ""
    else:
        params.update(at=at, g=g)
        R = h + g if at == "base" else s - g
        klass = gap_class(g, "degenerate")
        if at == "base":
            tail = (" The sphere touches the cone's base at its centre." if g == 0 else
                    " The sphere stops %s short of the cone's base." % fmt(-g) if g < 0 else
                    " The sphere dips %s through the cone's base." % fmt(g))
        else:
            tail = (" The sphere passes through the rim of the cone's base." if g == 0 else
                    " The sphere contains the whole cone, clearing its rim by %s." % fmt(-g) if g < 0 else
                    " The sphere cuts the cone's side %s inside the rim." % fmt(g))
    if R <= 0:
        raise ValueError("R > 0")
    vcone = PI * r0 * r0 * h / 3
    sector = PI * Q(2, 3) * R ** 3 * (1 - cos)
    cen = None
    if R <= h:
        v = sector
        area = PI * R * R * sin + 2 * PI * R * R * (1 - cos)
        bb = ((-R * sin, -R * sin, h - R), (R * sin, R * sin, h))
        cen = (0, 0, h - 3 * R * (1 + cos) / 8)
    elif R < s:
        v = sector - PI * (R - h) ** 2 * (2 * R + h) / 3
        area = PI * R * R * sin + 2 * PI * R * (h - R * cos) + PI * (R * R - h * h)
        bb = ((-R * sin, -R * sin, 0), (R * sin, R * sin, h))
    else:
        v = vcone
        area = PI * r0 * s + PI * r0 * r0
        bb = ((-r0, -r0, 0), (r0, r0, h))
        cen = (0, 0, h / 4)
    text = ("A cone on the Z axis with base radius %s at Z = 0 and its apex at Z = %s, and a "
            "sphere of radius %s centred on the apex; keep what they share.%s"
            % (fmt(r0), fmt(h), fmt(R), tail))
    return Core("isect.cone_ball", "intersection", params, text,
                [cone_step("A", (0, 0, 0), r0, 0, h),
                 sphere_step("B", (0, 0, h), R, mode="intersect", target="A")],
                klass, ref=S.inter(S.cone(r0, 0, h), S.sphere(R, (0, 0, h))), volume=v, area=area,
                centroid=cen, bbox=bb, stages=[vcone, v])


@family("isect.torus_plane", "intersection", ["R", "r"], ladder(dict(R="30", r="8"), "g"),
        "A torus trimmed by a horizontal plane g below its crest. At g = 0 the plane is "
        "tangent to the torus along a whole circle; for small g the cut leaves a flat ring "
        "2 sqrt(2 r g) wide.")
def isect_torus_plane(R, r, g):
    E = R + 2 * r
    v0 = 2 * PI * PI * R * r * r
    full = 4 * PI * PI * R * r
    if g <= 0:
        v, area, top = v0, full, r
    else:
        v = v0 - 2 * PI * R * segment(r, r - g)
        area = full - 4 * PI * R * r * acos((r - g) / r) + 4 * PI * R * sqrt(2 * r * g - g * g)
        top = r - g
    tail = ("The box touches the torus along its top circle." if g == 0 else
            "The box clears the torus by %s." % fmt(-g) if g < 0 else
            "The box takes %s off the top of the torus." % fmt(g))
    return Core("isect.torus_plane", "intersection", dict(R=R, r=r, g=g),
                "A torus about Z at the origin, centre-circle radius %s and tube radius %s, cut by "
                "a box whose bottom face is the plane Z = %s. %s" % (fmt(R), fmt(r), fmt(r - g), tail),
                [torus_step("A", (0, 0, 0), R, r),
                 box_step("K", (-E, -E, r - g), (2 * E, 2 * E, r + g), mode="cut", target="A")],
                gap_class(g, "degenerate"),
                ref=S.diff(S.torus(R, r), S.box((-E, -E, r - g), (E, E, 2 * r))), volume=v, area=area,
                bbox=((-R - r, -R - r, -r), (R + r, R + r, top)), stages=[v0, v])


# =====================================================================================
# Seams and poles
# =====================================================================================
# A program stores a round face with a seam (where its angle wraps) and, on a sphere, two
# poles. Where they lie is the program's own choice, so nothing here is "at the seam" by
# definition: the same cut is made at 0, 90, 180 and 270 degrees, and swept through each.
# Every one of these is an ordinary request and must be built.

def _quarter(lo, hi, turns):
    """The box lo..hi turned about Z by a number of quarter turns."""
    for _ in range(turns):
        lo, hi = (-hi[1], lo[0], lo[2]), (-lo[1], hi[0], hi[2])
    return lo, hi


TURNS = {"+x": 0, "+y": 1, "-x": 2, "-y": 3}


@family("seam.slot_cyl", "seam", ["R", "H", "w"],
        ladder(dict(R="20", H="40", w="6", dir="+x"), "g")
        + [dict(R="20", H="40", w="6", dir=d, g=v, _scales=ONE) for d in ("+y", "-x", "-y") for v in KEYS],
        "A slot cut into the side of a cylinder. One wall of the slot is the plane g from the "
        "plane through the axis, so it meets the round face along a straight line g from the "
        "line at 0, 90, 180 or 270 degrees: where a seam usually is.")
def seam_slot_cyl(R, H, w, g, dir):
    if not -R < g < R - w:
        raise ValueError("the slot must stay inside the cylinder")
    lo, hi = _quarter((Q(0), g, H / 4), (R + w, g + w, 3 * H / 4), TURNS[dir])
    size = tuple(hi[i] - lo[i] for i in range(3))
    plan = strip(R, g + w) - strip(R, g)
    v0 = PI * R * R * H
    v = v0 - plan * H / 2
    area = (2 * PI * R * H + 2 * PI * R * R - (asin((g + w) / R) - asin(g / R)) * R * H / 2
            + (sqrt(R * R - g * g) + sqrt(R * R - (g + w) ** 2) + w) * H / 2 + 2 * plan)
    return Core("seam.slot_cyl", "seam", dict(R=R, H=H, w=w, g=g, dir=dir),
                "A cylinder of radius %s and height %s on the Z axis, with a slot %s wide cut into "
                "its side toward %s over the middle half of its height. One wall of the slot is %s "
                "from the plane through the axis in that direction."
                % (fmt(R), fmt(H), fmt(w), dir, fmt(g)),
                [cyl_step("A", (0, 0, 0), R, H), box_step("K", lo, size, mode="cut", target="A")],
                ref=S.diff(S.cyl(R, H), S.box(lo, hi)), volume=v, area=area,
                bbox=((-R, -R, 0), (R, R, H)), stages=[v0, v])


@family("seam.pole_notch", "seam", ["R"],
        ladder(dict(R="10", dir="+x"), "g")
        + [dict(R="10", dir="+y", g=v, _scales=ONE) for v in KEYS],
        "A quarter-space notch cut from a sphere. One wall is a plane through both poles, the "
        "other a plane g from them, so the notch's inner edge is a line that meets the sphere "
        "g from each pole: at g = 0 it passes exactly through both.")
def seam_pole_notch(R, g, dir):
    if abs(g) >= R:
        raise ValueError("|g| < R")
    E = 2 * R
    lo, hi = _quarter((Q(0), g, -E), (E, E, E), TURNS[dir])
    size = tuple(hi[i] - lo[i] for i in range(3))
    hc = R - g
    v0 = PI * Q(4, 3) * R ** 3
    v = v0 - cap(R, hc) / 2
    area = 4 * PI * R * R - PI * R * hc + PI * (R * R - g * g) / 2 + segment(R, g)
    return Core("seam.pole_notch", "seam", dict(R=R, g=g, dir=dir),
                "A sphere of radius %s at the origin with a notch cut from it: everything on the "
                "%s side of the plane through the Z axis and beyond a second plane %s from that "
                "axis." % (fmt(R), dir, fmt(g)),
                [sphere_step("A", (0, 0, 0), R), box_step("K", lo, size, mode="cut", target="A")],
                ref=S.diff(S.sphere(R), S.box(lo, hi)), volume=v, area=area,
                bbox=((-R, -R, -R), (R, R, R)), stages=[v0, v])


@family("seam.torus_meridian", "seam", ["R", "r"],
        ladder(dict(R="30", r="8", dir="+x"), "g")
        + [dict(R="30", r="8", dir="+y", g=v, _scales=ONE) for v in KEYS],
        "A torus cut by a plane parallel to its axis and g from it. At g = 0 the plane "
        "contains the axis, cuts the tube in two circles and leaves exactly half; the cut "
        "runs across the seam that goes around the tube. Away from g = 0 the volume is given "
        "between proven bounds.")
def seam_torus_meridian(R, r, g, dir):
    E = R + 2 * r
    lo, hi = _quarter((-E, g, -E), (E, E, E), TURNS[dir])
    size = tuple(hi[i] - lo[i] for i in range(3))
    v0 = 2 * PI * PI * R * r * r
    half = v0 / 2
    if abs(g) >= R - r:
        raise ValueError("the plane must pass through the hole of the torus")
    # A section parallel to the axis and c from it has area between 2 pi r^2 and
    # 2 pi r^2 / sqrt(1 - c^2 / (R - r)^2); the slab between the planes is its integral.
    t = abs(g)
    thin = 2 * PI * r * r * t
    thick = thin / (1 - t * t / ((R - r) * (R - r)))
    why = ("a section of the torus parallel to its axis and c from it has area between 2 pi r^2 "
           "and 2 pi r^2 / (1 - c^2 / (R - r)^2)")
    if g == 0:
        v, kw = half, dict(area=2 * PI * PI * R * r + 2 * PI * r * r)
    else:
        v = between(half + thin, half + thick, why) if g > 0 else between(half - thick, half - thin, why)
        kw = dict(area_hi=4 * PI * PI * R * r + 4 * r * (R + r))
    return Core("seam.torus_meridian", "seam", dict(R=R, r=r, g=g, dir=dir),
                "A torus about Z at the origin, centre-circle radius %s and tube radius %s, with "
                "everything beyond a plane parallel to the Z axis and %s from it removed (the side "
                "a quarter turn on from %s)." % (fmt(R), fmt(r), fmt(g), dir),
                [torus_step("A", (0, 0, 0), R, r), box_step("K", lo, size, mode="cut", target="A")],
                ref=S.diff(S.torus(R, r), S.box(lo, hi)), volume=v, stages=[v0, v], **kw)
