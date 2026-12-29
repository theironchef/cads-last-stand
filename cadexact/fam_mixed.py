"""Rounds of different sizes in one part.

About one part in seven of a large set of real assemblies has rounds of two or more radii,
and one in three of those has four or more. Here each radius is a step of its own, and the
later rounds run over the earlier ones: a loop of edges is rounded after its corners have been
rounded to four different radii, so the round turns each corner on a torus of another size.

Every loop has one closed form. Take the round's section, a square corner of side k less a
quarter disc of radius k. Carried along a loop of length L that turns once, it sweeps
L A - 2 pi m inside a convex wall and L A + 2 pi m outside one, with A = (1 - pi/4) k^2 its
area and m = (5/6 - pi/4) k^3 its first moment about the wall. docs/DERIVATIONS.md ("Mixed
rounds") has the argument.
"""
from fractions import Fraction as Q

from . import shapes as T
from . import solid as S
from .exact import PI, q
from .item import Core, D, pick
from .fam_base import family, box_step, cyl_step, box_area, fmt
from .fam_turn import rim

SUB = "blend"
BLOCK = dict(a="60", b="40", c="25")


def _swept(L, k, out):
    """(volume, area gained by the round itself less the two strips it replaces) of a round of
    radius k along a loop of length L; `out` is 1 where the round lies outside the wall, -1
    where it lies inside."""
    vol = L * ((1 - PI / 4) * k * k) + out * PI * 2 * k ** 3 * (Q(5, 6) - PI / 4)
    skin = L * (PI * k / 2) + out * PI * 2 * k * k * (PI / 2 - 1)
    return vol, skin - L * k - (L * k + out * PI * k * k)


def _corners(lo, hi):
    """The rectangle's corners, each with the signs that point out of it, counter-clockwise
    from the lowest."""
    (x0, y0), (x1, y1) = lo, hi
    return [((x0, y0), (-1, -1)), ((x1, y0), (1, -1)), ((x1, y1), (1, 1)), ((x0, y1), (-1, 1))]


def _centres(lo, hi, rs):
    return [(x - sx * r, y - sy * r) for ((x, y), (sx, sy)), r in zip(_corners(lo, hi), rs)]


def _prism(lo, hi, rs, z0, z1):
    """A block whose four vertical edges are rounded, each to its own radius."""
    cut = []
    for ((x, y), (sx, sy)), r, (cx, cy) in zip(_corners(lo, hi), rs, _centres(lo, hi, rs)):
        if r > 0:
            cut.append(S.diff(S.box((min(x, cx), min(y, cy), z0), (max(x, cx), max(y, cy), z1)),
                              S.cyl(r, z1 - z0, base=(cx, cy, z0))))
    body = S.box((*lo, z0), (*hi, z1))
    return S.diff(body, S.union(*cut)) if cut else body


def _tube(lo, hi, rs, k, z, out):
    """The points within k of the loop that runs k outside (out = 1) or inside (-1) the rounded
    rectangle's wall at height z."""
    (x0, y0), (x1, y1) = lo, hi
    r0, r1, r2, r3 = rs
    e = out * k
    bars = [((x0 + r0, y0 - e, z), x1 - r1 - x0 - r0, "+x"), ((x0 + r3, y1 + e, z), x1 - r2 - x0 - r3, "+x"),
            ((x0 - e, y0 + r0, z), y1 - r3 - y0 - r0, "+y"), ((x1 + e, y0 + r1, z), y1 - r2 - y0 - r1, "+y")]
    parts = [S.cyl(k, h, base=p, axis=ax) for p, h, ax in bars if h > 0]
    for (_, (sx, sy)), r, (cx, cy) in zip(_corners(lo, hi), rs, _centres(lo, hi, rs)):
        far = r + e + k
        quarter = S.box((min(cx, cx + sx * far), min(cy, cy + sy * far), z - k),
                        (max(cx, cx + sx * far), max(cy, cy + sy * far), z + k))
        parts.append(S.inter(S.torus(r + e, k, (cx, cy, z)) if r + e > 0 else S.sphere(k, (cx, cy, z)), quarter))
    return S.union(*parts)


def _inset(lo, hi, rs, k):
    return tuple(v + k for v in lo), tuple(v - k for v in hi), [r - k for r in rs]


def _capped(lo, hi, rs, z0, z1, k, top):
    """That block with the loop round its top (or its bottom) rounded to radius k."""
    zc = z1 - k if top else z0 + k
    a, b, ss = _inset(lo, hi, rs, k)
    ends = (z0, zc) if top else (zc, z1)
    return S.inter(S.union(_prism(lo, hi, rs, *ends), _prism(a, b, ss, z0, z1), _tube(lo, hi, rs, k, zc, -1)),
                   S.half((0, 0, 1), z1), S.half((0, 0, -1), -z0))


def _flared(lo, hi, rs, k, z, up):
    """The rounded rectangle opened outward by a round of radius k: from its own size at height
    z - k to k wider at z (up), or from k wider at z to its own size at z + k."""
    a, b, ss = _inset(lo, hi, rs, -k)
    z0, z1 = (z - k, z) if up else (z, z + k)
    return S.diff(_prism(a, b, ss, z0, z1), _tube(lo, hi, rs, k, z0 if up else z1, 1))


def _length(w, l, rs):
    return 2 * (w + l) - (2 - PI / 2) * sum(rs, Q(0))


def _plan(w, l, rs):
    return w * l - (1 - PI / 4) * sum((r * r for r in rs), Q(0))


def _fits(w, l, rs):
    r0, r1, r2, r3 = rs
    if min(rs) <= 0 or max(r0 + r1, r2 + r3) >= w or max(r0 + r3, r1 + r2) >= l:
        raise ValueError("the corner rounds must fit")


def _posts(lo, hi, rs, z, near):
    """One step for each vertical edge; the same radius twice over is one step with two edges."""
    w, l = hi[0] - lo[0], hi[1] - lo[1]
    # the next edge may be a round's, already drawn
    near = min(near, w - max(rs), l - max(rs))
    done, steps = [], []
    for r in rs:
        if r not in done:
            done.append(r)
            steps.append({"op": "fillet", "body": "A", "r": D(r),
                          "edges": [pick((x, y, z), near) for ((x, y), _), s in zip(_corners(lo, hi), rs) if s == r]})
    return steps


def _loop(lo, hi, rs, z, near):
    """A pick on each of the loop's eight edges: the middle of each straight one, and the
    3-4-5 point of each corner."""
    (x0, y0), (x1, y1) = lo, hi
    r0, r1, r2, r3 = rs
    out = []
    for u0, u1, at in ((x0 + r0, x1 - r1, lambda u: (u, y0, z)), (x0 + r3, x1 - r2, lambda u: (u, y1, z)),
                       (y0 + r0, y1 - r3, lambda u: (x0, u, z)), (y0 + r1, y1 - r2, lambda u: (x1, u, z))):
        out.append(pick(at((u0 + u1) / 2), min((u1 - u0) / 2, near)))
    for (_, (sx, sy)), r, (cx, cy) in zip(_corners(lo, hi), rs, _centres(lo, hi, rs)):
        out.append(pick((cx + sx * r * Q(3, 5), cy + sy * r * Q(4, 5), z), min(r / 2, near)))
    return out



WAY = "the corners taken counter-clockwise from the one nearest the origin"


# =====================================================================================
# four vertical edges, four radii
# =====================================================================================

def _r4(rows, base):
    return [dict(base, **dict(zip(("r1", "r2", "r3", "r4"), row))) for row in rows]


@family("blend.mixed_edges", SUB, ["a", "b", "c", "r1", "r2", "r3", "r4"],
        _r4([("2", "4", "8", "12"), ("1", "1", "10", "10"), ("5", "15", "5", "15"), ("0.5", "1", "2", "20"),
             ("0.1", "3", "0.1", "9"), ("18", "18", "18", "3"), ("6", "7", "8", "9"), ("0.01", "0.1", "1", "10"),
             ("30", "10", "3", "1"), ("19", "1", "19", "1")], BLOCK),
        "A block whose four vertical edges are rounded to two, three or four different radii, from 0.01 to 30, "
        "a step for each radius.")
def mixed_edges(a, b, c, r1, r2, r3, r4):
    rs = [r1, r2, r3, r4]
    _fits(a, b, rs)
    lo, hi = (Q(0), Q(0)), (a, b)
    steps = _posts(lo, hi, rs, c / 2, min(a, b, c / 2))
    v0 = a * b * c
    stages, v = [v0], q(v0)
    for st in steps:
        v = v - (1 - PI / 4) * len(st["edges"]) * Q(st["r"]) ** 2 * c
        stages.append(v)
    text = ("A %s x %s x %s block with a corner at the origin; then its four vertical edges rounded to the radii %s, %s, %s "
            "and %s, %s, one step for each different radius."
            % (fmt(a), fmt(b), fmt(c), fmt(r1), fmt(r2), fmt(r3), fmt(r4), WAY))
    return Core("blend.mixed_edges", SUB, dict(a=a, b=b, c=c, r1=r1, r2=r2, r3=r3, r4=r4), text,
                [box_step("A", (0, 0, 0), (a, b, c))] + steps, ref=_prism(lo, hi, rs, Q(0), c), volume=v,
                area=2 * _plan(a, b, rs) + _length(a, b, rs) * c, bbox=((0, 0, 0), (a, b, c)), stages=stages,
                traps={"every edge at the first radius": v0 - (1 - PI / 4) * 4 * r1 * r1 * c})


# =====================================================================================
# a block rounded all over, no two sizes the same
# =====================================================================================

@family("blend.mixed_block", SUB, ["a", "b", "c", "r1", "r2", "r3", "r4", "top", "low"],
        [dict(BLOCK, **dict(zip(("r1", "r2", "r3", "r4", "top", "low"), row))) for row in (
            ("4", "6", "8", "12", "3", "1"), ("5", "5", "10", "10", "2", "4"), ("8", "8", "8", "8", "5", "2"),
            ("10", "3", "10", "3", "2.5", "0.5"), ("15", "4", "6", "4", "3.5", "3"), ("6", "6", "6", "6", "6", "3"),
            ("18", "2", "2", "18", "1", "1.5"), ("3", "4", "5", "6", "0.2", "2.5"), ("9", "9", "2", "2", "1.9", "1.8"),
            ("12", "7", "12", "7", "5", "6"), ("2", "20", "2", "10", "0.05", "1.5"), ("5", "9", "14", "16", "4.5", "0.3"))],
        "A block rounded all over with no two kinds of edge alike: its vertical edges to up to four radii, "
        "then the loop round its top to another, then the loop round its bottom to another. The loops run "
        "over the corners already rounded, on a piece of a different torus at each.")
def mixed_block(a, b, c, r1, r2, r3, r4, top, low):
    rs = [r1, r2, r3, r4]
    _fits(a, b, rs)
    if not (0 < top <= min(rs) and 0 < low <= min(rs) and top + low < c):
        raise ValueError("the loops' rounds must fit")
    lo, hi = (Q(0), Q(0)), (a, b)
    L = _length(a, b, rs)
    steps = _posts(lo, hi, rs, c / 2, min(a, b, c / 2))
    v0 = a * b * c
    stages, v = [v0], q(v0)
    for st in steps:
        v = v - (1 - PI / 4) * len(st["edges"]) * Q(st["r"]) ** 2 * c
        stages.append(v)
    area = 2 * _plan(a, b, rs) + L * c
    for k, z, near in ((top, c, c), (low, Q(0), c - top)):
        dv, da = _swept(L, k, -1)
        v, area = v - dv, area + da
        stages.append(v)
        steps.append({"op": "fillet", "body": "A", "r": D(k), "edges": _loop(lo, hi, rs, z, near)})
    text = ("A %s x %s x %s block with a corner at the origin; then its four vertical edges rounded to the radii %s, %s, %s "
            "and %s, %s, one step for each different radius; then all eight edges round its top face to radius %s; then all "
            "eight round its bottom face to radius %s."
            % (fmt(a), fmt(b), fmt(c), fmt(r1), fmt(r2), fmt(r3), fmt(r4), WAY, fmt(top), fmt(low)))
    ref = S.inter(_capped(lo, hi, rs, Q(0), c, top, True), _capped(lo, hi, rs, Q(0), c, low, False))
    dt, dl = _swept(L, top, -1)[0], _swept(L, low, -1)[0]
    return Core("blend.mixed_block", SUB, dict(a=a, b=b, c=c, r1=r1, r2=r2, r3=r3, r4=r4, top=top, low=low), text,
                [box_step("A", (0, 0, 0), (a, b, c))] + steps, ref=ref, volume=v, area=area,
                bbox=((0, 0, 0), (a, b, c)), stages=stages,
                traps={} if top == low else {"both loops at the top's radius": v + dl - dt,
                                             "both loops at the bottom's radius": v + dt - dl})


# =====================================================================================
# a stepped shaft
# =====================================================================================

@family("blend.mixed_shaft", SUB, ["R1", "R2", "R3", "h1", "h2", "h3", "f1", "f2", "k1", "k2", "k3"],
        [dict(zip(("R1", "h1", "k1", "f1", "R2", "h2", "k2", "f2", "R3", "h3", "k3"), row)) for row in (
            ("30", "10", "2", "5", "18", "20", "1", "3", "10", "25", "0.5"), ("20", "15", "1", "2", "14", "30", "0.5", "1", "10", "20", "2"),
            ("50", "8", "3", "10", "30", "25", "4", "6", "12", "30", "8"), ("12", "20", "0.2", "0.8", "10", "20", "0.4", "1", "8", "20", "0.6"),
            ("40", "5", "2.5", "12", "20", "40", "5", "4", "8", "15", "1.5"), ("25", "25", "0.1", "4", "15", "15", "3", "0.5", "8", "10", "6"),
            ("60", "12", "0.5", "20", "30", "50", "2", "15", "10", "40", "9"), ("16", "6", "1.5", "3", "10", "9", "2.5", "1", "5", "12", "4"),
            ("35", "30", "8", "7", "18", "30", "0.25", "6", "10", "30", "3"), ("22", "10", "0.2", "0.3", "20", "10", "0.4", "0.5", "18", "10", "0.6"))],
        "A shaft of three steps, each smaller than the last: the rim of every step rounded and the corner at the "
        "foot of the next one filled with a round, five radii in one part and five steps. Outside corners and "
        "inside corners lie next to each other with a flat ring left between them.")
def mixed_shaft(R1, h1, k1, f1, R2, h2, k2, f2, R3, h3, k3):
    if not (R1 - k1 > R2 + f1 and R2 - k2 > R3 + f2 and k3 < R3 and k1 < h1 and f1 + k2 < h2 and f2 + k3 < h3):
        raise ValueError("the rounds must not run into each other")
    top = lambda R, k: ("out", R - k, k, Q(0), k)
    foot = lambda R, f: ("in", R + f, f, -f, Q(0))
    prof = T.check([("cyl", R1, h1 - k1), top(R1, k1), foot(R2, f1), ("cyl", R2, h2 - f1 - k2), top(R2, k2),
                    foot(R3, f2), ("cyl", R3, h3 - f2 - k3), top(R3, k3)])
    z1, z2, H = h1, h1 + h2, h1 + h2 + h3
    v = PI * R1 * R1 * h1
    stages = [v]
    for R, h in ((R2, h2), (R3, h3)):
        v = v + PI * R * R * h
        stages.append(v)
    build = [cyl_step("A", (0, 0, 0), R1, h1), cyl_step("B", (0, 0, z1), R2, h2, mode="join", target="A"),
             cyl_step("C", (0, 0, z2), R3, h3, mode="join", target="A")]
    for r, R, z, sign, near in ((f1, R2, z1, 1, min(R1 - R2, h2)), (f2, R3, z2, 1, min(R2 - R3, h3)),
                                (k1, R1, z1, -1, min(h1, R1 - R2 - f1)), (k2, R2, z2, -1, min(h2 - f1, R2 - R3 - f2)),
                                (k3, R3, H, -1, h3 - f2)):
        build.append({"op": "fillet", "body": "A", "r": D(r), "edges": [pick(rim(R, z), min(near, R * Q(3, 5)))]})
        v = v + sign * _swept(PI * 2 * R, r, sign)[0]
        stages.append(v)
    whole = T.volume(prof)
    text = ("Three cylinders on the Z axis, one on top of the other and joined: radius %s and height %s from the origin, then "
            "radius %s and height %s, then radius %s and height %s. Then five rounds, one step each: the inside corner at the "
            "foot of the second to radius %s, the one at the foot of the third to %s, and the top rims of the first, the second "
            "and the third to %s, %s and %s."
            % tuple(fmt(x) for x in (R1, h1, R2, h2, R3, h3, f1, f2, k1, k2, k3)))
    return Core("blend.mixed_shaft", SUB, dict(R1=R1, h1=h1, k1=k1, f1=f1, R2=R2, h2=h2, k2=k2, f2=f2, R3=R3, h3=h3, k3=k3),
                text, build, ref=T.solid(prof), volume=whole, area=T.area(prof),
                bbox=((-R1, -R1, 0), (R1, R1, H)), stages=stages[:-1] + [whole], traps={"no rounds": stages[2]})


# =====================================================================================
# a pocket and a pad with three radii each
# =====================================================================================

_PLATE = dict(a="80", b="60", c="30")


def _work(rows):
    return [dict(_PLATE, **dict(zip(("w", "l", "h", "r1", "r2", "r3", "r4", "foot", "rim"), row))) for row in rows]


@family("blend.mixed_pocket", SUB, ["a", "b", "c", "w", "l", "h", "r1", "r2", "r3", "r4", "foot", "rim"],
        _work([("50", "30", "18", "8", "8", "8", "8", "3", "2"), ("50", "30", "18", "5", "7", "9", "11", "2", "4"),
               ("40", "40", "20", "10", "10", "4", "4", "4", "1"), ("60", "20", "10", "9", "9", "9", "9", "1", "5"),
               ("30", "30", "25", "6", "12", "6", "12", "5", "0.5"), ("50", "30", "15", "3", "3", "14", "14", "2.5", "8"),
               ("50", "30", "18", "8", "8", "8", "8", "8", "3"), ("20", "20", "12", "4", "5", "6", "7", "0.2", "6"),
               ("60", "40", "8", "15", "2", "15", "2", "1.5", "0.3"), ("45", "35", "22", "12", "9", "6", "3", "3", "10")]),
        "A block with a pocket in its top: the pocket's vertical edges rounded to up to four radii, the loop "
        "round its floor to another, and the loop round its mouth to another. The first two add material "
        "in inside corners and the last takes it off an outside edge.")
def mixed_pocket(a, b, c, w, l, h, r1, r2, r3, r4, foot, rim):
    rs = [r1, r2, r3, r4]
    _fits(w, l, rs)
    if not (0 < foot <= min(rs) and 0 < rim and foot + rim < h < c and w + 2 * rim < a and l + 2 * rim < b):
        raise ValueError("the pocket and its rounds must fit")
    lo, hi = ((a - w) / 2, (b - l) / 2), ((a + w) / 2, (b + l) / 2)
    zf, L = c - h, _length(w, l, rs)
    wall = min((a - w) / 2, (b - l) / 2)
    v0 = a * b * c
    stages, v = [v0, v0 - w * l * h], q(v0 - w * l * h)
    build = [box_step("A", (0, 0, 0), (a, b, c)), box_step("K", (*lo, zf), (w, l, h), mode="cut", target="A")]
    for st in _posts(lo, hi, rs, c - h / 2, min(h / 2, w, l, wall)):
        build.append(st)
        v = v + (1 - PI / 4) * len(st["edges"]) * Q(st["r"]) ** 2 * h
        stages.append(v)
    area = q(box_area(a, b, c)) + L * h                 # the floor makes up for the mouth
    dv, da = _swept(L, foot, -1)
    v, area = v + dv, area + da
    stages.append(v)
    build.append({"op": "fillet", "body": "A", "r": D(foot), "edges": _loop(lo, hi, rs, zf, min(h, wall))})
    dv, da = _swept(L, rim, 1)
    v, area = v - dv, area + da
    stages.append(v)
    build.append({"op": "fillet", "body": "A", "r": D(rim), "edges": _loop(lo, hi, rs, c, min(h - foot, wall))})
    text = ("A %s x %s x %s block with a corner at the origin; a pocket %s x %s and %s deep cut into the middle of its top. "
            "Then the pocket's four vertical edges rounded to the radii %s, %s, %s and %s, %s, one step for each different "
            "radius; then all eight edges round its floor to radius %s; then all eight round its mouth to radius %s."
            % (fmt(a), fmt(b), fmt(c), fmt(w), fmt(l), fmt(h), fmt(r1), fmt(r2), fmt(r3), fmt(r4), WAY, fmt(foot), fmt(rim)))
    hollow = S.union(_capped(lo, hi, rs, zf, c, foot, False), _flared(lo, hi, rs, rim, c, True))
    return Core("blend.mixed_pocket", SUB, dict(a=a, b=b, c=c, w=w, l=l, h=h, r1=r1, r2=r2, r3=r3, r4=r4, foot=foot, rim=rim),
                text, build, ref=S.diff(S.box((0, 0, 0), (a, b, c)), hollow), volume=v, area=area,
                bbox=((0, 0, 0), (a, b, c)), stages=stages, traps={"no rounds": stages[1]})


@family("blend.mixed_pad", SUB, ["a", "b", "c", "w", "l", "h", "r1", "r2", "r3", "r4", "foot", "rim"],
        _work([("50", "30", "18", "8", "8", "8", "8", "3", "2"), ("50", "30", "18", "5", "7", "9", "11", "4", "2"),
               ("40", "40", "20", "10", "10", "4", "4", "1", "4"), ("60", "20", "10", "9", "9", "9", "9", "5", "1"),
               ("30", "30", "40", "6", "12", "6", "12", "0.5", "5"), ("50", "30", "15", "3", "3", "14", "14", "8", "2.5"),
               ("50", "30", "18", "8", "8", "8", "8", "3", "8"), ("20", "20", "12", "4", "5", "6", "7", "6", "0.5"),
               ("60", "40", "8", "15", "2", "15", "2", "0.3", "1.5"), ("45", "35", "22", "12", "9", "6", "3", "10", "3")]),
        "A block with a rectangular pad on its top: the pad's vertical edges rounded to up to four radii, the "
        "loop round its foot filled with a round of another, and the loop round its top rounded to "
        "another.")
def mixed_pad(a, b, c, w, l, h, r1, r2, r3, r4, foot, rim):
    rs = [r1, r2, r3, r4]
    _fits(w, l, rs)
    if not (0 < rim <= min(rs) and 0 < foot and foot + rim < h and w + 2 * foot < a and l + 2 * foot < b):
        raise ValueError("the pad and its rounds must fit")
    lo, hi = ((a - w) / 2, (b - l) / 2), ((a + w) / 2, (b + l) / 2)
    L = _length(w, l, rs)
    ledge = min((a - w) / 2, (b - l) / 2)
    v0 = a * b * c
    stages, v = [v0, v0 + w * l * h], q(v0 + w * l * h)
    build = [box_step("A", (0, 0, 0), (a, b, c)), box_step("B", (*lo, c), (w, l, h), mode="join", target="A")]
    for st in _posts(lo, hi, rs, c + h / 2, min(h / 2, w, l)):
        build.append(st)
        v = v - (1 - PI / 4) * len(st["edges"]) * Q(st["r"]) ** 2 * h
        stages.append(v)
    area = q(box_area(a, b, c)) + L * h
    dv, da = _swept(L, foot, 1)
    v, area = v + dv, area + da
    stages.append(v)
    build.append({"op": "fillet", "body": "A", "r": D(foot), "edges": _loop(lo, hi, rs, c, min(h, ledge))})
    dv, da = _swept(L, rim, -1)
    v, area = v - dv, area + da
    stages.append(v)
    build.append({"op": "fillet", "body": "A", "r": D(rim), "edges": _loop(lo, hi, rs, c + h, h - foot)})
    text = ("A %s x %s x %s block with a corner at the origin; a pad %s x %s and %s high joined to the middle of its top. Then "
            "the pad's four vertical edges rounded to the radii %s, %s, %s and %s, %s, one step for each different radius; "
            "then all eight edges round its foot filled with a round of radius %s; then all eight round its top to radius %s."
            % (fmt(a), fmt(b), fmt(c), fmt(w), fmt(l), fmt(h), fmt(r1), fmt(r2), fmt(r3), fmt(r4), WAY, fmt(foot), fmt(rim)))
    ref = S.union(S.box((0, 0, 0), (a, b, c)), _capped(lo, hi, rs, c, c + h, rim, True), _flared(lo, hi, rs, foot, c, False))
    return Core("blend.mixed_pad", SUB, dict(a=a, b=b, c=c, w=w, l=l, h=h, r1=r1, r2=r2, r3=r3, r4=r4, foot=foot, rim=rim),
                text, build, ref=ref, volume=v, area=area, bbox=((0, 0, 0), (a, b, c + h)), stages=stages,
                traps={"no rounds": stages[1]})
