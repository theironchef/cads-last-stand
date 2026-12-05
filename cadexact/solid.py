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
Operations:
  ("union", [a, b, ...]), ("inter", [a, b, ...]), ("diff", a, b)
  ("pose", M, t, a)            the image of a under p -> M p + t (M a rotation)
  ("scale", f, a)              the image of a under p -> (f0 x, f1 y, f2 z), each factor > 0
"""
from fractions import Fraction as Q
from math import isqrt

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
    cells = [(tuple(Q(x) for x in root[0]), tuple(Q(x) for x in root[1]))]
    vin = Q(0)
    used = 0
    while True:
        mixed = []
        for c in cells:
            v = classify(n, c)
            if v == IN:
                vin += _vol(c)
            elif v == MIX:
                mixed.append(c)
        used += len(cells)
        if not mixed or used + 2 * len(mixed) > budget:
            return vin, vin + sum((_vol(c) for c in mixed), Q(0))
        cells = []
        for lo, hi in mixed:
            i = max(range(3), key=lambda j: (hi[j] - lo[j], -j))
            mid = (lo[i] + hi[i]) / 2
            h2 = list(hi)
            h2[i] = mid
            l2 = list(lo)
            l2[i] = mid
            cells.append((lo, tuple(h2)))
            cells.append((tuple(l2), hi))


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
    if k in ("union", "inter"):
        return (k, [from_json(x) for x in j[1]])
    if k == "diff":
        return ("diff", from_json(j[1]), from_json(j[2]))
    if k == "pose":
        return ("pose", tuple(fv(r) for r in j[1]), fv(j[2]), from_json(j[3]))
    if k == "scale":
        return ("scale", fv(j[1]), from_json(j[2]))
    raise ValueError(k)
