"""Two bodies side by side: what they share, and how far apart they are.

An assembly check asks two questions of a pair of bodies that are never joined: the volume
they share (interference) and the shortest distance between them (clearance). Both have
closed forms for the pairs here, and both are swept through contact: a gap g > 0 is a
clearance of g, g = 0 is contact (at a point, along a line, over a face, or over a whole
sphere), and g < 0 is an overlap with a known volume.

The expected volume of such an item is the sum of the two bodies' volumes. Where they
overlap, the reference solid is their union: a picture of the pair, not a body with that
volume. The part they share is checked on its own where it is thick enough to sample.
"""
from fractions import Fraction as Q

from . import solid as S
from .exact import PI, q, enclose
from .fam_base import (family, box_step, cyl_step, sphere_step, torus_step, box_area, segment, lens2d, cap,
                       gap_class, ladder, fmt, BLOCK)
from .fam_sketch import XY, circle, revolve_step, sketch_plane
from .item import Core, P, TAU, band

ASK = {"op": "measure", "what": ["interference", "clearance"]}


def _pair(name, params, text, build, a, b, g, shared, va, vb, area, bbox, deep=False, numeric=True):
    """A core for two bodies: `a` and `b` are their reference solids, `shared` the exact
    volume of their overlap (0 for g >= 0), and g the gap between them."""
    lo, hi = bbox
    reach = Q(max(Q(hi[i]) - Q(lo[i]) for i in range(3)))
    clear = q(g) if g > 0 else q(0)
    measures = {"interference": (q(shared), _band(shared, area)),
                "clearance": (clear, 2 * TAU + reach / 10 ** 9)}
    deltas = [("interference", S.inter(a, b), shared)] if deep else []
    return Core(name, "assembly", params, text, build + [dict(ASK)], gap_class(g, "degenerate"),
                ref=S.union(a, b), volume=va + vb, area=area, bbox=bbox, bodies=2, measures=measures,
                deltas=deltas, overlap=g < 0, numeric=numeric)


def _band(shared, area):
    """The shared part is bounded by pieces of both bodies' faces: each moved by TAU."""
    return band(enclose(q(shared), 200)[1], enclose(q(area), 200)[1])


DEEP = {"_scales": ["1"]}


# =====================================================================================
# two balls
# =====================================================================================

@family("asm.balls", "assembly", ["R1", "R2"],
        ladder(dict(R1="10", R2="6"), "g") + [dict(R1="10", R2="6", g="-4", **DEEP), dict(R1="10", R2="6", g="10", **DEEP)],
        "Two balls g apart: contact at a point at g = 0, and a lens of known volume for g < 0.")
def asm_balls(R1, R2, g):
    p = R1 + R2 + g
    if p <= abs(R1 - R2):
        raise ValueError("one ball inside the other")
    shared = q(0)
    if g < 0:
        h1 = (R2 - R1 + p) * (R2 + R1 - p) / (2 * p)
        h2 = (R1 - R2 + p) * (R1 + R2 - p) / (2 * p)
        shared = cap(R1, h1) + cap(R2, h2)
    text = ("Two separate bodies: a ball of radius %s at the origin and a ball of radius %s at (%s, 0, 0)."
            % (fmt(R1), fmt(R2), fmt(p)))
    return _pair("asm.balls", dict(R1=R1, R2=R2, g=g), text,
                 [sphere_step("A", (0, 0, 0), R1), sphere_step("B", (p, 0, 0), R2)],
                 S.sphere(R1), S.sphere(R2, (p, 0, 0)), g, shared,
                 PI * R1 ** 3 * Q(4, 3), PI * R2 ** 3 * Q(4, 3), PI * (R1 * R1 + R2 * R2) * 4,
                 ((-R1, -max(R1, R2), -max(R1, R2)), (p + R2, max(R1, R2), max(R1, R2))), deep=g <= -2)


# =====================================================================================
# a pin in a hole
# =====================================================================================

@family("asm.pin", "assembly", ["a", "b", "c", "r"],
        ladder(dict(BLOCK, r="5"), "g") + [dict(BLOCK, r="5", g="-1", **DEEP), dict(BLOCK, r="5", g="0.5", **DEEP)],
        "A pin in a through hole, the pin g smaller in radius than the hole: a clearance fit for "
        "g > 0, two coincident cylinders at g = 0, and an interference fit for g < 0, where the "
        "bodies share a sleeve of known volume.")
def asm_pin(a, b, c, r, g):
    rp = r - g
    if rp <= 0 or rp >= min(a, b) / 2:
        raise ValueError("no pin")
    x, y = a / 2, b / 2
    shared = PI * (rp * rp - r * r) * c if g < 0 else q(0)
    text = ("Two separate bodies: a %s x %s x %s block with a through hole of radius %s along Z at its centre, "
            "and a pin of radius %s and length %s on the same axis, flush with the block at both ends."
            % (fmt(a), fmt(b), fmt(c), fmt(r), fmt(rp), fmt(c)))
    block = S.diff(S.box((0, 0, 0), (a, b, c)), S.cyl(r, c, base=(x, y, 0)))
    return _pair("asm.pin", dict(a=a, b=b, c=c, r=r, g=g), text,
                 [box_step("A", (0, 0, 0), (a, b, c)), cyl_step("H", (x, y, 0), r, c, mode="cut", target="A"),
                  cyl_step("B", (x, y, 0), rp, c)],
                 block, S.cyl(rp, c, base=(x, y, 0)), g, shared,
                 a * b * c - PI * r * r * c, PI * rp * rp * c,
                 box_area(a, b, c) - PI * r * r * 2 + PI * r * c * 2 + PI * rp * (rp + c) * 2,
                 ((0, 0, 0), (a, b, c)), deep=g <= -1)


# =====================================================================================
# two parallel rods
# =====================================================================================

@family("asm.rods", "assembly", ["r", "h"],
        ladder(dict(r="5", h="20"), "g") + [dict(r="5", h="20", g="-3", **DEEP)],
        "Two parallel cylinders g apart: contact along a line at g = 0.")
def asm_rods(r, h, g):
    p = 2 * r + g
    if p <= 0:
        raise ValueError("the rods coincide")
    shared = lens2d(r, p) * h if g < 0 else q(0)
    text = ("Two separate bodies: cylinders of radius %s and height %s along Z, on (0, 0, 0) and (%s, 0, 0)."
            % (fmt(r), fmt(h), fmt(p)))
    v = PI * r * r * h
    return _pair("asm.rods", dict(r=r, h=h, g=g), text,
                 [cyl_step("A", (0, 0, 0), r, h), cyl_step("B", (p, 0, 0), r, h)],
                 S.cyl(r, h), S.cyl(r, h, base=(p, 0, 0)), g, shared, v, v, PI * r * (r + h) * 4,
                 ((-r, -r, 0), (p + r, r, h)), deep=g <= -2)


# =====================================================================================
# two plates face to face
# =====================================================================================

@family("asm.plates", "assembly", ["a", "b", "c"],
        ladder(dict(BLOCK), "g") + [dict(BLOCK, g="-5", **DEEP)],
        "Two blocks stacked g apart: at g = 0 a whole face of each coincides with the other's.")
def asm_plates(a, b, c, g):
    if g <= -c:
        raise ValueError("the blocks coincide")
    z = c + g
    shared = a * b * -g if g < 0 else q(0)
    text = ("Two separate bodies: a %s x %s x %s block with a corner at the origin, and the same block with its "
            "corner at (0, 0, %s)." % (fmt(a), fmt(b), fmt(c), fmt(z)))
    return _pair("asm.plates", dict(a=a, b=b, c=c, g=g), text,
                 [box_step("A", (0, 0, 0), (a, b, c)), box_step("B", (0, 0, z), (a, b, c))],
                 S.box((0, 0, 0), (a, b, c)), S.box((0, 0, z), (a, b, z + c)), g, shared,
                 a * b * c, a * b * c, box_area(a, b, c) * 2, ((0, 0, 0), (a, b, z + c)), deep=g <= -2)


# =====================================================================================
# a ball on a plate
# =====================================================================================

@family("asm.ball_plate", "assembly", ["a", "b", "c", "R"],
        ladder(dict(BLOCK, R="8"), "g") + [dict(BLOCK, R="8", g="-3", **DEEP)],
        "A ball g above the top of a block: contact at a point at g = 0, a spherical cap below "
        "the surface for g < 0.")
def asm_ball_plate(a, b, c, R, g):
    if g <= -R or R >= min(a, b) / 2:
        raise ValueError("the ball does not sit on the top")
    x, y, z = a / 2, b / 2, c + R + g
    shared = cap(R, -g) if g < 0 else q(0)
    text = ("Two separate bodies: a %s x %s x %s block with a corner at the origin, and a ball of radius %s at "
            "(%s, %s, %s)." % (fmt(a), fmt(b), fmt(c), fmt(R), fmt(x), fmt(y), fmt(z)))
    return _pair("asm.ball_plate", dict(a=a, b=b, c=c, R=R, g=g), text,
                 [box_step("A", (0, 0, 0), (a, b, c)), sphere_step("B", (x, y, z), R)],
                 S.box((0, 0, 0), (a, b, c)), S.sphere(R, (x, y, z)), g, shared,
                 a * b * c, PI * R ** 3 * Q(4, 3), box_area(a, b, c) + PI * R * R * 4,
                 ((0, 0, 0), (a, b, max(c, z + R))), deep=g <= -2)


# =====================================================================================
# a rod lying on a plate
# =====================================================================================

@family("asm.rod_plate", "assembly", ["a", "b", "c", "r"],
        ladder(dict(BLOCK, r="5"), "g") + [dict(BLOCK, r="5", g="-2", **DEEP)],
        "A cylinder lying g above the top of a block: contact along a line at g = 0, a segment "
        "of the cylinder below the surface for g < 0.")
def asm_rod_plate(a, b, c, r, g):
    if g <= -r or r >= b / 2:
        raise ValueError("the rod does not lie on the top")
    x0, length, y, z = a / 4, a / 2, b / 2, c + r + g
    shared = segment(r, r + g) * length if g < 0 else q(0)
    text = ("Two separate bodies: a %s x %s x %s block with a corner at the origin, and a cylinder of radius %s "
            "along X from (%s, %s, %s), %s long." % (fmt(a), fmt(b), fmt(c), fmt(r), fmt(x0), fmt(y), fmt(z), fmt(length)))
    return _pair("asm.rod_plate", dict(a=a, b=b, c=c, r=r, g=g), text,
                 [box_step("A", (0, 0, 0), (a, b, c)), cyl_step("B", (x0, y, z), r, length, axis="+x")],
                 S.box((0, 0, 0), (a, b, c)), S.cyl(r, length, base=(x0, y, z), axis="+x"), g, shared,
                 a * b * c, PI * r * r * length, box_area(a, b, c) + PI * r * (r + length) * 2,
                 ((0, 0, 0), (a, b, max(c, z + r))), deep=g <= -2)


# =====================================================================================
# a ball in a socket: the same distance everywhere
# =====================================================================================

@family("asm.socket", "assembly", ["a", "R"],
        ladder(dict(a="40", R="10"), "g") + [dict(a="40", R="10", g="-1", **DEEP), dict(a="40", R="10", g="2", **DEEP)],
        "A ball inside a spherical void of a block, g smaller in radius: the two spheres are the "
        "same distance apart everywhere, so the shortest distance is reached on the whole "
        "sphere at once, and at g = 0 they coincide.")
def asm_socket(a, R, g):
    rb = R - g
    if rb <= 0 or rb >= a / 2:
        raise ValueError("no ball")
    c = (a / 2, a / 2, a / 2)
    shared = PI * (rb ** 3 - R ** 3) * Q(4, 3) if g < 0 else q(0)
    text = ("Two separate bodies: a cube of side %s with a spherical void of radius %s at its centre, and a ball "
            "of radius %s at the same centre, inside the void." % (fmt(a), fmt(R), fmt(rb)))
    return _pair("asm.socket", dict(a=a, R=R, g=g), text,
                 [box_step("A", (0, 0, 0), (a, a, a)), sphere_step("V", c, R, mode="cut", target="A"),
                  sphere_step("B", c, rb)],
                 S.diff(S.box((0, 0, 0), (a, a, a)), S.sphere(R, c)), S.sphere(rb, c), g, shared,
                 a ** 3 - PI * R ** 3 * Q(4, 3), PI * rb ** 3 * Q(4, 3),
                 6 * a * a + PI * (R * R + rb * rb) * 4, ((0, 0, 0), (a, a, a)), deep=g <= -1)


# =====================================================================================
# two linked rings: the same distance along a whole curve
# =====================================================================================

LINK_GAPS = ["0", "0.000001", "0.00001", "0.00002", "0.0001", "0.01"]


@family("asm.links", "assembly", ["R"],
        ladder(dict(R="30"), "g", LINK_GAPS) + [dict(R="30", g="14", **DEEP)],
        "Two linked rings of the same size, each passing through the centre of the other. Their "
        "centre circles are R apart at every point of one of them, so the tubes are R - 2r = g "
        "apart along a whole closed curve, and at g = 0 they touch along it.")
def asm_links(R, g):
    r = (R - g) / 2
    if r <= 0 or g < 0:
        raise ValueError("no closed form for linked rings that overlap")
    v = PI * PI * R * r * r * 2
    text = ("Two separate bodies: a torus about Z at the origin with ring radius %s and tube radius %s, and the "
            "same torus about the line through (%s, 0, 0) along Y, made by turning a circle of radius %s at "
            "(%s, 0, 0) a full turn about that line." % (fmt(R), fmt(r), fmt(R), fmt(r), fmt(2 * R)))
    ring = revolve_step("B", sketch_plane(*XY), circle((2 * R, 0), r), 360,
                        axis={"point": P(R, 0, 0), "dir": P(0, 1, 0)})
    return _pair("asm.links", dict(R=R, g=g), text, [torus_step("A", (0, 0, 0), R, r), ring],
                 S.torus(R, r), S.place(S.torus(R, r), (R, 0, 0), S.AXIS_ROT["+y"]), g, q(0), v, v,
                 PI * PI * R * r * 8, ((-R - r, -R - r, -R - r), (2 * R + r, R + r, R + r)), numeric=False)
