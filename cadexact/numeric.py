"""A numeric cross-check of a reference solid's volume, by line integration.

This is the one module that uses floats. Nothing it computes is ever stored as an
expected value: it is a third opinion, good to about a part in a thousand, between
the closed form (exact) and the subdivision bounds (proven but coarse).

For each line parallel to Z through a grid of (x, y) points the length of the line
inside the solid is exact up to rounding: every primitive meets a line in at most
two intervals, and the set operations become interval arithmetic. The volume is
the sum of those lengths times the grid cell area.
"""
from math import sqrt
from . import bezier
from . import solid as S

INF = float("inf")


def _f(v):
    return tuple(float(x) for x in v)


def compile_node(n):
    """A reference solid with float numbers, and round boxes expanded into primitives."""
    k = n[0]
    if k == "box":
        return ("box", _f(n[1]), _f(n[2]))
    if k in ("cyl", "cone", "sphere", "torus"):
        return (k,) + tuple(float(x) for x in n[1:])
    if k == "half":
        return ("half", _f(n[1]), float(n[2]))
    if k == "rbox":
        lo, hi, r = n[1], n[2], n[3]
        parts = []
        for i in range(3):
            a, b = list(lo), list(hi)
            a[i] -= r
            b[i] += r
            if all(u < v for u, v in zip(a, b)):       # a flat core has no slab on this axis
                parts.append(S.box(a, b))
        for i in range(3):          # edges along axis i
            j, m = (i + 1) % 3, (i + 2) % 3
            ax = "+xyz"[0] + "xyz"[i]
            for u in (lo[j], hi[j]):
                for v in (lo[m], hi[m]):
                    base = [0, 0, 0]
                    base[i], base[j], base[m] = lo[i], u, v
                    parts.append(S.cyl(r, hi[i] - lo[i], base=base, axis=ax))
        for x in (lo[0], hi[0]):
            for y in (lo[1], hi[1]):
                for z in (lo[2], hi[2]):
                    parts.append(S.sphere(r, (x, y, z)))
        return compile_node(S.union(*parts))
    if k == "prism":
        return ("prism", bezier.polyline(n[1], 64), float(n[2]), _f(bezier.hull_box(n[1])))
    if k == "turn":
        return ("turn", bezier.polyline(n[1], 64))
    if k in ("tube", "band"):
        return (k, bezier.polyline(n[1], 48)) + tuple(float(x) for x in n[2:])
    if k == "rim":
        return ("rim", bezier.polyline(n[1], 48), float(n[2]), n[3], float(n[4]))
    if k in ("union", "inter"):
        kids = [compile_node(c) for c in n[1]]
        if k == "union" and len(kids) > 8:
            # with each piece's reach in X and Y, so that a line along Z skips the rest
            boxes = [S.bbox(c) for c in n[1]]
            if all(b is not None for b in boxes):
                return (k, kids, [(float(b[0][0]), float(b[0][1]), float(b[1][0]), float(b[1][1])) for b in boxes])
        return (k, kids)
    if k == "diff":
        return ("diff", compile_node(n[1]), compile_node(n[2]))
    if k == "pose":
        return ("pose", tuple(_f(r) for r in S.transpose(n[1])), _f(n[2]), compile_node(n[3]))
    if k == "scale":
        return ("scale", _f(n[1]), compile_node(n[2]))
    raise ValueError(k)


def _quad_le(a, b, c):
    """Intervals of t where a t^2 + b t + c <= 0."""
    if abs(a) < 1e-300:
        if abs(b) < 1e-300:
            return [(-INF, INF)] if c <= 0 else []
        t = -c / b
        return [(-INF, t)] if b > 0 else [(t, INF)]
    disc = b * b - 4 * a * c
    if disc <= 0:
        return [] if a > 0 else [(-INF, INF)]
    s = sqrt(disc)
    t0, t1 = (-b - s) / (2 * a), (-b + s) / (2 * a)
    if t0 > t1:
        t0, t1 = t1, t0
    return [(t0, t1)] if a > 0 else [(-INF, t0), (t1, INF)]


def _clip(iv, lo, hi):
    out = []
    for a, b in iv:
        a, b = max(a, lo), min(b, hi)
        if a < b:
            out.append((a, b))
    return out


def _slab(o, d, lo, hi):
    """The t range where lo <= o + t d <= hi."""
    if abs(d) < 1e-300:
        return (-INF, INF) if lo <= o <= hi else None
    a, b = (lo - o) / d, (hi - o) / d
    return (a, b) if a < b else (b, a)


def _union(a, b):
    iv = sorted(a + b)
    out = []
    for x in iv:
        if out and x[0] <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], x[1]))
        else:
            out.append(x)
    return out


def _inter(a, b):
    out = []
    for x in a:
        for y in b:
            lo, hi = max(x[0], y[0]), min(x[1], y[1])
            if lo < hi:
                out.append((lo, hi))
    return sorted(out)


def _diff(a, b):
    out = a
    for y in b:
        nxt = []
        for x in out:
            if y[1] <= x[0] or y[0] >= x[1]:
                nxt.append(x)
                continue
            if x[0] < y[0]:
                nxt.append((x[0], y[0]))
            if y[1] < x[1]:
                nxt.append((y[1], x[1]))
        out = nxt
    return out


def _rim_top(n, d):
    """The z interval of a "rim" at a point d inside its wall (d < 0: outside), or None."""
    h, how, r = n[2], n[3], n[4]
    if how == "inset":
        return (0.0, h) if d >= r else None
    if d < 0:
        return (h - r + sqrt(r * r - (r + d) ** 2), h) if how == "flare" and -d < r else None
    if how == "flare" or d >= r:
        return (0.0, h)
    return (0.0, h - r + d) if how == "chamfer" else (0.0, h - r + sqrt(r * r - (r - d) ** 2))


def chord(n, o, d):
    """Sorted disjoint t intervals where the line o + t d is inside the compiled solid."""
    k = n[0]
    if k == "box":
        lo, hi = -INF, INF
        for i in range(3):
            s = _slab(o[i], d[i], n[1][i], n[2][i])
            if s is None:
                return []
            lo, hi = max(lo, s[0]), min(hi, s[1])
        return [(lo, hi)] if lo < hi else []
    if k == "sphere":
        return _quad_le(d[0] * d[0] + d[1] * d[1] + d[2] * d[2],
                        2 * (o[0] * d[0] + o[1] * d[1] + o[2] * d[2]),
                        o[0] * o[0] + o[1] * o[1] + o[2] * o[2] - n[1] * n[1])
    if k == "cyl" or k == "cone":
        h = n[2] if k == "cyl" else n[3]
        s = _slab(o[2], d[2], 0.0, h)
        if s is None:
            return []
        if k == "cyl":
            r0, kk = n[1], 0.0
        else:
            r0, kk = n[1], (n[2] - n[1]) / h
        # x^2 + y^2 - (r0 + kk z)^2 <= 0
        rz, dz = r0 + kk * o[2], kk * d[2]
        iv = _quad_le(d[0] * d[0] + d[1] * d[1] - dz * dz,
                      2 * (o[0] * d[0] + o[1] * d[1] - rz * dz),
                      o[0] * o[0] + o[1] * o[1] - rz * rz)
        return _clip(iv, s[0], s[1])
    if k == "prism":
        s = _slab(o[2], d[2], 0.0, n[2])
        if s is None:
            return []
        x0, y0, x1, y1 = n[3]                       # a line that misses the outline's box misses it
        u, v = _slab(o[0], d[0], x0, x1), _slab(o[1], d[1], y0, y1)
        if u is None or v is None or max(u[0], v[0]) > min(u[1], v[1]):
            return []
        return _clip(bezier.crossings(n[1], (o[0], o[1]), (d[0], d[1])), s[0], s[1])
    if k in ("turn", "rim", "tube", "band"):
        if abs(d[0]) > 1e-12 or abs(d[1]) > 1e-12:
            raise ValueError("a %s is only integrated along Z" % k)
        if k == "turn":
            z = bezier.crossings(n[1], (sqrt(o[0] * o[0] + o[1] * o[1]), 0.0), (0.0, 1.0))
        elif k in ("tube", "band"):
            off = abs(bezier.depth(n[1], o[0], o[1]))
            up = (sqrt(max(n[2] ** 2 - off * off, 0.0)) if k == "tube" else n[3] / 2 if off < n[2] / 2 else 0.0)
            z = [(-up, up)] if up else []
        else:
            top = _rim_top(n, bezier.depth(n[1], o[0], o[1]))
            z = [top] if top else []
        iv = [((a - o[2]) / d[2], (b - o[2]) / d[2]) for a, b in z]
        return sorted((a, b) if a < b else (b, a) for a, b in iv)
    if k == "torus":
        if abs(d[0]) > 1e-12 or abs(d[1]) > 1e-12:
            raise ValueError("a torus is only integrated along its own axis")
        rho = sqrt(o[0] * o[0] + o[1] * o[1])
        q = n[2] * n[2] - (rho - n[1]) ** 2
        if q <= 0:
            return []
        z = sqrt(q)
        a, b = (-z - o[2]) / d[2], (z - o[2]) / d[2]
        return [(a, b)] if a < b else [(b, a)]
    if k == "half":
        nd = n[1][0] * d[0] + n[1][1] * d[1] + n[1][2] * d[2]
        no = n[1][0] * o[0] + n[1][1] * o[1] + n[1][2] * o[2]
        return _quad_le(0.0, nd, no - n[2])
    if k == "union":
        out, kids = [], n[1]
        if len(n) > 2 and d[0] == 0 and d[1] == 0:
            x, y = o[0], o[1]
            kids = [c for c, b in zip(kids, n[2]) if b[0] <= x <= b[2] and b[1] <= y <= b[3]]
        for c in kids:
            out = _union(out, chord(c, o, d))
        return out
    if k == "inter":
        out = [(-INF, INF)]
        for c in n[1]:
            out = _inter(out, chord(c, o, d))
            if not out:
                return []
        return out
    if k == "diff":
        a = chord(n[1], o, d)
        return _diff(a, chord(n[2], o, d)) if a else []
    if k == "scale":
        s = n[1]
        return chord(n[2], (o[0] / s[0], o[1] / s[1], o[2] / s[2]), (d[0] / s[0], d[1] / s[1], d[2] / s[2]))
    if k == "pose":
        Mt, t = n[1], n[2]
        p = (o[0] - t[0], o[1] - t[1], o[2] - t[2])
        o2 = tuple(Mt[i][0] * p[0] + Mt[i][1] * p[1] + Mt[i][2] * p[2] for i in range(3))
        d2 = tuple(Mt[i][0] * d[0] + Mt[i][1] * d[1] + Mt[i][2] * d[2] for i in range(3))
        return chord(n[3], o2, d2)
    raise ValueError(k)


def moments(node, n=320, root=None):
    """(volume, centre of mass, second moments about it) of a reference solid, by lines
    along Z through the middles of an n x n grid (floats)."""
    b = root or S.bbox(node)
    c = compile_node(node)
    lo, hi = _f(b[0]), _f(b[1])
    dx, dy = (hi[0] - lo[0]) / n, (hi[1] - lo[1]) / n
    m = [0.0] * 10                      # 1, x, y, z, xx, yy, zz, xy, yz, zx
    for i in range(n):
        x = lo[0] + (i + 0.5) * dx
        for j in range(n):
            y = lo[1] + (j + 0.5) * dy
            for a, b2 in chord(c, (x, y, 0.0), (0.0, 0.0, 1.0)):
                a, b2 = max(a, lo[2]), min(b2, hi[2])
                if b2 <= a:
                    continue
                l, z1, z2 = b2 - a, (b2 * b2 - a * a) / 2, (b2 ** 3 - a ** 3) / 3
                m[0] += l
                m[1] += x * l
                m[2] += y * l
                m[3] += z1
                m[4] += (x * x + dx * dx / 12) * l
                m[5] += (y * y + dy * dy / 12) * l
                m[6] += z2
                m[7] += x * y * l
                m[8] += y * z1
                m[9] += x * z1
    m = [v * dx * dy for v in m]
    vol = m[0]
    cen = [m[1] / vol, m[2] / vol, m[3] / vol]
    so = [[m[4], m[7], m[9]], [m[7], m[5], m[8]], [m[9], m[8], m[6]]]
    return vol, cen, [[so[i][j] - vol * cen[i] * cen[j] for j in range(3)] for i in range(3)]


def volume(node, base=24, depth=6, root=None):
    """The volume of a reference solid, by lines along Z over an adaptive grid (a float).

    The footprint of the bounding box starts as base x base cells. A cell whose centre
    value differs from the mean of its corners by more than a thousandth of the largest
    chord seen is split in four, up to `depth` times. Each final cell contributes its
    area times (2 centre + corner mean) / 3.
    """
    b = root or S.bbox(node)
    c = compile_node(node)
    lo, hi = _f(b[0]), _f(b[1])
    d = (0.0, 0.0, 1.0)
    cache = {}
    top = [0.0]

    def f(x, y):
        k = (x, y)
        v = cache.get(k)
        if v is None:
            v = 0.0
            for a, b2 in chord(c, (x, y, 0.0), d):
                a, b2 = max(a, lo[2]), min(b2, hi[2])
                if b2 > a:
                    v += b2 - a
            cache[k] = v
            if v > top[0]:
                top[0] = v
        return v

    def cell(x0, y0, x1, y1, level):
        xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
        mid = f(xm, ym)
        corners = (f(x0, y0) + f(x1, y0) + f(x0, y1) + f(x1, y1)) / 4
        if level == 0 or abs(mid - corners) <= 1e-3 * top[0]:
            return (x1 - x0) * (y1 - y0) * (2 * mid + corners) / 3
        return (cell(x0, y0, xm, ym, level - 1) + cell(xm, y0, x1, ym, level - 1)
                + cell(x0, ym, xm, y1, level - 1) + cell(xm, ym, x1, y1, level - 1))

    xs = [lo[0] + (hi[0] - lo[0]) * i / base for i in range(base + 1)]
    ys = [lo[1] + (hi[1] - lo[1]) * j / base for j in range(base + 1)]
    for x in xs:                       # a first pass, so that `top` is known before any cell decides
        for y in ys:
            f(x, y)
    total = 0.0
    for i in range(base):
        for j in range(base):
            total += cell(xs[i], ys[j], xs[i + 1], ys[j + 1], depth)
    return total
