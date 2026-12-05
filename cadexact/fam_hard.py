"""The hard configurations: two surfaces tangent along a whole curve, a sliver that
vanishes, a vertex of one body on a face of another, and features that run into each other.

Every family here sweeps one number through the singular value, and its swept ladder is
built deeper than the rest of the corpus (cadexact/depth.py). docs/DERIVATIONS.md has
each formula.
"""
from fractions import Fraction as Q

from . import solid as S
from . import quad
from .exact import PI, sqrt, acos, between, enclose
from .item import Core, TAU, P
from .fam_base import (family, box_step, cyl_step, cone_step, sphere_step, torus_step, box_area,
                       segment, lens2d, rational_sqrt, gap_class, fmt, ladder, BLOCK)

ONE = ["1"]
# g > 0 is the side where the two bodies run into each other: dense there
INTO = ["-0.01", "-0.00001", "0", "0.000001", "0.000003", "0.00001", "0.00002", "0.00005",
        "0.0001", "0.001", "0.01"]
# a short ladder, for the modes whose other side is empty or untouched
OPEN = ["-0.00001", "0", "0.000001", "0.00001", "0.00002", "0.0001", "0.01"]


def _mirror(values):
    """The same ladder for a family whose bodies run into each other at g < 0."""
    return [v[1:] if v.startswith("-") else v if v == "0" else "-" + v for v in reversed(values)]


def _thin(g):
    return "subtol" if abs(g) <= TAU else "regular"


def _up(x):
    return enclose(x, 80)[1]


def _vanish(klass):
    """A result that is nowhere thicker than the tolerance may vanish."""
    return {"snapped": {"bodies": 0}} if klass == "subtol" else {}


def _snap(klass, **alt):
    return {"snapped": alt} if klass == "subtol" else {}


# =====================================================================================
# A torus and a coaxial sphere or cylinder: tangent along a whole circle
# =====================================================================================

def _torus_and(name, params, head, tails, R, r, at, mode, g, tool, step, vk, ak, cut):
    """A torus with a coaxial tool that is tangent to it along its inner or outer equator
    at g = 0 and runs g into it for g > 0. `cut` is then (the volume of the torus on the
    tool's side of the cut for "inner", beyond the tool for "outer"; the torus's area on
    that part; the tool's area inside the tube; the half height of the cut, rounded up)."""
    vt, at_ = 2 * PI * PI * R * r * r, 4 * PI * PI * R * r
    T = S.torus(R, r)
    E = R + r
    sub = "intersection"
    text = head + tails[0 if g < 0 else 1 if g == 0 else 2]
    if mode == "void":
        build = [step("A", "new", None), torus_step("K", (0, 0, 0), R, r, mode="cut", target="A")]
    else:
        build = [torus_step("A", (0, 0, 0), R, r), step("K" if mode == "cut" else "B", mode, "A")]
    if g > 0:
        part, arc, zone, kz = cut
        flat = ((-E, -E, -kz), (E, E, kz))
    if at == "inner":
        if mode == "join":
            both = S.union(T, tool)
            if g < 0:
                return Core(name, sub, params, text, build, "convention", ref=both, volume=vt + vk,
                            area=at_ + ak, bodies=2, stages=[vt, None])
            if g == 0:
                return Core(name, sub, params, text, build, "nonmanifold", ref=both, volume=vt + vk,
                            area=at_ + ak, alts={"split": {"bodies": 2}}, stages=[vt, vt + vk])
            klass = _thin(g)
            v = vt + vk - part
            return Core(name, sub, params, text, build, klass, ref=both, volume=v,
                        area=at_ + ak - arc - zone, stages=[vt, v],
                        alts=_snap(klass, bodies=2, volume=vt + vk))
        if mode == "cut":
            if g <= 0:
                return Core(name, sub, params, text, build, "convention", ref=T, volume=vt, area=at_,
                            stages=[vt, None])
            v = vt - part
            return Core(name, sub, params, text, build, _thin(g), ref=S.diff(T, tool), volume=v,
                        area=at_ - arc + zone, stages=[vt, v])
        if g <= 0:
            return Core(name, sub, params, text, build, "empty", stages=[vt, None])
        klass = _thin(g)
        return Core(name, sub, params, text, build, klass, ref=S.inter(T, tool), volume=part,
                    area=arc + zone, stages=[vt, part], alts=_vanish(klass), numeric=4 * g >= r, root=flat)
    if mode == "intersect":
        if g <= 0:
            return Core(name, sub, params, text, build, gap_class(g, "degenerate"), ref=S.inter(T, tool),
                        volume=vt, area=at_, stages=[vt, vt])
        v = vt - part
        return Core(name, sub, params, text, build, _thin(g), ref=S.inter(T, tool), volume=v,
                    area=at_ - arc + zone, stages=[vt, v])
    if mode == "cut":
        if g <= 0:
            return Core(name, sub, params, text, build, "empty", stages=[vt, None])
        klass = _thin(g)
        return Core(name, sub, params, text, build, klass, ref=S.diff(T, tool), volume=part,
                    area=arc + zone, stages=[vt, part], alts=_vanish(klass), numeric=4 * g >= r, root=flat)
    hollow = S.diff(tool, T)
    if g <= 0:
        return Core(name, sub, params, text, build, gap_class(g, "nonmanifold"), ref=hollow,
                    volume=vk - vt, area=ak + at_, stages=[vk, vk - vt])
    v = vk - vt + part
    return Core(name, sub, params, text, build, _thin(g), ref=hollow, volume=v,
                area=ak - zone + at_ - arc, stages=[vk, v])


def _torus_cases(**shape):
    inner, outer = dict(shape, at="inner"), dict(shape, at="outer")
    return ([dict(inner, mode=m, g="6", _scales=ONE) for m in ("join", "cut", "intersect")]
            + [dict(outer, mode=m, g="6", _scales=ONE) for m in ("intersect", "cut", "void")]
            + ladder(dict(outer, mode="intersect"), "g")
            + ladder(dict(outer, mode="void"), "g")
            + ladder(dict(inner, mode="join"), "g", INTO)
            + ladder(dict(inner, mode="cut"), "g", OPEN)
            + ladder(dict(inner, mode="intersect"), "g", OPEN)
            + ladder(dict(outer, mode="cut"), "g", OPEN))


DO = {"join": "join them.", "intersect": "keep what they share."}


@family("isect.sphere_torus", "intersection", ["R", "r"], _torus_cases(R="30", r="8"),
        "A torus and a sphere with the same centre. A sphere of radius R - r touches the torus "
        "along its whole inner equator, one of radius R + r along its whole outer equator: the "
        "two surfaces are tangent along a circle, and the intersection curve appears as a pair "
        "of circles that start out on top of each other. g is how far the sphere reaches "
        "into the torus (inner) or the torus comes out of the sphere (outer).")
def isect_sphere_torus(R, r, at, mode, g):
    inner = at == "inner"
    rho = R - r + g if inner else R + r - g
    if not (rho > 0 and r < R and g < 2 * r):
        raise ValueError("out of range")
    cut = None
    if g > 0:
        xc = (rho * rho - r * r + R * R) / (2 * R)       # the plane of the two circles' chord
        k = sqrt(rho * rho - xc * xc)
        d = R - xc if inner else xc - R
        part = 2 * PI * R * segment(r, d)
        arc = 4 * PI * r * (acos(d / r) * R - k) if inner else 4 * PI * r * (acos(d / r) * R + k)
        cut = (part, arc, 4 * PI * rho * k, _up(k))
    head = ("A torus about Z at the origin, centre-circle radius %s and tube radius %s, and a "
            "sphere of radius %s at the origin; " % (fmt(R), fmt(r), fmt(rho)))
    head += dict(DO, cut="cut the sphere from the torus.", void="cut the torus from the sphere.")[mode]
    if inner:
        tails = (" The sphere sits in the torus's hole, %s clear of it." % fmt(-g),
                 " The sphere touches the torus along its inner equator, a whole circle.",
                 " The sphere reaches %s into the torus all round its inner equator." % fmt(g))
    else:
        tails = (" The torus is inside the sphere, %s clear of its surface." % fmt(-g),
                 " The torus touches the sphere from inside along its outer equator, a whole circle.",
                 " The torus comes %s out through the sphere all round its outer equator." % fmt(g))
    return _torus_and("isect.sphere_torus", dict(R=R, r=r, at=at, mode=mode, g=g), head, tails,
                      R, r, at, mode, g, S.sphere(rho),
                      lambda n, m, t: sphere_step(n, (0, 0, 0), rho, mode=m, target=t),
                      PI * rho ** 3 * 4 / 3, 4 * PI * rho * rho, cut)


@family("isect.torus_cyl", "intersection", ["R", "r"], _torus_cases(R="30", r="8"),
        "A torus and a cylinder on the same axis. A cylinder of radius R - r touches the torus "
        "along its inner equator and one of radius R + r along its outer equator, in each "
        "case along a whole circle. g is how far the cylinder reaches into the torus (inner) "
        "or the torus comes out of the cylinder (outer).")
def isect_torus_cyl(R, r, at, mode, g):
    inner = at == "inner"
    c = R - r + g if inner else R + r - g
    if not (c > 0 and r < R and g < r):
        raise ValueError("out of range")
    H = 4 * r
    cut = None
    if g > 0:
        d = r - g                                        # tube centre to the cylinder's wall
        k = sqrt(r * r - d * d)
        cube = k * (r * r - d * d) * Q(2, 3)
        if inner:
            part, arc = 2 * PI * (segment(r, d) * R - cube), 4 * PI * r * (acos(d / r) * R - k)
        else:
            part, arc = 2 * PI * (segment(r, d) * R + cube), 4 * PI * r * (acos(d / r) * R + k)
        cut = (part, arc, 4 * PI * c * k, _up(k))
    head = ("A torus about Z at the origin, centre-circle radius %s and tube radius %s, and a "
            "cylinder of radius %s about Z from Z = %s to Z = %s; "
            % (fmt(R), fmt(r), fmt(c), fmt(-H / 2), fmt(H / 2)))
    head += dict(DO, cut="cut the cylinder from the torus.", void="cut the torus from the cylinder.")[mode]
    if inner:
        tails = (" The cylinder passes through the torus's hole, %s clear of it." % fmt(-g),
                 " The cylinder touches the torus along its inner equator, a whole circle.",
                 " The cylinder reaches %s into the torus all round its inner equator." % fmt(g))
    else:
        tails = (" The torus is inside the cylinder, %s clear of its side." % fmt(-g),
                 " The torus touches the cylinder's side from inside along its outer equator, a whole circle.",
                 " The torus comes %s out through the cylinder's side all round its outer equator." % fmt(g))
    return _torus_and("isect.torus_cyl", dict(R=R, r=r, at=at, mode=mode, g=g), head, tails,
                      R, r, at, mode, g, S.cyl(c, H, base=(0, 0, -H / 2)),
                      lambda n, m, t: cyl_step(n, (0, 0, -H / 2), c, H, "+z", mode=m, target=t),
                      PI * c * c * H, 2 * PI * c * H + 2 * PI * c * c, cut)


# =====================================================================================
# A torus cut by a plane that touches it at two points
# =====================================================================================

TILTS = [("0.6", "0.8"), ("0.28", "0.96")]


@family("isect.villarceau", "intersection", ["R"],
        [c for s, co in TILTS for c in ladder(dict(R="20", sin=s, cos=co), "g")],
        "A torus cut in half by a plane through its centre, tilted so that it touches the "
        "torus at two points when the tube radius is R sin. There the section is two circles "
        "that cross (the Villarceau circles); a thinner tube gives two separate ovals and a "
        "fatter one two curves, one inside the other. g is added to the tube radius. Any "
        "plane through the centre halves the torus, so the volume is pi^2 R r^2 throughout.")
def isect_villarceau(R, sin, cos, g):
    s, c = sin, cos
    if s * s + c * c != 1 or not 0 < s < 1 or c <= 0:
        raise ValueError("sin and cos must be those of an angle between 0 and 90 degrees")
    r = R * s + g
    if not 0 < r < R:
        raise ValueError("out of range")
    n = (s, Q(0), c)
    M = ((c, Q(0), s), (Q(0), Q(1), Q(0)), (-s, Q(0), c))         # turns +Z onto n
    Rt = 2 * R
    vt = 2 * PI * PI * R * r * r
    half = 2 * PI * PI * R * r
    if g == 0:
        # the section is the part of the plane inside exactly one of two discs of radius R
        # whose centres are 2 r apart
        kw = dict(area=half + 2 * (PI * R * R - lens2d(R, 2 * r)))
        tail = "The plane touches the torus at two points, and the cut face is bounded by two circles that cross there."
    else:
        kw = dict(area_hi=half + PI * (R + r) ** 2)
        tail = ("The cut face is two separate ovals." if g < 0 else
                "The cut face is one ring, between two closed curves that do not meet.")
    return Core("isect.villarceau", "intersection", dict(R=R, sin=s, cos=c, g=g),
                "A torus about Z at the origin, centre-circle radius %s and tube radius %s, cut in "
                "half by the plane through the origin with normal (%s, 0, %s): a cylinder of radius "
                "%s and height %s, its base at the origin and its axis along that normal, is cut "
                "from it. %s" % (fmt(R), fmt(r), fmt(s), fmt(c), fmt(Rt), fmt(Rt), tail),
                [torus_step("A", (0, 0, 0), R, r),
                 cyl_step("K", (0, 0, 0), Rt, Rt, n, mode="cut", target="A")],
                gap_class(g, "degenerate"),
                ref=S.diff(S.torus(R, r), S.place(("cyl", Q(Rt), Q(Rt)), (0, 0, 0), M)),
                volume=vt / 2, stages=[vt, vt / 2], **kw)


# =====================================================================================
# A sphere tangent to a cone along a circle
# =====================================================================================

def _three(shape, name="g"):
    """The same ladder for intersect, void and join; `shape` holds the plain case too."""
    return ([dict(shape, mode=m, **{name: shape["_plain"]}, _scales=ONE) for m in ("intersect", "void", "join")]
            + ladder(dict(shape, mode="intersect"), name)
            + ladder(dict(shape, mode="void"), name)
            + ladder(dict(shape, mode="join"), name, INTO))


def _strip(cases):
    return [{k: v for k, v in c.items() if k != "_plain"} for c in cases]


@family("isect.cone_inball", "intersection", ["r0", "h", "D"],
        _strip(_three(dict(r0="30", h="40", D="20", _plain="4"))),
        "A sphere inside a cone, centred on its axis D below the apex, of the radius at which "
        "it touches the cone's side along a whole circle, plus g. For g > 0 it comes out "
        "through the side in a ring. Cut from the cone, it leaves a closed void (g < 0), a "
        "cone pinched to nothing along a circle (g = 0), or two separate pieces (g > 0).")
def isect_cone_inball(r0, h, D, mode, g):
    s = rational_sqrt(r0 * r0 + h * h)
    sin, cos = r0 / s, h / s
    rho0 = D * sin
    rho = rho0 + g
    zc = h - D
    if not (rho > 0 and zc - rho > 0):
        raise ValueError("the sphere does not fit above the cone's base")
    vc, ac = PI * r0 * r0 * h / 3, PI * r0 * s + PI * r0 * r0
    vs, as_ = PI * rho ** 3 * 4 / 3, 4 * PI * rho * rho
    C, B = S.cone(r0, 0, h), S.sphere(rho, (0, 0, zc))
    if g > 0:
        k2 = rho * rho - rho0 * rho0                 # half the chord the cone's side cuts, squared
        if not (k2 < (D * cos) ** 2 and k2 < (s - D * cos) ** 2):
            raise ValueError("the ring would reach the apex or the base")
        k = sqrt(k2)
        ring = PI * Q(4, 3) * cos * k * k2
        zone, band = 4 * PI * rho * cos * k, 4 * PI * rho0 * cos * k
    params = dict(r0=r0, h=h, D=D, mode=mode, g=g)
    text = ("A cone on the Z axis with base radius %s at Z = 0 and its apex at Z = %s, and a "
            "sphere of radius %s at (0, 0, %s); " % (fmt(r0), fmt(h), fmt(rho), fmt(zc)))
    text += dict(DO, void="cut the sphere from the cone.")[mode]
    text += (" The sphere is inside the cone, %s clear of its side." % fmt(-g) if g < 0 else
             " The sphere touches the cone's side from inside along a whole circle." if g == 0 else
             " The sphere comes %s out through the cone's side all round." % fmt(g))
    fam, sub = "isect.cone_inball", "intersection"
    cone = cone_step("A", (0, 0, 0), r0, 0, h)
    if mode == "void":
        build = [cone, sphere_step("K", (0, 0, zc), rho, mode="cut", target="A")]
        ref = S.diff(C, B)
        if g < 0:
            klass = _thin(g)
            return Core(fam, sub, params, text, build, klass, ref=ref, volume=vc - vs, area=ac + as_,
                        stages=[vc, vc - vs], alts=_snap(klass, bodies=2))
        if g == 0:
            return Core(fam, sub, params, text, build, "nonmanifold", ref=ref, volume=vc - vs,
                        area=ac + as_, alts={"split": {"bodies": 2}}, stages=[vc, vc - vs])
        klass = _thin(g)
        v = vc - vs + ring
        return Core(fam, sub, params, text, build, klass, ref=ref, volume=v, bodies=2,
                    area=ac - band + as_ - zone, stages=[vc, v], alts=_snap(klass, bodies=1))
    build = [cone, sphere_step("B", (0, 0, zc), rho, mode=mode, target="A")]
    if mode == "intersect":
        if g <= 0:
            return Core(fam, sub, params, text, build, gap_class(g, "degenerate"), ref=S.inter(C, B),
                        volume=vs, area=as_, stages=[vc, vs])
        v = vs - ring
        return Core(fam, sub, params, text, build, _thin(g), ref=S.inter(C, B), volume=v,
                    area=as_ - zone + band, stages=[vc, v])
    if g <= 0:
        return Core(fam, sub, params, text, build, gap_class(g, "degenerate"), ref=S.union(C, B),
                    volume=vc, area=ac, stages=[vc, vc])
    v = vc + ring
    return Core(fam, sub, params, text, build, _thin(g), ref=S.union(C, B), volume=v,
                area=ac - band + zone, stages=[vc, v])


# =====================================================================================
# A sphere and a coaxial cylinder of nearly its radius
# =====================================================================================

@family("isect.ball_bore", "intersection", ["R"],
        [dict(R="10", mode=m, g="-2", _scales=ONE) for m in ("intersect", "void", "join", "cut")]
        + ladder(dict(R="10", mode="intersect"), "g")
        + ladder(dict(R="10", mode="void"), "g")
        + ladder(dict(R="10", mode="join"), "g", _mirror(INTO))
        + ladder(dict(R="10", mode="cut"), "g", _mirror(INTO)),
        "A sphere of radius R and a cylinder of radius R + g through its centre: at g = 0 they "
        "are tangent along the sphere's whole equator. For g < 0 the sphere stands out of the "
        "cylinder in a ring whose volume, 4/3 pi k^3 with k its half height, falls to nothing "
        "as g rises to 0. Cut from the cylinder, the sphere leaves a void (g > 0) or two "
        "separate pieces (g < 0).")
def isect_ball_bore(R, mode, g):
    c = R + g
    if c <= 0:
        raise ValueError("out of range")
    H = 3 * R
    vs, as_ = PI * R ** 3 * 4 / 3, 4 * PI * R * R
    vc, ac = PI * c * c * H, 2 * PI * c * H + 2 * PI * c * c
    B, C = S.sphere(R), S.cyl(c, H, base=(0, 0, -H / 2))
    if g < 0:
        k2 = R * R - c * c
        k = sqrt(k2)
        ring = PI * Q(4, 3) * k * k2
        zone, wall = 4 * PI * R * k, 4 * PI * c * k
    params = dict(R=R, mode=mode, g=g)
    text = ("A sphere of radius %s at the origin and a cylinder of radius %s about Z from "
            "Z = %s to Z = %s; " % (fmt(R), fmt(c), fmt(-H / 2), fmt(H / 2)))
    text += dict(DO, cut="cut the cylinder from the sphere.", void="cut the sphere from the cylinder.")[mode]
    text += (" The sphere is inside the cylinder, %s clear of its side." % fmt(g) if g > 0 else
             " The sphere touches the cylinder's side from inside along its whole equator." if g == 0 else
             " The sphere stands %s out of the cylinder's side all round its equator." % fmt(-g))
    fam, sub = "isect.ball_bore", "intersection"
    ball = sphere_step("A", (0, 0, 0), R)

    def cyl(name, m, target=None):
        return cyl_step(name, (0, 0, -H / 2), c, H, "+z", mode=m, target=target)
    if mode == "intersect":
        build, ref = [ball, cyl("B", "intersect", "A")], S.inter(B, C)
        if g >= 0:
            return Core(fam, sub, params, text, build, gap_class(g, "degenerate"), ref=ref, volume=vs,
                        area=as_, stages=[vs, vs])
        v = vs - ring
        return Core(fam, sub, params, text, build, _thin(g), ref=ref, volume=v,
                    area=as_ - zone + wall, stages=[vs, v])
    if mode == "cut":
        build = [ball, cyl("K", "cut", "A")]
        if g >= 0:
            return Core(fam, sub, params, text, build, "empty", stages=[vs, None])
        klass = _thin(g)
        kz = _up(k)
        return Core(fam, sub, params, text, build, klass, ref=S.diff(B, C), volume=ring, area=zone + wall,
                    stages=[vs, ring], alts=_vanish(klass), numeric=-10 * g >= R,
                    root=((-R, -R, -kz), (R, R, kz)))
    if mode == "void":
        build, ref = [cyl("A", "new"), sphere_step("K", (0, 0, 0), R, mode="cut", target="A")], S.diff(C, B)
        if g > 0:
            klass = _thin(g)
            return Core(fam, sub, params, text, build, klass, ref=ref, volume=vc - vs, area=ac + as_,
                        stages=[vc, vc - vs], alts=_snap(klass, bodies=2))
        if g == 0:
            return Core(fam, sub, params, text, build, "nonmanifold", ref=ref, volume=vc - vs,
                        area=ac + as_, alts={"split": {"bodies": 2}}, stages=[vc, vc - vs])
        klass = _thin(g)
        v = vc - vs + ring
        return Core(fam, sub, params, text, build, klass, ref=ref, volume=v, bodies=2,
                    area=ac - wall + as_ - zone, stages=[vc, v], alts=_snap(klass, bodies=1))
    build, ref = [cyl("A", "new"), sphere_step("B", (0, 0, 0), R, mode="join", target="A")], S.union(C, B)
    if g >= 0:
        return Core(fam, sub, params, text, build, gap_class(g, "degenerate"), ref=ref, volume=vc,
                    area=ac, stages=[vc, vc])
    v = vc + ring
    return Core(fam, sub, params, text, build, _thin(g), ref=ref, volume=v, area=ac - wall + zone,
                stages=[vc, v])


# =====================================================================================
# A cone and a coaxial cylinder through its base rim
# =====================================================================================

@family("isect.cone_cyl", "intersection", ["r0", "h"],
        [dict(r0="30", h="40", mode=m, g="6", _scales=ONE) for m in ("intersect", "cut", "join")]
        + ladder(dict(r0="30", h="40", mode="intersect"), "g")
        + ladder(dict(r0="30", h="40", mode="join"), "g", INTO)
        + ladder(dict(r0="30", h="40", mode="cut"), "g", OPEN),
        "A cone and a coaxial cylinder of radius r0 - g. At g = 0 the cylinder's side passes "
        "through the cone's base rim, an edge; for g > 0 it shaves a ring off the base whose "
        "section is a triangle g wide, coming to a knife edge at the top. Every value is a "
        "rational multiple of pi.")
def isect_cone_cyl(r0, h, mode, g):
    s = rational_sqrt(r0 * r0 + h * h)
    c = r0 - g
    if c <= 0:
        raise ValueError("out of range")
    Hc, zb = 3 * h / 2, -h / 4
    vcone, acone = PI * r0 * r0 * h / 3, PI * r0 * s + PI * r0 * r0
    vcyl, acyl = PI * c * c * Hc, 2 * PI * c * Hc + 2 * PI * c * c
    K, C = S.cone(r0, 0, h), S.cyl(c, Hc, base=(0, 0, zb))
    if g > 0:
        zc = h * g / r0                                  # where the cone's radius is c
        ring = PI * zc * g * (r0 + 2 * c) / 3
        annulus, band, wall = PI * (r0 * r0 - c * c), PI * (r0 + c) * s * zc / h, 2 * PI * c * zc
    params = dict(r0=r0, h=h, mode=mode, g=g)
    text = ("A cone on the Z axis with base radius %s at Z = 0 and its apex at Z = %s, and a "
            "cylinder of radius %s about Z from Z = %s to Z = %s; "
            % (fmt(r0), fmt(h), fmt(c), fmt(zb), fmt(zb + Hc)))
    text += dict(DO, cut="cut the cylinder from the cone.")[mode]
    text += (" The cone is inside the cylinder, its base rim %s clear of the side." % fmt(-g) if g < 0 else
             " The cylinder's side passes through the cone's base rim." if g == 0 else
             " The cone's base stands %s out of the cylinder's side." % fmt(g))
    fam, sub = "isect.cone_cyl", "intersection"
    build = [cone_step("A", (0, 0, 0), r0, 0, h),
             cyl_step("K" if mode == "cut" else "B", (0, 0, zb), c, Hc, "+z", mode=mode, target="A")]
    if mode == "intersect":
        if g <= 0:
            return Core(fam, sub, params, text, build, gap_class(g, "degenerate"), ref=S.inter(K, C),
                        volume=vcone, area=acone, stages=[vcone, vcone])
        v = vcone - ring
        return Core(fam, sub, params, text, build, _thin(g), ref=S.inter(K, C), volume=v,
                    area=acone - annulus - band + wall, stages=[vcone, v])
    if mode == "cut":
        if g <= 0:
            return Core(fam, sub, params, text, build, "empty", stages=[vcone, None])
        klass = _thin(g)
        return Core(fam, sub, params, text, build, klass, ref=S.diff(K, C), volume=ring,
                    area=annulus + band + wall, stages=[vcone, ring], alts=_vanish(klass),
                    numeric=10 * g >= r0, root=((-r0, -r0, 0), (r0, r0, zc)))
    if g <= 0:
        return Core(fam, sub, params, text, build, gap_class(g, "degenerate"), ref=S.union(K, C),
                    volume=vcyl, area=acyl, stages=[vcone, vcyl])
    v = vcyl + ring
    return Core(fam, sub, params, text, build, _thin(g), ref=S.union(K, C), volume=v,
                area=acyl - wall + annulus + band, stages=[vcone, v])


# =====================================================================================
# Bodies that touch along a curve or at a vertex
# =====================================================================================

def _touching(fam, params, text, build, mode, g, A, B, va, aa, vb, ab, over, flat=None, thick=None):
    """Two bodies that are apart for g > 0, touch at g = 0 and overlap for g < 0. `over` is
    then (the shared volume, the area a join loses, the area a cut adds to the first body,
    the area of the shared part)."""
    sub = "contact"
    if mode == "join":
        both = S.union(A, B)
        if g > 0:
            return Core(fam, sub, params, text, build, "convention", ref=both, volume=va + vb,
                        area=aa + ab, bodies=2, stages=[va, None])
        if g == 0:
            return Core(fam, sub, params, text, build, "nonmanifold", ref=both, volume=va + vb,
                        area=aa + ab, alts={"split": {"bodies": 2}}, stages=[va, va + vb])
        klass = _thin(g)
        v = va + vb - over[0]
        return Core(fam, sub, params, text, build, klass, ref=both, volume=v,
                    area=aa + ab - over[1], stages=[va, v],
                    alts=_snap(klass, bodies=2, volume=va + vb))
    if mode == "cut":
        if g >= 0:
            return Core(fam, sub, params, text, build, "convention", ref=A, volume=va, area=aa,
                        stages=[va, None])
        v = va - over[0]
        return Core(fam, sub, params, text, build, _thin(g), ref=S.diff(A, B), volume=v,
                    area=aa + over[2], stages=[va, v])
    if g >= 0:
        return Core(fam, sub, params, text, build, "empty", stages=[va, None])
    klass = _thin(g)
    return Core(fam, sub, params, text, build, klass, ref=S.inter(A, B), volume=over[0],
                area=over[3], stages=[va, over[0]], alts=_vanish(klass),
                numeric=bool(thick), root=flat)


def _touch_cases(shape, plain):
    return ([dict(shape, mode=m, g=plain, _scales=ONE) for m in ("join", "cut", "intersect")]
            + ladder(dict(shape, mode="join"), "g", _mirror(INTO))
            + ladder(dict(shape, mode="cut"), "g", _mirror(OPEN))
            + ladder(dict(shape, mode="intersect"), "g", _mirror(OPEN)))


ACT = {"join": "join them.", "intersect": "keep what they share.", "cut": "cut the second from the first."}


@family("contact.torus_stack", "contact", ["R", "r"], _touch_cases(dict(R="30", r="8"), "-4"),
        "Two equal tori on one axis, the second 2 r + g above the first. At g = 0 they touch "
        "along a whole circle; for g < 0 they overlap in a ring whose section is a lens.")
def contact_torus_stack(R, r, mode, g):
    p = 2 * r + g
    if not (0 < p and r < R):
        raise ValueError("out of range")
    vt, at_ = 2 * PI * PI * R * r * r, 4 * PI * PI * R * r
    A, B = S.torus(R, r), S.torus(R, r, (0, 0, p))
    over = flat = None
    if g < 0:
        lost = 4 * PI * R * r * acos(p / (2 * r))       # the area of one torus inside the other
        over = (2 * PI * R * lens2d(r, p), 2 * lost, Q(0), 2 * lost)
        flat = ((-R - r, -R - r, p - r), (R + r, R + r, r))
    text = ("Two tori about Z with centre-circle radius %s and tube radius %s, one centred at the "
            "origin and one at (0, 0, %s); %s" % (fmt(R), fmt(r), fmt(p), ACT[mode]))
    text += (" They are %s apart." % fmt(g) if g > 0 else
             " They touch along a whole circle." if g == 0 else
             " They overlap by %s all round." % fmt(-g))
    return _touching("contact.torus_stack", dict(R=R, r=r, mode=mode, g=g), text,
                     [torus_step("A", (0, 0, 0), R, r),
                      torus_step("K" if mode == "cut" else "B", (0, 0, p), R, r, mode=mode, target="A")],
                     mode, g, A, B, vt, at_, vt, at_, over, flat, g < 0 and -4 * g >= r)


@family("contact.cyl_parallel", "contact", ["r", "h"], _touch_cases(dict(r="5", h="20"), "-3"),
        "Two equal upright cylinders whose axes are 2 r + g apart. At g = 0 they touch along "
        "a whole line; for g < 0 they overlap in a prism whose section is a lens.")
def contact_cyl_parallel(r, h, mode, g):
    p = 2 * r + g
    if p <= 0:
        raise ValueError("out of range")
    vc, ac = PI * r * r * h, 2 * PI * r * h + 2 * PI * r * r
    A, B = S.cyl(r, h), S.cyl(r, h, base=(p, 0, 0))
    over = flat = None
    if g < 0:
        lens = lens2d(r, p)
        arc = 2 * r * acos(p / (2 * r)) * h             # the side of one cylinder inside the other
        # the ends are coplanar: a join keeps the shared lens once, a cut loses it
        over = (lens * h, 2 * lens + 2 * arc, -2 * lens, 2 * lens + 2 * arc)
        w = _up(sqrt(r * r - p * p / 4))
        flat = ((p - r, -w, 0), (r, w, h))
    text = ("Two cylinders of radius %s and height %s along Z, one from the origin and one "
            "from (%s, 0, 0); %s" % (fmt(r), fmt(h), fmt(p), ACT[mode]))
    text += (" They are %s apart." % fmt(g) if g > 0 else
             " They touch along a whole line." if g == 0 else
             " They overlap by %s." % fmt(-g))
    return _touching("contact.cyl_parallel", dict(r=r, h=h, mode=mode, g=g), text,
                     [cyl_step("A", (0, 0, 0), r, h),
                      cyl_step("K" if mode == "cut" else "B", (p, 0, 0), r, h, mode=mode, target="A")],
                     mode, g, A, B, vc, ac, vc, ac, over, flat, g < 0)


@family("contact.apex", "contact", ["a", "b", "c", "r0", "h"],
        [dict(BLOCK, r0="15", h="20", mode=m, g="-4", _scales=ONE) for m in ("join", "intersect")]
        + ladder(dict(BLOCK, r0="15", h="20", mode="join"), "g", _mirror(INTO))
        + ladder(dict(BLOCK, r0="15", h="20", mode="intersect"), "g", _mirror(OPEN)),
        "A cone whose apex meets the underside of a block: the one point of a cone where its "
        "surface has no tangent plane, on a face of another body. g is the gap between them; "
        "for g < 0 the tip is inside the block, and what they share is a small cone.")
def contact_apex(a, b, c, r0, h, mode, g):
    s = rational_sqrt(r0 * r0 + h * h)
    if not (-g < h and 2 * r0 < min(a, b)):
        raise ValueError("out of range")
    cx, cy, z0 = a / 2, b / 2, h + g
    vk, ak = PI * r0 * r0 * h / 3, PI * r0 * s + PI * r0 * r0
    A, B = S.cone(r0, 0, h, base=(cx, cy, 0)), S.box((0, 0, z0), (a, b, z0 + c))
    over = flat = None
    if g < 0:
        t = -g
        rt = r0 * t / h                                  # the radius of the cone at the block's face
        skin = PI * rt * s * t / h + PI * rt * rt        # the tip's side and the disc it covers
        over = (PI * rt * rt * t / 3, skin, None, skin)
        flat = ((cx - rt, cy - rt, z0), (cx + rt, cy + rt, h))
    text = ("A cone with base radius %s at (%s, %s, 0) and its apex at Z = %s, and a %s x %s x %s "
            "block whose underside is the plane Z = %s; %s"
            % (fmt(r0), fmt(cx), fmt(cy), fmt(h), fmt(a), fmt(b), fmt(c), fmt(z0), ACT[mode]))
    text += (" The apex is %s below the block." % fmt(g) if g > 0 else
             " The apex touches the block's underside at one point." if g == 0 else
             " The apex is %s inside the block." % fmt(-g))
    return _touching("contact.apex", dict(a=a, b=b, c=c, r0=r0, h=h, mode=mode, g=g), text,
                     [cone_step("A", (cx, cy, 0), r0, 0, h),
                      box_step("B", (0, 0, z0), (a, b, c), mode=mode, target="A")],
                     mode, g, A, B, vk, ak, a * b * c, box_area(a, b, c), over, flat,
                     g < 0 and -2000 * g >= h)      # a smaller tip is beyond the float cross-check


@family("contact.ball_in_ball", "contact", ["R1", "R2"],
        [dict(R1="10", R2="6", mode=m, g="-3", _scales=ONE) for m in ("void", "intersect", "join")]
        + ladder(dict(R1="10", R2="6", mode="void"), "g")
        + ladder(dict(R1="10", R2="6", mode="intersect"), "g")
        + ladder(dict(R1="10", R2="6", mode="join"), "g", _mirror(INTO)),
        "A small sphere inside a large one, g short of touching it. At g = 0 the two are "
        "tangent from inside at one point; for g < 0 the small one comes out through the "
        "large one's surface. Every value is a rational multiple of pi.")
def contact_ball_in_ball(R1, R2, mode, g):
    d = R1 - R2 - g
    if not (0 < R2 < R1 and 0 < d < R1 + R2):
        raise ValueError("out of range")
    v1, v2 = PI * R1 ** 3 * 4 / 3, PI * R2 ** 3 * 4 / 3
    a1, a2 = 4 * PI * R1 * R1, 4 * PI * R2 * R2
    A, B = S.sphere(R1), S.sphere(R2, (d, 0, 0))
    if g < 0:
        lens = PI * (R1 + R2 - d) ** 2 * (d * d + 2 * d * (R1 + R2) - 3 * (R1 - R2) ** 2) / (12 * d)
        in2 = 2 * PI * R1 * (R2 - R1 + d) * (R2 + R1 - d) / (2 * d)   # the large sphere inside the small
        in1 = 2 * PI * R2 * (R1 - R2 + d) * (R1 + R2 - d) / (2 * d)   # the small sphere inside the large
    params = dict(R1=R1, R2=R2, mode=mode, g=g)
    text = "Spheres of radius %s at the origin and %s at (%s, 0, 0); " % (fmt(R1), fmt(R2), fmt(d))
    text += dict(DO, void="cut the second from the first.")[mode]
    text += (" The small sphere is inside the large one, %s clear of its surface." % fmt(g) if g > 0 else
             " The small sphere touches the large one from inside at one point." if g == 0 else
             " The small sphere comes %s out through the large one's surface." % fmt(-g))
    fam, sub = "contact.ball_in_ball", "contact"
    build = [sphere_step("A", (0, 0, 0), R1),
             sphere_step("K" if mode == "void" else "B", (d, 0, 0), R2,
                         mode="cut" if mode == "void" else mode, target="A")]
    if mode == "void":
        if g >= 0:
            return Core(fam, sub, params, text, build, gap_class(g, "nonmanifold"), ref=S.diff(A, B),
                        volume=v1 - v2, area=a1 + a2, stages=[v1, v1 - v2])
        v = v1 - lens
        return Core(fam, sub, params, text, build, _thin(g), ref=S.diff(A, B), volume=v,
                    area=a1 - in2 + in1, stages=[v1, v])
    if mode == "intersect":
        if g >= 0:
            return Core(fam, sub, params, text, build, gap_class(g, "degenerate"), ref=S.inter(A, B),
                        volume=v2, area=a2, stages=[v1, v2])
        return Core(fam, sub, params, text, build, _thin(g), ref=S.inter(A, B), volume=lens,
                    area=in1 + in2, stages=[v1, lens])
    if g >= 0:
        return Core(fam, sub, params, text, build, gap_class(g, "degenerate"), ref=S.union(A, B),
                    volume=v1, area=a1, stages=[v1, v1])
    v = v1 + v2 - lens
    return Core(fam, sub, params, text, build, _thin(g), ref=S.union(A, B), volume=v,
                area=a1 + a2 - in1 - in2, stages=[v1, v])


# =====================================================================================
# Features that run into each other
# =====================================================================================

OFFSETS = ["0.000001", "0.000003", "0.00001", "0.00002", "0.00005", "0.0001", "0.001", "0.01", "2"]
RATIOS = ["-0.01", "-0.001", "-0.0001", "-0.00005", "-0.00002", "-0.00001", "-0.000003", "-0.000001",
          "0.000001", "0.000003", "0.00001", "0.00002", "0.00005", "0.0001", "0.001", "0.01"]


@family("combo.cross_holes", "interaction", ["a", "b", "c", "r"],
        [dict(BLOCK, r="5", sweep="ratio", g="0"),
         dict(BLOCK, r="5", sweep="ratio", g="2", _scales=ONE),
         dict(BLOCK, r="5", sweep="ratio", g="-2", _scales=ONE),
         dict(BLOCK, r="5", sweep="kiss", g="-3", _scales=ONE)]
        + ladder(dict(BLOCK, r="5", sweep="ratio"), "g", RATIOS)
        + ladder(dict(BLOCK, r="5", sweep="offset"), "g", OFFSETS)
        + ladder(dict(BLOCK, r="5", sweep="kiss"), "g"),
        "A block with two through holes at right angles, the commonest way two features meet. "
        "ratio: the axes cross and the second hole's radius is r + g, through the equal case "
        "where the two intersection loops pinch into crossing ellipses. offset: equal holes "
        "whose axes miss by g. kiss: equal holes whose walls are g apart, touching at one "
        "point at g = 0 and opening a window into each other for g < 0. What the holes share "
        "has no elementary closed form away from the equal crossing; it is given between "
        "proven bounds.")
def combo_cross_holes(a, b, c, r, sweep, g):
    v0 = a * b * c
    r1 = r2 = r
    x1 = a / 3
    if sweep == "ratio":
        r2, x2 = r + g, x1
    elif sweep == "offset":
        if g < 0:
            raise ValueError("g >= 0")
        x2 = x1 + g
    else:
        x2 = x1 + 2 * r + g
    d = x2 - x1
    if not (r2 > 0 and x1 > r1 and x2 + r2 < a and 2 * r2 < c and 2 * r1 < b and x2 > r2):
        raise ValueError("the holes do not fit in the block")
    h1, h2 = PI * r1 * r1 * c, PI * r2 * r2 * b
    blk = S.box((0, 0, 0), (a, b, c))
    H1, H2 = S.cyl(r1, c, base=(x1, b / 2, 0)), S.cyl(r2, b, base=(x2, 0, c / 2), axis="+y")
    build = [box_step("A", (0, 0, 0), (a, b, c)),
             cyl_step("H1", (x1, b / 2, 0), r1, c, mode="cut", target="A"),
             cyl_step("H2", (x2, 0, c / 2), r2, b, "+y", mode="cut", target="A")]
    walls = box_area(a, b, c) - 2 * PI * r1 * r1 - 2 * PI * r2 * r2 + 2 * PI * r1 * c + 2 * PI * r2 * b
    params = dict(a=a, b=b, c=c, r=r, sweep=sweep, g=g)
    text = ("A %s x %s x %s block with a through hole of radius %s along Z at X = %s, Y = %s and "
            "one of radius %s along Y at X = %s, Z = %s. "
            % (fmt(a), fmt(b), fmt(c), fmt(r1), fmt(x1), fmt(b / 2), fmt(r2), fmt(x2), fmt(c / 2)))
    kw = {}
    if d == 0 and r1 == r2:
        shared, kw["area"] = Q(16) * r ** 3 / 3, walls - 16 * r * r
        klass, tail = "degenerate", "The axes cross and the holes are equal."
    elif d == 0:
        wide, thin = max(r1, r2), min(r1, r2)
        vlo, vhi = quad.crossed_volume(wide, thin)
        wlo, whi = quad.crossed_wide_face(wide, thin)
        shared = between(vlo, vhi, "unequal cylinders: the slice area 4 sqrt((a^2 - z^2)(b^2 - z^2)) is "
                         "concave in z, so the trapezoid rule is below its integral and the midpoint rule above")
        skin = between(3 * vlo / thin - whi * (wide - thin) / thin, 3 * vhi / thin - wlo * (wide - thin) / thin,
                       "three times the volume is a times the area on the wide cylinder plus b times the "
                       "area on the narrow one; the first is the integral of a concave function")
        kw["area"] = walls - skin
        klass, tail = _thin(g), "The axes cross; the second hole is %s %s." % (
            fmt(abs(g)), "wider" if g > 0 else "narrower")
    elif d >= 2 * r:
        if sweep != "kiss":
            raise ValueError("the holes do not meet")
        shared, kw["area"] = Q(0), walls
        klass = gap_class(g, "nonmanifold")
        tail = ("The holes touch at one point." if g == 0 else
                "The wall between the holes is %s thick at its thinnest." % fmt(g))
    else:
        shared = between(*quad.offset_volume(r, d),
                         "offset cylinders: the slice area 4 sqrt((r^2 - (w + d/2)^2)(r^2 - (w - d/2)^2)) is "
                         "concave in w, so the trapezoid rule is below its integral and the midpoint rule above")
        kw["area_hi"] = walls
        klass = _thin(g)
        tail = ("The axes miss each other by %s." % fmt(d) if sweep == "offset" else
                "The holes run %s into each other." % fmt(-g))
    v = v0 - h1 - h2 + shared
    return Core("combo.cross_holes", "interaction", params, text + tail, build, klass,
                ref=S.diff(blk, S.union(H1, H2)), volume=v, stages=[v0, v0 - h1, v],
                traps={"twice": v0 - h1 - h2} if d < 2 * r else {}, **kw)


@family("pattern.ring_touch", "pattern", ["R", "c", "r"],
        [dict(R="40", c="10", r="5", e="3", _scales=ONE), dict(R="40", c="10", r="5", e="-2", _scales=ONE)]
        + ladder(dict(R="40", c="10", r="5"), "e"),
        "A disc with six holes patterned on a circle of radius 2 r + e, so that neighbours "
        "are e apart. e = 0: each hole touches the next along a line. e < 0: the holes merge "
        "into a closed ring and the middle of the disc falls out as a second body.")
def pattern_ring_touch(R, c, r, e):
    Rc = 2 * r + e                      # with six holes the neighbours' centres are Rc apart
    if not (Rc > r * Q(3, 2) and Rc + r < R):
        raise ValueError("the ring does not fit")
    v0 = PI * R * R * c
    one = PI * r * r * c
    build = [cyl_step("A", (0, 0, 0), R, c), cyl_step("H", (Rc, 0, 0), r, c, mode="cut", target="A"),
             {"op": "pattern_circular", "feature": "H", "count": 6,
              "axis": {"point": P(0, 0, 0), "dir": P(0, 0, 1)}}]
    params = dict(R=R, c=c, r=r, e=e)
    text = ("A disc of radius %s and thickness %s about Z with six through holes of radius %s on a "
            "circle of radius %s: made as one hole at (%s, 0) and a circular pattern about Z. "
            % (fmt(R), fmt(c), fmt(r), fmt(Rc), fmt(Rc)))
    fam, sub = "pattern.ring_touch", "pattern"
    stages = [v0, v0 - one]
    if e >= 0:
        v = v0 - 6 * one
        area = 2 * PI * R * R + 2 * PI * R * c - 12 * PI * r * r + 12 * PI * r * c
        if e == 0:
            return Core(fam, sub, params, text + "Each hole touches the next along a line.", build,
                        "nonmanifold", volume=v, area=area, alts={"split": {"bodies": 2}},
                        stages=stages + [v], traps={"noop": v0 - one})
        klass = _thin(e)
        return Core(fam, sub, params, text + "The wall between neighbours is %s thick." % fmt(e), build,
                    klass, volume=v, area=area, stages=stages + [v], traps={"noop": v0 - one},
                    alts=_snap(klass, bodies=2))
    lens = lens2d(r, Rc)
    v = v0 - 6 * one + 6 * lens * c
    area = (2 * (PI * R * R - 6 * PI * r * r + 6 * lens) + 2 * PI * R * c
            + 6 * (2 * PI * r - 4 * r * acos(Rc / (2 * r))) * c)
    klass = _thin(e)
    return Core(fam, sub, params, text + "Neighbours overlap by %s; the middle of the disc is cut free." % fmt(-e),
                build, klass, volume=v, area=area, bodies=2, stages=stages + [v],
                traps={"noop": v0 - one}, alts=_snap(klass, bodies=1))
