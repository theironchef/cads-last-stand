"""Outlines with Bezier curves whose lengths are rational.

Most free-form outlines have an exact area (Green's theorem on polynomials) and no exact
length. The curves here have both. Read the plane as the complex numbers and take a curve
whose derivative is a square, P'(t) = s w(t)^2 with w a polynomial and s > 0: its speed is
s |w(t)|^2, a polynomial too, so its length, the moments of its length and the area of every
wall raised on it are rational when the numbers in w are. (These are the
Pythagorean-hodograph curves of Farouki and Sakkalis.) With w linear the curve is a cubic
with four control points, with w quadratic a quintic with six.

A curve's direction is twice the argument of w. So an outline is smooth where one piece's
last w is the next one's first (up to a positive factor), it has turned once round when w
has gone to -w, and the curvature along a cubic from w0 to w1 is 2 (w0 x w1) / (s |w|^4):
its least radius is known exactly as well.

An outline is a tuple of pieces run counter-clockwise, each a tuple of control points (pairs
of fractions): two for a line, four for a cubic, six for a quintic. A complex number is a
pair of fractions too.

The upper half of this module makes outlines and integrates over them exactly; the lower
half says where a rectangle lies relative to one (exact, for the proven bounds of
cadexact/solid.py) and follows it as a polyline (floats, for cadexact/numeric.py alone).
"""
from fractions import Fraction as Q
from functools import lru_cache
from math import comb

from .exact import sqrt, q

IN, MIX, OUT = 1, 0, -1


def freeze(outline):
    return tuple(tuple((Q(p[0]), Q(p[1])) for p in piece) for piece in outline)


# --- complex numbers as pairs ----------------------------------------------------------

def mul(a, b):
    return (a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0])


def add(*v):
    return (sum(x[0] for x in v), sum(x[1] for x in v))


def times(k, a):
    return (k * a[0], k * a[1])


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


# --- making outlines --------------------------------------------------------------------

def curve(start, ws, s=1):
    """The Bezier control points of the curve from `start` with P' = s w^2, w the polynomial
    with Bernstein coefficients ws (two: a cubic; three: a quintic)."""
    s = Q(s)
    if len(ws) == 2:
        a, b = ws
        steps = [times(s / 3, d) for d in (mul(a, a), mul(a, b), mul(b, b))]
    elif len(ws) == 3:
        a, b, c = ws
        steps = [times(s / 5, d) for d in (mul(a, a), mul(a, b),
                                           times(Q(1, 3), add(times(2, mul(b, b)), mul(a, c))),
                                           mul(b, c), mul(c, c))]
    else:
        raise ValueError("a cubic takes two coefficients and a quintic three")
    pts = [(Q(start[0]), Q(start[1]))]
    for d in steps:
        pts.append(add(pts[-1], d))
    return tuple(pts)


def chain(start, pieces, s=1):
    """Curves end to end, one for each list of coefficients."""
    out, at = [], start
    for ws in pieces:
        out.append(curve(at, ws, s))
        at = out[-1][-1]
    return out


def closed(pieces):
    """The outline of these pieces; refuses one that does not close or join."""
    o = freeze(pieces)
    for k, p in enumerate(o):
        if p[-1] != o[(k + 1) % len(o)][0]:
            raise ValueError("piece %d does not end where the next one starts" % k)
    if area(o) <= 0:
        raise ValueError("the outline does not run counter-clockwise")
    return o


def moved(outline, dx, dy):
    return tuple(tuple((p[0] + dx, p[1] + dy) for p in piece) for piece in outline)


def halve(piece):
    """A curve cut at its middle parameter (de Casteljau): two curves of the same degree."""
    left, right, pts = [], [], list(piece)
    while pts:
        left.append(pts[0])
        right.append(pts[-1])
        pts = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(pts, pts[1:])]
    return tuple(left), tuple(reversed(right))


def middle(piece):
    return halve(piece)[0][-1]


# --- exact integrals ----------------------------------------------------------------------

def _pmul(a, b):
    """The product of two polynomials given by Bernstein coefficients."""
    m, n = len(a) - 1, len(b) - 1
    return [sum(Q(comb(m, i) * comb(n, k - i), comb(m + n, k)) * a[i] * b[k - i]
                for i in range(max(0, k - n), min(m, k) + 1)) for k in range(m + n + 1)]


def _pint(a):
    """The integral over [0, 1] of a polynomial given by Bernstein coefficients."""
    return sum(a) / len(a)


def _xy(piece):
    n = len(piece) - 1
    x, y = [p[0] for p in piece], [p[1] for p in piece]
    return x, y, [n * (b - a) for a, b in zip(x, x[1:])], [n * (b - a) for a, b in zip(y, y[1:])]


def area(outline):
    """The area inside: the integral of x dy round the outline."""
    return sum(_pint(_pmul(x, dy)) for x, _, _, dy in map(_xy, outline))


def first_moments(outline):
    """The integrals of x and of y over the inside."""
    mx = my = Q(0)
    for x, y, dx, dy in map(_xy, outline):
        mx += _pint(_pmul(_pmul(x, x), dy)) / 2
        my -= _pint(_pmul(_pmul(y, y), dx)) / 2
    return mx, my


def _speed(piece):
    """The Bernstein coefficients of |P'|, for a curve whose speed is a polynomial: read back
    from the control points, not from the numbers the curve was made with."""
    _, _, dx, dy = _xy(piece)
    s2 = [a + b for a, b in zip(_pmul(dx, dx), _pmul(dy, dy))]     # degree 2 m, a square
    m = len(dx) - 1
    c2 = [Q(comb(2 * m, k)) * s2[k] for k in range(2 * m + 1)]
    root = sqrt(c2[0])
    if root.op != "q" or root.a == 0:
        raise ValueError("the speed is not a polynomial with fractions for coefficients")
    c = [root.a]
    for k in range(1, m + 1):
        c.append((c2[k] - sum(c[i] * c[k - i] for i in range(1, k))) / (2 * c[0]))
    if any(sum(c[i] * c[k - i] for i in range(max(0, k - m), min(m, k) + 1)) != c2[k] for k in range(2 * m + 1)):
        raise ValueError("the speed is not a polynomial")
    return [v / comb(m, i) for i, v in enumerate(c)]


def length(piece):
    """The exact length of a line (a square root) or of a curve with a polynomial speed."""
    if len(piece) == 2:
        return sqrt((piece[1][0] - piece[0][0]) ** 2 + (piece[1][1] - piece[0][1]) ** 2)
    return q(_pint(_speed(piece)))


def perimeter(outline):
    return sum((length(p) for p in outline), q(0))


def x_moment_of_length(piece):
    """The integral of x along the piece: 2 pi times it is the area the piece sweeps about
    the axis x = 0."""
    if len(piece) == 2:
        return length(piece) * ((piece[0][0] + piece[1][0]) / 2)
    return q(_pint(_pmul([p[0] for p in piece], _speed(piece))))


def least_radius(path):
    """A lower bound on the radius of curvature along a path of lines and curves, whichever way
    it bends, within about a hundredth of the least: |P'|^3 / |P' x P''|, each held between the
    least and the greatest of its Bernstein coefficients on every 32nd part of a curve. None for
    a path that is straight all along."""
    best = None
    for piece in path:
        if len(piece) == 2:
            continue
        bits = [piece]
        for _ in range(5):
            bits = [h for b in bits for h in halve(b)]
        for b in bits:
            _, _, dx, dy = _xy(b)
            m = len(dx) - 1
            ddx, ddy = [m * (v - u) for u, v in zip(dx, dx[1:])], [m * (v - u) for u, v in zip(dy, dy[1:])]
            turn = max(abs(u - v) for u, v in zip(_pmul(dx, ddy), _pmul(dy, ddx)))
            slow = min(_speed(b))
            if slow <= 0:
                raise ValueError("the curve all but stops")
            if turn and (best is None or slow ** 3 / turn < best):
                best = slow ** 3 / turn
    return best


# --- where a rectangle lies ------------------------------------------------------------------

@lru_cache(maxsize=None)
def _parts(outline):
    """The outline cut into parts, sixteen to a curve, each with the box of its control points, which holds it."""
    out = []
    for piece in outline:
        bits = [piece]
        for _ in range(4 if len(piece) > 2 else 0):
            bits = [h for b in bits for h in halve(b)]
        for b in bits:
            xs, ys = [p[0] for p in b], [p[1] for p in b]
            out.append((min(xs), min(ys), max(xs), max(ys), b[0], b[-1]))
    return out


@lru_cache(maxsize=None)
def hull_box(outline):
    ps = _parts(outline)
    return min(p[0] for p in ps), min(p[1] for p in ps), max(p[2] for p in ps), max(p[3] for p in ps)


def _line_misses(a, b, x0, y0, x1, y1):
    """Whether the rectangle lies on one side of the line through a and b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    v = [dx * (y - a[1]) - dy * (x - a[0]) for x in (x0, x1) for y in (y0, y1)]
    return min(v) >= 0 or max(v) <= 0


def side(outline, x0, y0, x1, y1):
    """IN when the rectangle lies inside the outline, OUT when outside (up to the outline
    itself), MIX when undecided. Proven: a part of the outline that could enter the rectangle
    leaves it undecided; when none can, the whole rectangle is on one side, and a ray from
    its middle counts which. The ray may meet the chord of a part in place of the part
    itself: the middle is outside the box that holds both, so the count is the same."""
    parts = _parts(outline)
    for p in parts:
        if p[0] < x1 and p[2] > x0 and p[1] < y1 and p[3] > y0:
            if not (_is_line(outline, p) and _line_misses(p[4], p[5], x0, y0, x1, y1)):
                return MIX
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    inside = False
    for p in parts:
        a, b = p[4], p[5]
        if (a[1] > cy) != (b[1] > cy) and p[2] > cx:
            if p[0] >= cx or a[0] + (cy - a[1]) * (b[0] - a[0]) / (b[1] - a[1]) > cx:
                inside = not inside
    return IN if inside else OUT


@lru_cache(maxsize=None)
def _lines(outline):
    return {(p[0], p[1]) for p in outline if len(p) == 2}


def _is_line(outline, part):
    return (part[4], part[5]) in _lines(outline)


def distance2(outline, x0, y0, x1, y1):
    """Bounds on the square of the distance to the outline over a rectangle: no point of it is
    nearer than the first, none is farther than the second."""
    near = far = None
    for p in _parts(outline):
        dx, dy = max(p[0] - x1, x0 - p[2], 0), max(p[1] - y1, y0 - p[3], 0)
        d = dx * dx + dy * dy
        near = d if near is None or d < near else near
        e = p[4]                        # a point of the outline itself
        dx, dy = max(abs(x0 - e[0]), abs(x1 - e[0])), max(abs(y0 - e[1]), abs(y1 - e[1]))
        d = dx * dx + dy * dy
        far = d if far is None or d < far else far
    return Q(near), Q(far)


# --- floats, for the numeric cross-check only ---------------------------------------------------

def polyline(outline, n):
    """The outline as short segments (x0, y0, x1, y1), n to a curve."""
    out = []
    for piece in outline:
        c = [(float(x), float(y)) for x, y in piece]
        m = len(c) - 1
        steps = n if m > 1 else 1
        pts = []
        for i in range(steps + 1):
            t = i / steps
            w = [comb(m, k) * t ** k * (1 - t) ** (m - k) for k in range(m + 1)]
            pts.append((sum(a * p[0] for a, p in zip(w, c)), sum(a * p[1] for a, p in zip(w, c))))
        out += [a + b for a, b in zip(pts, pts[1:])]
    return out


def crossings(line, o, d):
    """The t intervals where o + t d (in the plane) is inside the polyline."""
    if abs(d[0]) < 1e-300 and abs(d[1]) < 1e-300:
        return [(-float("inf"), float("inf"))] if depth(line, o[0], o[1]) > 0 else []
    ts = []
    for x0, y0, x1, y1 in line:
        a = d[0] * (y0 - o[1]) - d[1] * (x0 - o[0])
        b = d[0] * (y1 - o[1]) - d[1] * (x1 - o[0])
        if (a > 0) != (b > 0):
            f = a / (a - b)
            x, y = x0 + f * (x1 - x0), y0 + f * (y1 - y0)
            ts.append(((x - o[0]) * d[0] + (y - o[1]) * d[1]) / (d[0] * d[0] + d[1] * d[1]))
    ts.sort()
    return [(ts[i], ts[i + 1]) for i in range(0, len(ts) - 1, 2) if ts[i] < ts[i + 1]]


def depth(line, x, y):
    """How far inside the polyline a point is (negative: outside)."""
    best, inside = float("inf"), False
    for x0, y0, x1, y1 in line:
        dx, dy = x1 - x0, y1 - y0
        t = ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy)
        t = 0.0 if t < 0 else 1.0 if t > 1 else t
        ex, ey = x0 + t * dx - x, y0 + t * dy - y
        e = ex * ex + ey * ey
        if e < best:
            best = e
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * dx / dy:
            inside = not inside
    best = best ** 0.5
    return best if inside else -best
