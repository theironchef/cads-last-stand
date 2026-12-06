"""Two kinds of body the feature-chain families are made of, each with its exact volume
and its reference solid.

A turned body is a stack of pieces along Z, each a surface of revolution about the Z axis:

  ("cyl", r, h)              radius r for a height h
  ("cone", r0, r1, h)        radius r0 at the bottom to r1 at the top
  ("out", rc, rho, u0, u1)   radius rc + sqrt(rho^2 - u^2), u the height above the arc's
                             centre, from u0 to u1: a round on an outside corner
  ("in", rc, rho, u0, u1)    radius rc - sqrt(rho^2 - u^2): a round in an inside corner

A pill is a block whose four vertical edges are rounded to radius rho and whose top or
bottom loop of edges is then rounded to radius r2 (r2 <= rho; r2 = 0 leaves it sharp).

docs/DERIVATIONS.md ("Feature chains") has the integrals.
"""
from fractions import Fraction as Q

from . import solid as S
from .exact import PI, q, sqrt, asin
from .fam_base import strip, rational_sqrt


# --- turned bodies ---------------------------------------------------------------------

def piece_height(p):
    return p[2] if p[0] == "cyl" else p[3] if p[0] == "cone" else p[4] - p[3]


def height(profile):
    return sum((piece_height(p) for p in profile), Q(0))


def _ends(p):
    """The radius at the bottom and at the top of a piece (both rational)."""
    if p[0] == "cyl":
        return p[1], p[1]
    if p[0] == "cone":
        return p[1], p[2]
    _, rc, rho, u0, u1 = p
    s0, s1 = rational_sqrt(rho * rho - u0 * u0), rational_sqrt(rho * rho - u1 * u1)
    return (rc + s0, rc + s1) if p[0] == "out" else (rc - s0, rc - s1)


def bottom_radius(profile):
    return _ends(profile[0])[0]


def top_radius(profile):
    return _ends(profile[-1])[1]


def check(profile):
    for p in profile:
        if piece_height(p) <= 0:
            raise ValueError("a piece of the profile has no height")
        if min(_ends(p)) < 0:
            raise ValueError("the profile crosses the axis")
        if p[0] in ("out", "in"):
            _, rc, rho, u0, u1 = p
            if not (rho > 0 and -rho <= u0 < u1 <= rho and rc >= 0):
                raise ValueError("bad arc")
            if p[0] == "in" and rc < rho and u0 < 0 < u1:
                raise ValueError("the profile crosses the axis")
    return profile


def piece_volume(p):
    if p[0] == "cyl":
        return PI * p[1] * p[1] * p[2]
    if p[0] == "cone":
        _, r0, r1, h = p
        return PI * h * (r0 * r0 + r0 * r1 + r1 * r1) / 3
    kind, rc, rho, u0, u1 = p
    du = u1 - u0
    lune = strip(rho, u1) - strip(rho, u0)                 # the integral of sqrt(rho^2 - u^2)
    square = rho * rho * du - (u1 ** 3 - u0 ** 3) / 3      # the integral of rho^2 - u^2
    sign = 1 if kind == "out" else -1
    return PI * (rc * rc * du + sign * 2 * rc * lune + square)


def volume(profile):
    return sum((piece_volume(p) for p in profile), q(0))


def piece_side(p):
    """The area of the surface a piece's profile curve sweeps."""
    if p[0] == "cyl":
        return 2 * PI * p[1] * p[2]
    if p[0] == "cone":
        _, r0, r1, h = p
        return PI * (r0 + r1) * sqrt(h * h + (r0 - r1) ** 2)
    kind, rc, rho, u0, u1 = p
    turn = asin(u1 / rho) - asin(u0 / rho)                 # the angle the arc spans
    sign = 1 if kind == "out" else -1
    return 2 * PI * (rc * rho * turn + sign * rho * (u1 - u0))


def side(profile):
    return sum((piece_side(p) for p in profile), q(0))


def steps(profile):
    """The flat rings between consecutive pieces whose radii differ."""
    out = q(0)
    for p, n in zip(profile, profile[1:]):
        a, b = _ends(p)[1], _ends(n)[0]
        out = out + PI * abs(a * a - b * b)
    return out


def area(profile):
    """The whole surface of a solid turned body: its two end discs, its side, its steps."""
    rb, rt = bottom_radius(profile), top_radius(profile)
    return PI * rb * rb + PI * rt * rt + side(profile) + steps(profile)


def solid(profile, z0=0):
    """The reference solid of a turned body whose bottom is at height z0."""
    parts, z = [], Q(z0)
    for p in profile:
        h = piece_height(p)
        if p[0] == "cyl":
            if p[1] > 0:
                parts.append(S.cyl(p[1], h, base=(0, 0, z)))
        elif p[0] == "cone":
            parts.append(S.cone(p[1], p[2], h, base=(0, 0, z)))
        else:
            kind, rc, rho, u0, u1 = p
            centre = (0, 0, z - u0)
            ring = S.torus(rc, rho, centre) if rc > 0 else S.sphere(rho, centre)
            if kind == "out":
                body = S.union(ring, S.cyl(rc, h, base=(0, 0, z))) if rc > 0 else ring
            else:
                body = S.diff(S.cyl(rc, h, base=(0, 0, z)), ring)
            parts.append(S.inter(body, S.half((0, 0, -1), -z), S.half((0, 0, 1), z + h)))
        z += h
    return parts[0] if len(parts) == 1 else S.union(*parts)


def rim_cut(R, p):
    """What rounding the rim of a cylinder of radius R to radius p removes: a square corner
    of side p less a quarter disc, turned about the axis."""
    return 2 * PI * (p * p * (R - p / 2) - PI * p * p * (R - p) / 4 - p ** 3 / 3)


# --- pills -----------------------------------------------------------------------------

def plan_area(a, b, rho):
    """The area of an a x b rectangle with its corners rounded to radius rho."""
    return a * b - (4 - PI) * rho * rho


def pill_volume(a, b, c, rho, r2=0):
    """An a x b x c block, vertical edges rounded to rho, one end loop rounded to r2."""
    if not (0 <= r2 <= rho or (rho == 0 and r2 == 0)):
        raise ValueError("the end round must not be larger than the corner round")
    if not (2 * rho < min(a, b) and r2 < c):
        raise ValueError("the rounds must fit")
    v = plan_area(a, b, rho) * c
    if r2 > 0:
        # along the straight edges, a square corner less a quarter disc; around the four
        # corners together, the same section turned once about a corner's axis
        v = v - (1 - PI / 4) * r2 * r2 * 2 * (a + b - 4 * rho) - rim_cut(rho, r2)
    return v


def _rounded_prism(x0, y0, x1, y1, z0, z1, rho):
    if rho == 0:
        return [S.box((x0, y0, z0), (x1, y1, z1))]
    out = [S.box((x0 + rho, y0, z0), (x1 - rho, y1, z1)), S.box((x0, y0 + rho, z0), (x1, y1 - rho, z1))]
    for cx in (x0 + rho, x1 - rho):
        for cy in (y0 + rho, y1 - rho):
            out.append(S.cyl(rho, z1 - z0, base=(cx, cy, z0)))
    return out


def pill_solid(lo, hi, rho, r2=0, end="top"):
    """The reference solid of a pill between the corners lo and hi; `end` says which loop
    of edges carries the round r2."""
    (x0, y0, z0), (x1, y1, z1) = [tuple(Q(v) for v in p) for p in (lo, hi)]
    if r2 == 0:
        parts = _rounded_prism(x0, y0, x1, y1, z0, z1, rho)
        return parts[0] if len(parts) == 1 else S.union(*parts)
    zc = z1 - r2 if end == "top" else z0 + r2             # the height of the round's centres
    slab = (z0, zc) if end == "top" else (zc, z1)
    parts = _rounded_prism(x0, y0, x1, y1, slab[0], slab[1], rho)
    parts += _rounded_prism(x0 + r2, y0 + r2, x1 - r2, y1 - r2, z0, z1, rho - r2)
    for y in (y0 + r2, y1 - r2):
        parts.append(S.cyl(r2, x1 - x0 - 2 * rho, base=(x0 + rho, y, zc), axis="+x"))
    for x in (x0 + r2, x1 - r2):
        parts.append(S.cyl(r2, y1 - y0 - 2 * rho, base=(x, y0 + rho, zc), axis="+y"))
    for cx in (x0 + rho, x1 - rho):
        for cy in (y0 + rho, y1 - rho):
            parts.append(S.torus(rho - r2, r2, (cx, cy, zc)) if rho > r2 else S.sphere(r2, (cx, cy, zc)))
    return S.inter(S.union(*parts), S.half((0, 0, -1), -z0), S.half((0, 0, 1), z1))


def corner_picks(lo, hi, rho, z):
    """A point on each of the four corner arcs of a rounded rectangle at height z: the
    3-4-5 point of the arc, so its coordinates are exact."""
    (x0, y0), (x1, y1) = lo, hi
    out = []
    for cx, sx in ((x0 + rho, -1), (x1 - rho, 1)):
        for cy, sy in ((y0 + rho, -1), (y1 - rho, 1)):
            out.append((cx + sx * rho * Q(3, 5), cy + sy * rho * Q(4, 5), z))
    return out


def side_mids(lo, hi, z):
    """The midpoint of each of the four straight sides of a rectangle at height z."""
    (x0, y0), (x1, y1) = lo, hi
    return [((x0 + x1) / 2, y0, z), ((x0 + x1) / 2, y1, z), (x0, (y0 + y1) / 2, z), (x1, (y0 + y1) / 2, z)]
