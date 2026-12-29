"""Reference solids: the point set an item denotes, and certified volume bounds for it.

A reference solid is a tree of tuples over a few primitives and the regularised set
operations. It is the second, independent description of every item: the closed-form
expected volume has to lie inside the bounds computed here by subdivision, with exact
fractions only. The bounds are coarse (a few percent), so they catch a wrong formula,
not a wrong ninth digit.

Primitives, all in their own frame:
  ("box", lo, hi)              lo <= p <= hi
  ("cyl", r, h)                x^2 + y^2 <= r^2, 0 <= z <= h
  ("cone", r0, r1, h)          radius r0 at z = 0 to r1 at z = h
  ("sphere", r)                centre at the origin
  ("torus", R, r)              axis Z, centre at the origin
  ("half", n, d)               n . p <= d
  ("rbox", lo, hi, r)          points within r of the box lo..hi
  ("prism", outline, h)        the plane region inside a closed outline, 0 <= z <= h
  ("rim", outline, h, how, r)  that prism with its top rim worked, or drawn in all round:
                               "round" (a quarter circle of radius r in place of the edge),
                               "chamfer" (r along the top and r down the wall), "flare" (the
                               rim opened outward by a round of radius r: the tool that rounds
                               a hole's mouth), "inset" (only what is r or more from the wall)
  ("turn", outline)            the outline in the half plane (distance from Z, z), turned
                               all the way about Z
  ("tube", path, r)            the points within r of a path in the plane z = 0
  ("band", path, w, h)         the points of -h/2 <= z <= h/2 whose distance from the path,
                               seen along Z, is w/2 or less
A path is a chain of pieces like an outline's, open or closed. An open one's tube and band
have round ends; swept() cuts them square.
An outline (cadexact/bezier.py) is a tuple of pieces run counter-clockwise, each a tuple of
control points: two for a line, four for a cubic Bezier curve, six for a quintic one.
Operations:
  ("union", [a, b, ...]), ("inter", [a, b, ...]), ("diff", a, b)
  ("pose", M, t, a)            the image of a under p -> M p + t (M a rotation)
  ("scale", f, a)              the image of a under p -> (f0 x, f1 y, f2 z), each factor > 0
"""
from fractions import Fraction as Q
from math import isqrt

from . import bezier

IDENT = ((Q(1), Q(0), Q(0)), (Q(0), Q(1), Q(0)), (Q(0), Q(0), Q(1)))


def V(*a):
    return tuple(Q(x) for x in a)


# --- rotations ---------------------------------------------------------------

def rot_axis(axis, c, s):
    """Rotation about a coordinate axis with cosine c and sine s (c^2 + s^2 = 1)."""
    c, s = Q(c), Q(s)
    if c * c + s * s != 1:
        raise ValueError("not a rotation")
    o, z = Q(1), Q(0)
    if axis == "x":
        return ((o, z, z), (z, c, -s), (z, s, c))
    if axis == "y":
        return ((c, z, s), (z, o, z), (-s, z, c))
    if axis == "z":
        return ((c, -s, z), (s, c, z), (z, z, o))
    raise ValueError(axis)


def matmul(A, B):
    return tuple(tuple(sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def matvec(A, v):
    return tuple(sum(A[i][k] * v[k] for k in range(3)) for i in range(3))


def transpose(A):
    return tuple(tuple(A[j][i] for j in range(3)) for i in range(3))


def is_rotation(M):
    return matmul(M, transpose(M)) == IDENT and det(M) == 1


def det(M):
    return (M[0][0] * (M[1][1] * M[2][2] - M[1][2] * M[2][1])
            - M[0][1] * (M[1][0] * M[2][2] - M[1][2] * M[2][0])
            + M[0][2] * (M[1][0] * M[2][1] - M[1][1] * M[2][0]))


# rotations that turn +Z onto another axis, for cylinders and cones along X or Y
AXIS_ROT = {
    "+z": IDENT,
    "+x": rot_axis("y", 0, 1),    # z -> x
    "+y": rot_axis("x", 0, -1),   # z -> y
}


def place(node, t=(0, 0, 0), M=IDENT):
    t = V(*t)
    if M == IDENT and t == (0, 0, 0):
        return node
    return ("pose", M, t, node)


def box(lo, hi):
    lo, hi = V(*lo), V(*hi)
    if not all(a < b for a, b in zip(lo, hi)):
        raise ValueError("empty box")
    return ("box", lo, hi)


def cyl(r, h, base=(0, 0, 0), axis="+z"):
    return place(("cyl", Q(r), Q(h)), base, AXIS_ROT[axis])


def cone(r0, r1, h, base=(0, 0, 0), axis="+z"):
    return place(("cone", Q(r0), Q(r1), Q(h)), base, AXIS_ROT[axis])


def sphere(r, c=(0, 0, 0)):
    return place(("sphere", Q(r)), c)


def torus(R, r, c=(0, 0, 0)):
    return place(("torus", Q(R), Q(r)), c)


def half(n, d):
    return ("half", V(*n), Q(d))


def scale(node, factors):
    """The solid stretched by a positive factor along each coordinate axis, about the origin."""
    f = V(*factors)
    if not all(x > 0 for x in f):
        raise ValueError("scale factors must be positive")
    return node if f == (1, 1, 1) else ("scale", f, node)


def rbox(lo, hi, r):
    return ("rbox", V(*lo), V(*hi), Q(r))


def prism(outline, h, base=(0, 0, 0), axis="+z"):
    return place(("prism", bezier.freeze(outline), Q(h)), base, AXIS_ROT[axis])


def rim(outline, h, how, r, base=(0, 0, 0)):
    if how not in ("round", "chamfer", "flare", "inset"):
        raise ValueError(how)
    return place(("rim", bezier.freeze(outline), Q(h), how, Q(r)), base)


def turn(outline):
    return ("turn", bezier.freeze(outline))


def swept(path, section):
    """The section ("disc", r) or ("rect", w, h) carried along a path in the plane z = 0, square
    to it all the way: the tube or the band, less what an open path's round ends add. Right only
    for a path that bends less tightly than the section is wide and keeps clear of itself."""
    path = bezier.freeze(path)
    size = tuple(Q(x) for x in section[1:])
    if section[0] == "disc":
        node, end = ("tube", path) + size, lambda p: sphere(size[0], (*p, 0))
    else:
        w, h = size
        node, end = ("band", path, w, h), lambda p: cyl(w / 2, h, base=(*p, -h / 2))
    a, b = path[0][0], path[-1][-1]
    if a == b:
        return node
    da = tuple(v - u for u, v in zip(a, path[0][1]))
    db = tuple(v - u for u, v in zip(path[-1][-2], b))
    return diff(node, union(inter(end(a), half((*da, 0), da[0] * a[0] + da[1] * a[1])),
                            inter(end(b), half((-db[0], -db[1], 0), -db[0] * b[0] - db[1] * b[1]))))


def union(*a):
    return ("union", list(a))


def inter(*a):
    return ("inter", list(a))


def diff(a, b):
    return ("diff", a, b)


# --- bounding boxes ------------------------------------------------------------

def bbox(n):
    """(lo, hi) of a box that contains the solid, or None for an unbounded one."""
    k = n[0]
    if k == "box":
        return n[1], n[2]
    if k == "cyl":
        r, h = n[1], n[2]
        return (-r, -r, Q(0)), (r, r, h)
    if k == "cone":
        r = max(n[1], n[2])
        return (-r, -r, Q(0)), (r, r, n[3])
    if k == "sphere":
        r = n[1]
        return (-r, -r, -r), (r, r, r)
    if k == "torus":
        R, r = n[1], n[2]
        return (-R - r, -R - r, -r), (R + r, R + r, r)
    if k == "half":
        return None
    if k == "rbox":
        r = n[3]
        return tuple(a - r for a in n[1]), tuple(a + r for a in n[2])
    if k in ("prism", "rim"):
        x0, y0, x1, y1 = bezier.hull_box(n[1])
        g = n[4] if k == "rim" and n[3] == "flare" else 0
        return (x0 - g, y0 - g, Q(0)), (x1 + g, y1 + g, n[2])
    if k in ("tube", "band"):
        x0, y0, x1, y1 = bezier.hull_box(n[1])
        g, z = (n[2], n[2]) if k == "tube" else (n[2] / 2, n[3] / 2)
        return (x0 - g, y0 - g, -z), (x1 + g, y1 + g, z)
    if k == "turn":
        x0, y0, x1, y1 = bezier.hull_box(n[1])
        return (-x1, -x1, y0), (x1, x1, y1)
    if k == "union":
        bs = [bbox(c) for c in n[1]]
        if any(b is None for b in bs):
            return None
        return (tuple(min(b[0][i] for b in bs) for i in range(3)),
                tuple(max(b[1][i] for b in bs) for i in range(3)))
    if k == "inter":
        bs = [b for b in (bbox(c) for c in n[1]) if b is not None]
        if not bs:
            return None
        return (tuple(max(b[0][i] for b in bs) for i in range(3)),
                tuple(min(b[1][i] for b in bs) for i in range(3)))
    if k == "diff":
        return bbox(n[1])
    if k == "scale":
        b = bbox(n[2])
        if b is None:
            return None
        return (tuple(b[0][i] * n[1][i] for i in range(3)), tuple(b[1][i] * n[1][i] for i in range(3)))
    if k == "pose":
        b = bbox(n[3])
        if b is None:
            return None
        pts = [matvec(n[1], (b[i][0], b[j][1], b[m][2])) for i in (0, 1) for j in (0, 1) for m in (0, 1)]
        return (tuple(min(p[i] for p in pts) + n[2][i] for i in range(3)),
                tuple(max(p[i] for p in pts) + n[2][i] for i in range(3)))
    raise ValueError(k)


# --- cell classification ---------------------------------------------------------
IN, MIX, OUT = 1, 0, -1


def _sq_range(a, b):
    """min and max of x^2 for a <= x <= b."""
    lo = Q(0) if a <= 0 <= b else min(a * a, b * b)
    return lo, max(a * a, b * b)


def _sqrt_bounds(s):
    """Fractions lo <= sqrt(s) <= hi, 2^-40 of a unit apart."""
    n, d = s.numerator, s.denominator
    k = 40
    lo = isqrt(n * d << (2 * k))
    den = d << k
    return Q(lo, den), Q(lo + 1, den)


def classify(n, c):
    """IN when the cell c = (lo, hi) lies in the solid, OUT when it misses it (up to its
    boundary), MIX when undecided."""
    k = n[0]
    lo, hi = c
    if k == "box":
        if all(n[1][i] <= lo[i] and hi[i] <= n[2][i] for i in range(3)):
            return IN
        if any(hi[i] <= n[1][i] or lo[i] >= n[2][i] for i in range(3)):
            return OUT
        return MIX
    if k == "sphere":
        r2 = n[1] * n[1]
        mn = mx = Q(0)
        for i in range(3):
            a, b = _sq_range(lo[i], hi[i])
            mn += a
            mx += b
        return IN if mx <= r2 else OUT if mn >= r2 else MIX
    if k == "cyl" or k == "cone":
        h = n[2] if k == "cyl" else n[3]
        if hi[2] <= 0 or lo[2] >= h:
            return OUT
        ax, bx = _sq_range(lo[0], hi[0])
        ay, by = _sq_range(lo[1], hi[1])
        mn, mx = ax + ay, bx + by
        if k == "cyl":
            rmin = rmax = n[1]
        else:
            z0, z1 = max(lo[2], Q(0)), min(hi[2], h)
            ra = n[1] + (n[2] - n[1]) * z0 / h
            rb = n[1] + (n[2] - n[1]) * z1 / h
            rmin, rmax = min(ra, rb), max(ra, rb)
        if mn >= rmax * rmax:
            return OUT
        if lo[2] >= 0 and hi[2] <= h and mx <= rmin * rmin:
            return IN
        return MIX
    if k == "torus":
        R, r = n[1], n[2]
        ax, bx = _sq_range(lo[0], hi[0])
        ay, by = _sq_range(lo[1], hi[1])
        p0 = _sqrt_bounds(ax + ay)[0]
        p1 = _sqrt_bounds(bx + by)[1]
        zmn, zmx = _sq_range(lo[2], hi[2])
        dmx = max((p0 - R) ** 2, (p1 - R) ** 2)
        dmn = Q(0) if p0 <= R <= p1 else min((p0 - R) ** 2, (p1 - R) ** 2)
        r2 = r * r
        return IN if zmx + dmx <= r2 else OUT if zmn + dmn >= r2 else MIX
    if k == "half":
        nv, d = n[1], n[2]
        mn = sum(nv[i] * (lo[i] if nv[i] >= 0 else hi[i]) for i in range(3))
        mx = sum(nv[i] * (hi[i] if nv[i] >= 0 else lo[i]) for i in range(3))
        return IN if mx <= d else OUT if mn >= d else MIX
    if k == "rbox":
        r2 = n[3] * n[3]
        mn = mx = Q(0)
        for i in range(3):
            l, h = n[1][i], n[2][i]
            da = max(l - lo[i], Q(0), lo[i] - h)
            db = max(l - hi[i], Q(0), hi[i] - h)
            far = max(da, db)
            near = Q(0) if (lo[i] <= h and hi[i] >= l) else min(da, db)
            mn += near * near
            mx += far * far
        return IN if mx <= r2 else OUT if mn >= r2 else MIX
    if k == "prism":
        if hi[2] <= 0 or lo[2] >= n[2]:
            return OUT
        x0, y0, x1, y1 = bezier.hull_box(n[1])
        if hi[0] <= x0 or lo[0] >= x1 or hi[1] <= y0 or lo[1] >= y1:
            return OUT
        w = bezier.side(n[1], lo[0], lo[1], hi[0], hi[1])
        return w if w != IN or (lo[2] >= 0 and hi[2] <= n[2]) else MIX
    if k == "turn":
        ax, bx = _sq_range(lo[0], hi[0])
        ay, by = _sq_range(lo[1], hi[1])
        return bezier.side(n[1], _sqrt_bounds(ax + ay)[0], lo[2], _sqrt_bounds(bx + by)[1], hi[2])
    if k == "rim":
        return _rim(n, lo, hi)
    if k in ("tube", "band"):
        near2, far2 = bezier.distance2(n[1], lo[0], lo[1], hi[0], hi[1])
        zmn, zmx = _sq_range(lo[2], hi[2])
        if k == "tube":
            r2 = n[2] * n[2]
            return IN if far2 + zmx <= r2 else OUT if near2 + zmn >= r2 else MIX
        r2, h2 = n[2] * n[2] / 4, n[3] * n[3] / 4
        return IN if far2 <= r2 and zmx <= h2 else OUT if near2 >= r2 or zmn >= h2 else MIX
    if k == "union":
        res = OUT
        for ch in n[1]:
            v = classify(ch, c)
            if v == IN:
                return IN
            if v == MIX:
                res = MIX
        return res
    if k == "inter":
        res = IN
        for ch in n[1]:
            v = classify(ch, c)
            if v == OUT:
                return OUT
            if v == MIX:
                res = MIX
        return res
    if k == "diff":
        a = classify(n[1], c)
        if a == OUT:
            return OUT
        b = classify(n[2], c)
        if b == IN:
            return OUT
        return IN if (a == IN and b == OUT) else MIX
    if k == "scale":
        return classify(n[2], (tuple(lo[i] / n[1][i] for i in range(3)), tuple(hi[i] / n[1][i] for i in range(3))))
    if k == "pose":
        # the cell in the child's frame: q = M^T (p - t), bounded coordinate by coordinate
        Mt = transpose(n[1])
        t = n[2]
        a = tuple(lo[i] - t[i] for i in range(3))
        b = tuple(hi[i] - t[i] for i in range(3))
        nlo, nhi = [], []
        for i in range(3):
            l = h = Q(0)
            for j in range(3):
                m = Mt[i][j]
                if m >= 0:
                    l += m * a[j]
                    h += m * b[j]
                else:
                    l += m * b[j]
                    h += m * a[j]
            nlo.append(l)
            nhi.append(h)
        return classify(n[3], (tuple(nlo), tuple(nhi)))
    raise ValueError(k)


def _rim(n, lo, hi):
    """classify for a "rim": from bounds on how far inside the wall (d) and below the top
    (e) the cell lies. Each worked rim keeps a set that grows with d and with e."""
    h, how, r = n[2], n[3], n[4]
    if hi[2] <= 0 or lo[2] >= h:
        return OUT
    side = bezier.side(n[1], lo[0], lo[1], hi[0], hi[1])
    near2, far2 = bezier.distance2(n[1], lo[0], lo[1], hi[0], hi[1])
    near, far = _sqrt_bounds(near2)[0], _sqrt_bounds(far2)[1]
    # the signed distance inside the wall, at its least and its most over the cell
    dmin, dmax = (near, far) if side == IN else (-far, -near) if side == OUT else (-far, far)

    def keeps(d, e):
        if how == "inset":
            return d >= r
        if how == "chamfer":
            return d >= 0 and d + e >= r
        if how == "round":
            return d >= 0 and (d >= r or e >= r or (r - d) ** 2 + (r - e) ** 2 <= r * r)
        return d >= 0 or (-d < r and e < r and (r + d) ** 2 + (r - e) ** 2 >= r * r)
    emin, emax = h - hi[2], h - lo[2]
    if how == "flare":                  # this one grows toward the top
        emin, emax = emax, emin
    if not keeps(dmax, emax):
        return OUT
    return IN if keeps(dmin, emin) and lo[2] >= 0 and hi[2] <= h else MIX


def _narrow(n, c):
    """The solid as the cell c sees it: the pieces of a union that miss the cell left out. They
    miss every part of it too, so its halves are classified alike with less to look at."""
    k = n[0]
    if k == "union" and len(n[1]) > 1:
        return ("union", [_narrow(ch, c) for ch in n[1] if classify(ch, c) != OUT])
    if k == "diff":
        return ("diff", _narrow(n[1], c), _narrow(n[2], c))
    return n


def _pieces(n):
    """How many pieces a union or a difference is made of."""
    return sum(map(_pieces, n[1])) if n[0] == "union" else _pieces(n[1]) + _pieces(n[2]) if n[0] == "diff" else 1


def volume_bounds(n, budget=20000, root=None):
    """Fractions (lo, hi) with lo <= volume <= hi, from at most `budget` cell tests.

    Cells that are neither inside nor outside are halved across their longest side,
    level by level, until the next level would pass the budget. Both ends are proven:
    every step is exact fraction arithmetic.
    `root` is a box (lo, hi) known to contain the solid; default: its bounding box.
    """
    if root is None:
        root = bbox(n)
    if root is None:
        raise ValueError("unbounded solid")
    # each cell with the pieces of the solid that still matter to it
    cells = [((tuple(Q(x) for x in root[0]), tuple(Q(x) for x in root[1])), n, _pieces(n))]
    vin = Q(0)
    used = 0
    while True:
        mixed = []
        for c, seen, many in cells:
            v = classify(seen, c)
            if v == IN:
                vin += _vol(c)
            elif v == MIX:
                if many > 8:
                    seen = _narrow(seen, c)
                    many = _pieces(seen)
                mixed.append((c, seen, many))
        used += len(cells)
        if not mixed or used + 2 * len(mixed) > budget:
            return vin, vin + sum((_vol(m[0]) for m in mixed), Q(0))
        cells = []
        for (lo, hi), seen, many in mixed:
            i = max(range(3), key=lambda j: (hi[j] - lo[j], -j))
            mid = (lo[i] + hi[i]) / 2
            h2 = list(hi)
            h2[i] = mid
            l2 = list(lo)
            l2[i] = mid
            cells.append(((lo, tuple(h2)), seen, many))
            cells.append(((tuple(l2), hi), seen, many))


def _vol(c):
    lo, hi = c
    return (hi[0] - lo[0]) * (hi[1] - lo[1]) * (hi[2] - lo[2])


def contains(n, p):
    """Whether the point p (three fractions) is in the solid; boundary points may go either way."""
    p = V(*p)
    v = classify(n, (p, p))
    return v != OUT


# --- JSON ------------------------------------------------------------------------

def to_json(n):
    if isinstance(n, Q):
        return str(n)
    if isinstance(n, (tuple, list)):
        return [to_json(x) for x in n]
    if isinstance(n, str):
        return n
    raise TypeError(type(n))


def from_json(j):
    if isinstance(j, str):
        return j
    k = j[0]
    f = lambda x: Q(x)
    fv = lambda v: tuple(Q(x) for x in v)
    if k == "box":
        return ("box", fv(j[1]), fv(j[2]))
    if k == "cyl":
        return ("cyl", f(j[1]), f(j[2]))
    if k == "cone":
        return ("cone", f(j[1]), f(j[2]), f(j[3]))
    if k == "sphere":
        return ("sphere", f(j[1]))
    if k == "torus":
        return ("torus", f(j[1]), f(j[2]))
    if k == "half":
        return ("half", fv(j[1]), f(j[2]))
    if k == "rbox":
        return ("rbox", fv(j[1]), fv(j[2]), f(j[3]))
    if k in ("tube", "band"):
        return (k, tuple(tuple(fv(p) for p in piece) for piece in j[1])) + tuple(f(x) for x in j[2:])
    if k in ("prism", "rim", "turn"):
        o = tuple(tuple(fv(p) for p in piece) for piece in j[1])
        return (k, o) if k == "turn" else (k, o, f(j[2])) if k == "prism" else (k, o, f(j[2]), j[3], f(j[4]))
    if k in ("union", "inter"):
        return (k, [from_json(x) for x in j[1]])
    if k == "diff":
        return ("diff", from_json(j[1]), from_json(j[2]))
    if k == "pose":
        return ("pose", tuple(fv(r) for r in j[1]), fv(j[2]), from_json(j[3]))
    if k == "scale":
        return ("scale", fv(j[1]), from_json(j[2]))
    raise ValueError(k)
