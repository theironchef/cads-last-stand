"""Moments of inertia.

Every program that reports a volume also reports where the mass is and how it is spread,
and the second answer is asked of far fewer test suites than the first. The bodies here
are sums and differences of pieces whose second moments have closed forms; the pieces are
put together with the parallel-axis rule, exactly.

A piece is (sign, volume, centre, S): S is the 3 x 3 matrix of second moments of volume
about the piece's own centre, the integrals of x_i x_j. The moments of inertia follow from
it: ixx = Syy + Szz, and so on.
"""
from fractions import Fraction as Q

from . import solid as S
from .exact import PI, q, qpi
from .fam_base import (family, box_step, cyl_step, cone_step, sphere_step, torus_step, box_area, fmt)
from .fam_edit import scale_step
from .fam_sketch import XY, extrude_step, polygon, sketch_plane
from .item import Core

ASK = {"op": "measure", "what": ["inertia"], "body": "A"}


def _diag(a, b, c):
    return [[q(a), q(0), q(0)], [q(0), q(b), q(0)], [q(0), q(0), q(c)]]


def p_box(lo, hi, sign=1):
    d = [Q(hi[i]) - Q(lo[i]) for i in range(3)]
    v = d[0] * d[1] * d[2]
    return sign, q(v), [(Q(lo[i]) + Q(hi[i])) / 2 for i in range(3)], _diag(*[v * x * x / 12 for x in d])


def p_cyl(base, r, h, axis=2, sign=1):
    """A cylinder from `base` along the coordinate axis `axis`."""
    v = PI * r * r * h
    c = [Q(x) for x in base]
    c[axis] += Q(h) / 2
    m = [v * r * r / 4] * 3
    m[axis] = v * h * h / 12
    return sign, v, c, _diag(*m)


def p_ball(c, r, sign=1):
    v = PI * r ** 3 * Q(4, 3)
    return sign, v, [Q(x) for x in c], _diag(*[v * r * r / 5] * 3)


def p_frustum(base, r0, r1, h, sign=1):
    """A cone or a frustum along Z: radius r0 at `base`, r1 a height h above it."""
    a, b, ab = r0 * r0, r1 * r1, r0 * r1
    v = PI * h * (a + ab + b) / 3
    zc = h * (a + 2 * ab + 3 * b) / (4 * (a + ab + b))          # the integral of z over the volume
    szz = PI * h ** 3 * (a + 3 * ab + 6 * b) / 30 - v * zc * zc
    sxx = PI * h * (a * a + a * ab + a * b + ab * b + b * b) / 20   # a quarter of pi times the integral of rho^4
    return sign, v, [Q(base[0]), Q(base[1]), Q(base[2]) + zc], _diag(sxx, sxx, szz)


def p_torus(c, R, r, sign=1):
    v = PI * PI * R * r * r * 2
    sxx = v * (4 * R * R + 3 * r * r) / 8
    return sign, v, [Q(x) for x in c], _diag(sxx, sxx, v * r * r / 4)


def p_hemi(c, r, sign=1):
    """The half of a ball above the plane through its centre."""
    v = PI * r ** 3 * Q(2, 3)
    return sign, v, [Q(c[0]), Q(c[1]), Q(c[2]) + r * Q(3, 8)], _diag(v * r * r / 5, v * r * r / 5, v * r * r * Q(19, 320))


def p_wedge(p, w, h, sign=1):
    """A prism on the right triangle (0,0), (p,0), (0,w), from z = 0 to h."""
    v = Q(p) * w * h / 2
    s = _diag(v * p * p / 18, v * w * w / 18, v * h * h / 12)
    s[0][1] = s[1][0] = q(-v * p * w / 36)
    return sign, q(v), [Q(p) / 3, Q(w) / 3, Q(h) / 2], s


def p_spheroid(a, b, c, sign=1):
    v = PI * a * b * c * Q(4, 3)
    return sign, v, [Q(0)] * 3, _diag(v * a * a / 5, v * b * b / 5, v * c * c / 5)


def combine(parts):
    """(volume, centre of mass, second moments about it) of signed pieces."""
    vol = q(0)
    m = [q(0)] * 3
    so = [[q(0)] * 3 for _ in range(3)]
    for sign, v, c, s in parts:
        vol = vol + sign * v
        for i in range(3):
            m[i] = m[i] + sign * v * c[i]
            for j in range(3):
                so[i][j] = so[i][j] + sign * (s[i][j] + v * (c[i] * c[j]))
    cen = [_over(m[i], vol) for i in range(3)]
    sc = [[so[i][j] - _over(m[i] * m[j], vol) for j in range(3)] for i in range(3)]
    return vol, cen, sc


def _over(x, v):
    """x / v, kept as a polynomial in pi where v is a single power of pi times a fraction."""
    px, pv = qpi(x), qpi(v)
    if px is not None and pv is not None:
        terms = [(k, c) for k, c in pv.items() if c != 0]
        if len(terms) == 1 and all(k >= terms[0][0] for k, c in px.items() if c != 0):
            k0, c0 = terms[0]
            out = q(0)
            for k, c in sorted(px.items()):
                if c != 0:
                    out = out + PI ** (k - k0) * (Q(c) / Q(c0))
            return out
    return x / v


def _block(u):
    a, b, c = 60 * u, 40 * u, 25 * u
    return dict(build=[box_step("A", (0, 0, 0), (a, b, c))], ref=S.box((0, 0, 0), (a, b, c)),
                parts=[p_box((0, 0, 0), (a, b, c))], area=box_area(a, b, c), bbox=((0, 0, 0), (a, b, c)),
                text="A %s x %s x %s block with a corner at the origin." % (fmt(a), fmt(b), fmt(c)))


def _cyl_z(u):
    r, h = 10 * u, 30 * u
    return dict(build=[cyl_step("A", (0, 0, 0), r, h)], ref=S.cyl(r, h), parts=[p_cyl((0, 0, 0), r, h)],
                area=PI * r * (r + h) * 2, bbox=((-r, -r, 0), (r, r, h)),
                text="A cylinder of radius %s and height %s on the origin, along Z." % (fmt(r), fmt(h)))


def _cyl_x(u):
    r, h = 5 * u, 40 * u
    return dict(build=[cyl_step("A", (0, 0, 0), r, h, axis="+x")], ref=S.cyl(r, h, axis="+x"),
                parts=[p_cyl((0, 0, 0), r, h, axis=0)], area=PI * r * (r + h) * 2, bbox=((0, -r, -r), (h, r, r)),
                text="A cylinder of radius %s and length %s from the origin, along X." % (fmt(r), fmt(h)))


def _ball(u):
    r = 10 * u
    return dict(build=[sphere_step("A", (0, 0, 0), r)], ref=S.sphere(r), parts=[p_ball((0, 0, 0), r)],
                area=PI * r * r * 4, bbox=((-r, -r, -r), (r, r, r)), text="A ball of radius %s at the origin." % fmt(r))


def _cone(u):
    r, h = 15 * u, 20 * u
    return dict(build=[cone_step("A", (0, 0, 0), r, 0, h)], ref=S.cone(r, 0, h), parts=[p_frustum((0, 0, 0), r, 0, h)],
                area=PI * r * (r + 25 * u), bbox=((-r, -r, 0), (r, r, h)),
                text="A cone of base radius %s and height %s on the origin, along Z." % (fmt(r), fmt(h)))


def _frustum(u):
    r0, r1, h = 15 * u, 6 * u, 12 * u                 # the slant is 15
    return dict(build=[cone_step("A", (0, 0, 0), r0, r1, h)], ref=S.cone(r0, r1, h),
                parts=[p_frustum((0, 0, 0), r0, r1, h)], area=PI * (r0 * r0 + r1 * r1 + (r0 + r1) * 15 * u),
                bbox=((-r0, -r0, 0), (r0, r0, h)),
                text="A cone frustum on the origin, along Z: radius %s at the base, %s at height %s."
                     % (fmt(r0), fmt(r1), fmt(h)))


def _torus(u):
    R, r = 30 * u, 8 * u
    return dict(build=[torus_step("A", (0, 0, 0), R, r)], ref=S.torus(R, r), parts=[p_torus((0, 0, 0), R, r)],
                area=PI * PI * R * r * 4, bbox=((-R - r, -R - r, -r), (R + r, R + r, r)),
                text="A torus about Z at the origin: ring radius %s, tube radius %s." % (fmt(R), fmt(r)))


def _tube(u):
    R, r, h = 15 * u, 9 * u, 30 * u
    return dict(build=[cyl_step("A", (0, 0, 0), R, h), cyl_step("H", (0, 0, 0), r, h, mode="cut", target="A")],
                ref=S.diff(S.cyl(R, h), S.cyl(r, h)), parts=[p_cyl((0, 0, 0), R, h), p_cyl((0, 0, 0), r, h, sign=-1)],
                area=PI * (R * R - r * r) * 2 + PI * (R + r) * h * 2, bbox=((-R, -R, 0), (R, R, h)),
                text="A tube along Z on the origin: outer radius %s, bore radius %s, length %s." % (fmt(R), fmt(r), fmt(h)))


def _hollow(u):
    R, r = 10 * u, 7 * u
    return dict(build=[sphere_step("A", (0, 0, 0), R), sphere_step("H", (0, 0, 0), r, mode="cut", target="A")],
                ref=S.diff(S.sphere(R), S.sphere(r)), parts=[p_ball((0, 0, 0), R), p_ball((0, 0, 0), r, sign=-1)],
                area=PI * (R * R + r * r) * 4, bbox=((-R, -R, -R), (R, R, R)),
                text="A ball of radius %s at the origin with a concentric ball of radius %s cut out of it: "
                     "a closed void." % (fmt(R), fmt(r)))


def _hemi(u):
    r = 10 * u
    return dict(build=[sphere_step("A", (0, 0, 0), r),
                       box_step("K", (-2 * r, -2 * r, 0), (4 * r, 4 * r, 2 * r), mode="intersect", target="A")],
                ref=S.inter(S.sphere(r), S.box((-2 * r, -2 * r, 0), (2 * r, 2 * r, 2 * r))), parts=[p_hemi((0, 0, 0), r)],
                area=PI * r * r * 3, bbox=((-r, -r, 0), (r, r, r)),
                text="The half of a ball of radius %s at the origin that lies above the plane z = 0 (the ball "
                     "intersected with a block)." % fmt(r))


def _block_hole(u):
    a, b, c, r, x, y = 60 * u, 40 * u, 25 * u, 5 * u, 20 * u, 15 * u
    return dict(build=[box_step("A", (0, 0, 0), (a, b, c)), cyl_step("H", (x, y, 0), r, c, mode="cut", target="A")],
                ref=S.diff(S.box((0, 0, 0), (a, b, c)), S.cyl(r, c, base=(x, y, 0))),
                parts=[p_box((0, 0, 0), (a, b, c)), p_cyl((x, y, 0), r, c, sign=-1)],
                area=box_area(a, b, c) - PI * r * r * 2 + PI * r * c * 2, bbox=((0, 0, 0), (a, b, c)),
                text="A %s x %s x %s block with a through hole of radius %s along Z at (%s, %s): off centre both ways."
                     % (fmt(a), fmt(b), fmt(c), fmt(r), fmt(x), fmt(y)))


def _block_boss(u):
    a, b, c, r, h, x, y = 60 * u, 40 * u, 25 * u, 8 * u, 15 * u, 42 * u, 26 * u
    return dict(build=[box_step("A", (0, 0, 0), (a, b, c)), cyl_step("B", (x, y, c), r, h, mode="join", target="A")],
                ref=S.union(S.box((0, 0, 0), (a, b, c)), S.cyl(r, h, base=(x, y, c))),
                parts=[p_box((0, 0, 0), (a, b, c)), p_cyl((x, y, c), r, h)],
                area=box_area(a, b, c) + PI * r * h * 2, bbox=((0, 0, 0), (a, b, c + h)),
                text="A %s x %s x %s block with a boss of radius %s and height %s on its top at (%s, %s)."
                     % (fmt(a), fmt(b), fmt(c), fmt(r), fmt(h), fmt(x), fmt(y)))


def _ell(u):
    a, b, t, w, h = 60 * u, 40 * u, 10 * u, 10 * u, 30 * u
    return dict(build=[box_step("A", (0, 0, 0), (a, b, t)), box_step("B", (0, 0, t), (w, b, h), mode="join", target="A")],
                ref=S.union(S.box((0, 0, 0), (a, b, t)), S.box((0, 0, t), (w, b, t + h))),
                parts=[p_box((0, 0, 0), (a, b, t)), p_box((0, 0, t), (w, b, t + h))],
                area=(a * t + w * h) * 2 + (a + t + (a - w) + h + w + (t + h)) * b, bbox=((0, 0, 0), (a, b, t + h)),
                text="An angle bracket: a %s x %s x %s plate with a %s x %s x %s upright along its edge x = 0."
                     % (fmt(a), fmt(b), fmt(t), fmt(w), fmt(b), fmt(h)))


def _shaft(u):
    steps = [(12 * u, 10 * u), (8 * u, 25 * u), (5 * u, 15 * u)]
    build, nodes, parts, z, side = [], [], [], 0, q(0)
    for k, (r, h) in enumerate(steps):
        build.append(cyl_step("A" if k == 0 else "S%d" % k, (0, 0, z), r, h, **({} if k == 0 else dict(mode="join", target="A"))))
        nodes.append(S.cyl(r, h, base=(0, 0, z)))
        parts.append(p_cyl((0, 0, z), r, h))
        side = side + PI * r * h * 2
        z += h
    r0 = steps[0][0]
    return dict(build=build, ref=S.union(*nodes), parts=parts, area=side + PI * r0 * r0 * 2,
                bbox=((-r0, -r0, 0), (r0, r0, z)),
                text="A stepped shaft along Z from the origin: radius %s for %s, then %s for %s, then %s for %s."
                     % tuple(fmt(x) for s in steps for x in s))


def _spheroid(u):
    r, f = 10 * u, (Q(2), Q(1), Q(1, 2))
    ax = [r * x for x in f]
    return dict(build=[sphere_step("A", (0, 0, 0), r), scale_step(["A"], f)], ref=S.scale(S.sphere(r), f),
                parts=[p_spheroid(*ax)], area=None, area_hi=PI * r * r * 4 * 2, bbox=((-ax[0], -ax[1], -ax[2]), tuple(ax)),
                text="A ball of radius %s at the origin, stretched about the origin by 2 along X and by 0.5 along Z: "
                     "an ellipsoid with half axes %s, %s and %s." % (fmt(r), fmt(ax[0]), fmt(ax[1]), fmt(ax[2])))


def _wedge(u):
    p, w, h = 30 * u, 40 * u, 20 * u
    return dict(build=[extrude_step("A", sketch_plane(*XY), polygon((0, 0), (p, 0), (0, w)), h)],
                ref=S.inter(S.box((0, 0, 0), (p, w, h)), S.half((w, p, 0), p * w)), parts=[p_wedge(p, w, h)],
                area=p * w + (p + w + 50 * u) * h, bbox=((0, 0, 0), (p, w, h)),
                text="A prism on the right triangle (0, 0), (%s, 0), (0, %s) in the plane z = 0, %s high."
                     % (fmt(p), fmt(w), fmt(h)))


SHAPES = {"block": _block, "cyl_z": _cyl_z, "cyl_x": _cyl_x, "ball": _ball, "cone": _cone, "frustum": _frustum,
          "torus": _torus, "tube": _tube, "hollow": _hollow, "hemi": _hemi, "block_hole": _block_hole,
          "block_boss": _block_boss, "ell": _ell, "shaft": _shaft, "spheroid": _spheroid, "wedge": _wedge}
ALL_SIZES = ("block_hole", "torus", "ball")


@family("mass.inertia", "mass", ["u"],
        [dict(shape=s, u="1", **({} if s in ALL_SIZES else {"_scales": ["1"]})) for s in SHAPES],
        "The moments and products of inertia of a body about its centre of mass, for a density of 1. "
        "Turned, a body's products of inertia are no longer zero: the six numbers are the same "
        "tensor seen along other axes.")
def mass_inertia(shape, u):
    d = SHAPES[shape](u)
    vol, cen, sc = combine(d["parts"])
    lo, hi = d["bbox"]
    reach2 = sum((Q(hi[i]) - Q(lo[i])) ** 2 for i in range(3))      # the centre of mass is inside the box
    return Core("mass.inertia", "mass", dict(shape=shape, u=u), d["text"], d["build"] + [dict(ASK)], "regular",
                ref=d["ref"], volume=vol, area=d.get("area"), area_hi=d.get("area_hi"), centroid=cen, bbox=d["bbox"],
                inertia=sc, reach2=reach2)
