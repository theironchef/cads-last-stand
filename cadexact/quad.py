"""Proven bounds on integrals that have no elementary closed form.

Everything here is integer arithmetic. A function that is concave on an interval lies above
each of its chords and below each of its tangents, so on a uniform grid

    trapezoid rule  <=  integral  <=  midpoint rule.

Square roots are rounded down in the first sum and up in the second, so the two sums are
bounds whatever the rounding. docs/DERIVATIONS.md shows that each integrand used is concave.
"""
from fractions import Fraction as Q
from functools import lru_cache
from math import isqrt, lcm

N = 20000                 # cells; the bounds below agree to about 1 part in 10^8
S = 10 ** 30              # scale of each rounded term


def _concave(node, n, length):
    """Bounds on the integral over [0, length] of f, where f at the grid point j of 2n
    (even j: cell ends, odd j: cell middles) is sqrt(num) / den with (num, den) = node(j),
    num >= 0 and den > 0 integers, and f is concave."""
    below = 0
    for i in range(n + 1):
        num, den = node(2 * i)
        t = isqrt(num) * S // den
        below += t if i in (0, n) else 2 * t      # twice the trapezoid sum
    above = 0
    for i in range(n):
        num, den = node(2 * i + 1)
        above += (isqrt(num) + 1) * S // den + 1
    h = Q(length) / n
    return h * Q(below, 2 * S), h * Q(above, S)


def outward(lo, hi, digits=15):
    """Round an interval outward to `digits` significant digits, so it prints short."""
    def step(v):
        e = 0
        while abs(v) * Q(10) ** e < 10 ** (digits - 1):
            e += 1
        while abs(v) * Q(10) ** e >= 10 ** digits:
            e -= 1
        return e
    if lo == 0 or hi == 0:
        return lo, hi
    e = min(step(lo), step(hi))
    k = Q(10) ** e
    return Q((lo * k).__floor__()) / k, Q((hi * k).__ceil__()) / k


def _common(*vals):
    d = lcm(*(Q(v).denominator for v in vals))
    return d, [int(Q(v) * d) for v in vals]


@lru_cache(maxsize=None)
def crossed_volume(a, b, n=N):
    """Volume shared by two cylinders of radii a >= b whose axes cross at right angles:
    8 * integral over 0 <= z <= b of sqrt((a^2 - z^2)(b^2 - z^2))."""
    d, (pa, pb) = _common(a, b)
    m = 4 * n * n

    def node(j):
        return (pa * pa * m - pb * pb * j * j) * pb * pb * (m - j * j), m * d * d
    lo, hi = _concave(node, n, b)
    return outward(8 * lo, 8 * hi)


@lru_cache(maxsize=None)
def crossed_wide_face(a, b, n=N):
    """Area of the part of the wider cylinder (radius a) that lies inside the narrower
    (radius b <= a), axes crossing at right angles:
    8 a * integral over 0 <= y <= b of sqrt((b^2 - y^2) / (a^2 - y^2))."""
    d, (pa, pb) = _common(a, b)
    m = 4 * n * n

    def node(j):
        wide = pa * pa * m - pb * pb * j * j
        return pb * pb * (m - j * j) * wide, wide
    lo, hi = _concave(node, n, b)
    return outward(8 * Q(a) * lo, 8 * Q(a) * hi)


@lru_cache(maxsize=None)
def offset_volume(r, d, n=N):
    """Volume shared by two cylinders of radius r at right angles whose axes are d apart:
    8 * integral over 0 <= w <= r - d/2 of sqrt((r^2 - (w + d/2)^2)(r^2 - (w - d/2)^2))."""
    half = Q(d) / 2
    q, (pr, pd) = _common(r, half)
    m = 4 * n * n

    def node(j):
        u = (pr - pd) * j
        e = 2 * n * pd
        return (pr * pr * m - (u + e) ** 2) * (pr * pr * m - (u - e) ** 2), m * q * q
    lo, hi = _concave(node, n, Q(r) - half)
    return outward(8 * lo, 8 * hi)
