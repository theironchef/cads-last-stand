"""Feature chains on turned bodies: rounds, chamfers, hollowings and holes applied one
after another to a body of revolution, so each step works on faces the step before made.

Every result is again a body of revolution, so its volume is a sum of exact pieces
(cadexact/shapes.py). A hollowing moves every kept face inward by the wall thickness: a
round of radius rho becomes one of radius rho - t about the same centre circle, and it
disappears, leaving a sharp edge, once t reaches rho. docs/DERIVATIONS.md ("Feature
chains") has each argument.
"""
from fractions import Fraction as Q

from . import shapes as T
from . import solid as S
from .exact import PI
from .item import Core, D, pick, TAU
from .fam_base import family, cyl_step, cone_step, gap_class, fmt, ladder, rational_sqrt
from .fam_edit import hole_step

# rungs for a width that cannot go negative: a face that shrinks to nothing
SHRINK = ["0", "0.000001", "0.00001", "0.00002", "0.0001", "0.01"]


def rim(r, z):
    """A point with exact coordinates on the circle of radius r at height z."""
    return (r * Q(3, 5), r * Q(4, 5), z)


# =====================================================================================
# A cup: round the bottom rim, hollow from the top
# =====================================================================================

_CUP = dict(R="20", h="30")


@family("chain.cup", "chain", ["R", "h", "rho", "t"],
        [dict(_CUP, order="round_shell", rho="8", t="3"), dict(_CUP, order="shell_round", rho="8", t="3"),
         dict(_CUP, order="round_shell", rho="2", t="5"), dict(_CUP, order="shell_round", rho="2", t="5"),
         dict(_CUP, order="round_shell", rho="12", t="2"), dict(_CUP, order="shell_round", rho="6", t="2"),
         dict(R="10", h="40", order="round_shell", rho="4", t="1.5"),
         dict(R="10", h="40", order="shell_round", rho="4", t="1.5")]
        + ladder(dict(_CUP, order="round_shell", t="3"), "eps"),
        "A cylinder with its bottom rim rounded to radius rho and hollowed from the top to "
        "walls t thick, in both orders. Rounding first, the hollowing offsets the round: "
        "inside, the floor meets the wall in a round of radius rho - t, which is gone once t "
        "reaches rho. Hollowing first leaves the inside sharp. The two answers differ. The "
        "eps cases set rho = t + eps: the inner round shrinks to nothing and the offset of a "
        "torus by its own tube radius is asked for.")
def chain_cup(R, h, order, t, rho=None, eps=None):
    params = dict(R=R, h=h, order=order, t=t)
    if eps is None:
        params["rho"] = rho
    else:
        params["eps"] = eps
        rho = t + eps
    if not (0 < rho < min(R, h) and 0 < t < min(R, h)):
        raise ValueError("the round and the wall must fit")
    v0 = PI * R * R * h
    outer = T.check([("out", R - rho, rho, -rho, Q(0)), ("cyl", R, h - rho)])
    sharp = [("cyl", R - t, h - t)]
    ri = rho - t
    soft = T.check([("out", R - rho, ri, -ri, Q(0)), ("cyl", R - t, h - rho)]) if ri > 0 else sharp
    breaks = ri > 0 and 2 * ri * ri >= rho * rho          # the round would reach the cavity
    blk = cyl_step("A", (0, 0, 0), R, h)
    fillet = {"op": "fillet", "body": "A", "r": D(rho), "edges": [pick(rim(R, 0), min(h, t))]}
    shell = {"op": "shell", "body": "A", "t": D(t), "open": [pick((0, 0, h), min(R, h - rho))]}
    if order == "round_shell":
        cavity, other = soft, (None if breaks or ri <= 0 else sharp)
        build = [blk, fillet, shell]
        stages = [v0, T.volume(outer), T.volume(outer) - T.volume(cavity)]
        text = ("A cylinder of radius %s and height %s along Z: first its bottom rim is rounded to "
                "radius %s, then it is hollowed to walls %s thick with the top face removed."
                % (fmt(R), fmt(h), fmt(rho), fmt(t)))
    else:
        if breaks:
            raise ValueError("the round would break into the cavity")
        cavity, other = sharp, (soft if ri > 0 else None)
        build = [blk, shell, fillet]
        stages = [v0, v0 - T.volume(cavity), T.volume(outer) - T.volume(cavity)]
        text = ("A cylinder of radius %s and height %s along Z: first it is hollowed to walls %s "
                "thick with the top face removed, then its outer bottom rim is rounded to radius %s."
                % (fmt(R), fmt(h), fmt(t), fmt(rho)))
    v = stages[-1]
    rb, rf = T.bottom_radius(outer), T.bottom_radius(cavity)
    area = (PI * rb * rb + T.side(outer) + PI * (R * R - (R - t) ** 2) + T.side(cavity) + PI * rf * rf)
    traps = {"noop": stages[1]}
    if other is not None:
        traps["other_order"] = T.volume(outer) - T.volume(other)
    hole = T.solid(cavity, t)
    return Core("chain.cup", "chain", params, text, build,
                "regular" if eps is None else gap_class(eps, "degenerate"),
                ref=S.diff(T.solid(outer), hole), volume=v, area=area, bbox=((-R, -R, 0), (R, R, h)),
                stages=stages, traps=traps, deltas=[("cavity", hole, T.volume(cavity))])


# =====================================================================================
# A chamfered cap: chamfer the top rim, hollow from the bottom
# =====================================================================================

_CAP = dict(R="20", h="30")


@family("chain.chamfer_cap", "chain", ["R", "h", "d1", "d2", "t"],
        [dict(_CAP, order="chamfer_shell", d1="3", d2="4", t="2"), dict(_CAP, order="shell_chamfer", d1="3", d2="4", t="2"),
         dict(_CAP, order="chamfer_shell", d1="4", d2="3", t="2"), dict(_CAP, order="shell_chamfer", d1="4", d2="3", t="2"),
         dict(_CAP, order="chamfer_shell", d1="5", d2="12", t="1.5"),
         dict(_CAP, order="chamfer_shell", d1="3", d2="4", t="6.5"), dict(_CAP, order="shell_chamfer", d1="3", d2="4", t="6.5"),
         dict(_CAP, order="chamfer_shell", d1="8", d2="6", t="4"), dict(_CAP, order="shell_chamfer", d1="8", d2="6", t="4")]
        + ladder(dict(_CAP, order="chamfer_shell", d1="3", d2="4"), "eps"),
        "A cylinder with its top rim chamfered, d1 back on the top face and d2 down the side, "
        "and hollowed from the bottom to walls t thick, in both orders. Chamfering first, the "
        "hollowing offsets the chamfer's cone: the cavity has a smaller chamfer of its own, "
        "which is gone once t reaches d1 d2 / (d1 + d2 - sqrt(d1^2 + d2^2)). Hollowing first "
        "leaves the cavity a plain cylinder. The eps cases set t that far short of the limit: "
        "the cavity's chamfer face shrinks to a circle.")
def chain_chamfer_cap(R, h, order, d1, d2, t=None, eps=None):
    L = rational_sqrt(d1 * d1 + d2 * d2)
    limit = d1 * d2 / (d1 + d2 - L)
    params = dict(R=R, h=h, order=order, d1=d1, d2=d2)
    if eps is None:
        params["t"] = t
    else:
        params["eps"] = eps
        t = limit - eps
    if not (0 < d1 < R and 0 < d2 < h and 0 < t < min(R, h)):
        raise ValueError("the chamfer and the wall must fit")
    v0 = PI * R * R * h
    outer = T.check([("cyl", R, h - d2), ("cone", R, R - d1, d2)])
    plain = [("cyl", R - t, h - t)]
    if t < limit:
        ra = R - d1 + t * (d1 - L) / d2            # where the offset cone meets the ceiling
        zb = h - d2 + t * (d2 - L) / d1            # where it meets the cavity's wall
        cut = T.check([("cyl", R - t, zb), ("cone", R - t, ra, h - t - zb)])
    else:
        cut = plain
    breaks = t * (d1 + d2) <= d1 * d2              # the chamfer would reach the cavity
    blk = cyl_step("A", (0, 0, 0), R, h)
    first = order == "chamfer_shell"
    chamfer = {"op": "chamfer", "body": "A", "d1": D(d1), "d2": D(d2),
               "edges": [pick(rim(R, h), h if first else min(h, t))]}
    if d1 != d2:
        chamfer["d1_face"] = pick((0, 0, h), min(R, h) if first else min(R, h, t))
    shell = {"op": "shell", "body": "A", "t": D(t), "open": [pick((0, 0, 0), min(R, h - d2))]}
    if first:
        cavity, other = cut, (None if breaks or t >= limit else plain)
        build = [blk, chamfer, shell]
        stages = [v0, T.volume(outer), T.volume(outer) - T.volume(cavity)]
        text = ("A cylinder of radius %s and height %s along Z: first its top rim is chamfered, %s "
                "back on the top face and %s down the side, then it is hollowed to walls %s thick "
                "with the bottom face removed." % (fmt(R), fmt(h), fmt(d1), fmt(d2), fmt(t)))
    else:
        if breaks:
            raise ValueError("the chamfer would break into the cavity")
        cavity, other = plain, (cut if t < limit else None)
        build = [blk, shell, chamfer]
        stages = [v0, v0 - T.volume(cavity), T.volume(outer) - T.volume(cavity)]
        text = ("A cylinder of radius %s and height %s along Z: first it is hollowed to walls %s "
                "thick with the bottom face removed, then its outer top rim is chamfered, %s back on "
                "the top face and %s down the side." % (fmt(R), fmt(h), fmt(t), fmt(d1), fmt(d2)))
    v = stages[-1]
    rc = T.top_radius(cavity)
    area = (PI * (R * R - (R - t) ** 2) + T.side(outer) + PI * (R - d1) ** 2 + T.side(cavity) + PI * rc * rc)
    traps = {"noop": stages[1]}
    if other is not None:
        traps["other_order"] = T.volume(outer) - T.volume(other)
    hole = T.solid(cavity)
    return Core("chain.chamfer_cap", "chain", params, text, build,
                "regular" if eps is None else gap_class(eps, "degenerate"),
                ref=S.diff(T.solid(outer), hole), volume=v, area=area, bbox=((-R, -R, 0), (R, R, h)),
                stages=stages, traps=traps, deltas=[("cavity", hole, T.volume(cavity))])


# =====================================================================================
# A tapered cap: round the top rim of a cone frustum, hollow from the bottom
# =====================================================================================

_TAPER = dict(r0="30", h="40", s="0.225")
_STEEP = dict(r0="40", h="30", s="0.75")


@family("chain.cone_cap", "chain", ["r0", "h", "rho", "t"],
        [dict(_TAPER, order="round_shell", rho="6", t="2"), dict(_TAPER, order="shell_round", rho="6", t="2"),
         dict(_TAPER, order="round_shell", rho="2", t="4"), dict(_TAPER, order="shell_round", rho="2", t="4"),
         dict(_TAPER, order="round_shell", rho="12", t="3"),
         dict(_STEEP, order="round_shell", rho="5", t="2"), dict(_STEEP, order="shell_round", rho="3", t="2"),
         dict(_STEEP, order="round_shell", rho="2", t="3")]
        + ladder(dict(_TAPER, order="round_shell", t="2"), "eps"),
        "A cone frustum whose radius shrinks by s per unit of height, with its top rim rounded "
        "to radius rho and hollowed from the bottom to walls t thick, in both orders. The round "
        "is a piece of a torus tangent to the cone and to the top face, less than a quarter "
        "turn of its tube. Rounding first, the hollowing offsets cone, torus and plane "
        "together, and they stay tangent: the torus keeps its centre circle with tube radius "
        "rho - t. The eps cases set rho = t + eps.")
def chain_cone_cap(r0, h, s, order, t, rho=None, eps=None):
    k = rational_sqrt(1 + s * s)
    params = dict(r0=r0, h=h, s=s, order=order, t=t)
    if eps is None:
        params["rho"] = rho
    else:
        params["eps"] = eps
        rho = t + eps
    r1 = r0 - s * h
    if not (r1 > 0 and 0 < rho < h and 0 < t < h):
        raise ValueError("the frustum, the round and the wall must fit")
    rc = r0 - s * (h - rho) - rho * k              # the round's centre circle, at height h - rho
    if rc <= 0:
        raise ValueError("the round does not leave a top face")
    u0 = rho * s / k                               # the round meets the cone this far above its centre
    z1 = h - rho + u0
    outer = T.check([("cone", r0, r0 - s * z1, z1), ("out", rc, rho, u0, rho)])
    ri = rho - t
    corner = r0 - t * k - s * (h - t)              # the sharp cavity's top radius
    if r0 - t * k <= 0 or corner <= 0:
        raise ValueError("the wall does not leave a cavity")
    sharp = [("cone", r0 - t * k, corner, h - t)]
    if ri > 0:
        ui = ri * s / k
        zc = h - rho + ui
        soft = T.check([("cone", r0 - t * k, r0 - t * k - s * zc, zc), ("out", rc, ri, ui, ri)])
    else:
        soft = sharp
    # rounding after hollowing: the cavity's corner must stay under the round
    breaks = ri > 0 and corner > rc and (corner - rc) ** 2 + ri * ri >= rho * rho
    v0 = T.piece_volume(("cone", r0, r1, h))
    blk = cone_step("A", (0, 0, 0), r0, r1, h)
    first = order == "round_shell"
    fillet = {"op": "fillet", "body": "A", "r": D(rho), "edges": [pick(rim(r1, h), h if first else min(h, t))]}
    shell = {"op": "shell", "body": "A", "t": D(t), "open": [pick((0, 0, 0), min(r0 / k, h - rho))]}
    if first:
        cavity, other = soft, (None if breaks or ri <= 0 else sharp)
        build = [blk, fillet, shell]
        stages = [v0, T.volume(outer), T.volume(outer) - T.volume(cavity)]
        text = ("A cone frustum along Z, radius %s at the bottom and %s at the top, %s high: first "
                "its top rim is rounded to radius %s, then it is hollowed to walls %s thick with the "
                "bottom face removed." % (fmt(r0), fmt(r1), fmt(h), fmt(rho), fmt(t)))
    else:
        if breaks:
            raise ValueError("the round would break into the cavity")
        cavity, other = sharp, (soft if ri > 0 else None)
        build = [blk, shell, fillet]
        stages = [v0, v0 - T.volume(cavity), T.volume(outer) - T.volume(cavity)]
        text = ("A cone frustum along Z, radius %s at the bottom and %s at the top, %s high: first "
                "it is hollowed to walls %s thick with the bottom face removed, then its outer top "
                "rim is rounded to radius %s." % (fmt(r0), fmt(r1), fmt(h), fmt(t), fmt(rho)))
    v = stages[-1]
    ro, rt = T.bottom_radius(cavity), T.top_radius(cavity)
    area = (PI * (r0 * r0 - ro * ro) + T.side(outer) + PI * rc * rc + T.side(cavity) + PI * rt * rt)
    traps = {"noop": stages[1]}
    if other is not None:
        traps["other_order"] = T.volume(outer) - T.volume(other)
    hole = T.solid(cavity)
    return Core("chain.cone_cap", "chain", params, text, build,
                "regular" if eps is None else gap_class(eps, "degenerate"),
                ref=S.diff(T.solid(outer), hole), volume=v, area=area, bbox=((-r0, -r0, 0), (r0, r0, h)),
                stages=stages, traps=traps, deltas=[("cavity", hole, T.volume(cavity))])


# =====================================================================================
# A boss on a plate: two rounds, a hole and a chamfer
# =====================================================================================

_BOSS = dict(R0="30", h0="8", r1="14", h1="20", rho2="3", c="1")


@family("chain.boss", "chain", ["R0", "h0", "r1", "h1", "rho1", "rho2", "d", "c"],
        [dict(_BOSS, order="rounds_hole", rho1="4", d="10"), dict(_BOSS, order="hole_rounds", rho1="4", d="10"),
         dict(_BOSS, order="rounds_hole", rho1="10", d="16"), dict(_BOSS, order="hole_rounds", rho1="10", d="16"),
         dict(R0="30", h0="8", r1="14", h1="9", rho2="4", c="2", order="rounds_hole", rho1="4.5", d="6"),
         dict(R0="30", h0="8", r1="14", h1="9", rho2="4", c="2", order="hole_rounds", rho1="4.5", d="6")]
        + ladder(dict(_BOSS, order="rounds_hole", rho1="4", sweep="top"), "g", values=SHRINK)
        + ladder(dict(_BOSS, order="hole_rounds", rho1="4", sweep="top"), "g", values=SHRINK)
        + ladder(dict(_BOSS, order="rounds_hole", d="10", sweep="shoulder"), "g", values=SHRINK)
        + ladder(dict(_BOSS, order="hole_rounds", d="10", sweep="shoulder"), "g", values=SHRINK),
        "A round boss on a round plate, then four features: a round of radius rho1 in the "
        "corner where the boss meets the plate, a round of radius rho2 on the boss's top rim, "
        "a hole of diameter d down the axis, and a chamfer c on the hole's top rim. Built with "
        "the rounds first and with the hole first: the same solid either way. The g cases "
        "shrink a flat face to nothing: the ring left on top of the boss between the chamfer "
        "and the round (sweep top), or the ring left on the plate outside the corner round "
        "(sweep shoulder).")
def chain_boss(R0, h0, r1, h1, rho2, c, order, rho1=None, d=None, sweep=None, g=None):
    params = dict(R0=R0, h0=h0, r1=r1, h1=h1, rho2=rho2, c=c, order=order)
    if sweep == "top":
        d = 2 * (r1 - rho2 - c - g)
        params.update(rho1=rho1, sweep=sweep, g=g)
    elif sweep == "shoulder":
        rho1 = R0 - r1 - g
        params.update(d=d, sweep=sweep, g=g)
    else:
        params.update(rho1=rho1, d=d)
    top = r1 - rho2 - d / 2 - c                    # the flat ring left on top of the boss
    shoulder = R0 - r1 - rho1                      # the flat ring left on the plate
    if not (top >= 0 and shoulder >= 0 and h1 > rho1 + rho2 and d > 0 and rho1 > 0 and c > 0):
        raise ValueError("the features must not run into each other")
    H = h0 + h1
    corner = ("in", r1 + rho1, rho1, -rho1, Q(0))
    outer = T.check([("cyl", R0, h0), corner, ("cyl", r1, h1 - rho1 - rho2), ("out", r1 - rho2, rho2, Q(0), rho2)])
    bore = T.check([("cyl", d / 2, H - c), ("cone", d / 2, d / 2 + c, c)])
    v0 = PI * R0 * R0 * h0
    v1 = v0 + PI * r1 * r1 * h1
    added = T.piece_volume(corner) - PI * r1 * r1 * rho1
    drilled = PI * d * d * H / 4
    v = T.volume(outer) - T.volume(bore)
    plate = cyl_step("A", (0, 0, 0), R0, h0)
    boss = cyl_step("B", (0, 0, h0), r1, h1, "+z", mode="join", target="A")
    r_in = {"op": "fillet", "body": "A", "r": D(rho1), "edges": [pick(rim(r1, h0), min(R0 - r1, h1 - rho2, h0))]}
    r_top = {"op": "fillet", "body": "A", "r": D(rho2), "edges": [pick(rim(r1, H), min(h1 - rho1, r1 - d / 2 - c))]}
    hole = hole_step("A", (0, 0, H), (0, 0, -1), d)
    cham = {"op": "chamfer", "body": "A", "d1": D(c), "d2": D(c),
            "edges": [pick(rim(d / 2, H), min(r1 - rho2 - d / 2, H))]}
    head = ("A round plate of radius %s and thickness %s with a round boss of radius %s and height %s "
            "on its axis. " % (fmt(R0), fmt(h0), fmt(r1), fmt(h1)))
    rounds = ("the corner where the boss meets the plate is rounded to radius %s and the boss's top "
              "rim to radius %s" % (fmt(rho1), fmt(rho2)))
    drill = ("a hole of diameter %s is drilled down the axis through everything and its top rim is "
             "chamfered %s by %s" % (fmt(d), fmt(c), fmt(c)))
    if order == "rounds_hole":
        build = [plate, boss, r_in, r_top, hole, cham]
        stages = [v0, v1, v1 + added, T.volume(outer), T.volume(outer) - drilled, v]
        text = head + "First " + rounds + "; then " + drill + "."
    else:
        build = [plate, boss, hole, cham, r_top, r_in]
        ring = T.volume(bore) - drilled
        stages = [v0, v1, v1 - drilled, v1 - drilled - ring, v - added, v]
        text = head + "First " + drill + "; then " + rounds + "."
    if g is not None:
        text += (" The flat ring left %s is %s wide."
                 % ("on top of the boss" if sweep == "top" else "on the plate outside the round", fmt(g)))
    area = T.area(outer) - PI * d * d / 4 - PI * (d / 2 + c) ** 2 + T.side(bore)
    width = None if g is None else g
    klass = "regular" if width is None else "degenerate" if width == 0 else "subtol" if width <= TAU else "regular"
    drilled_solid = T.solid(bore)
    return Core("chain.boss", "chain", params, text, build, klass,
                ref=S.diff(T.solid(outer), drilled_solid), volume=v, area=area,
                bbox=((-R0, -R0, 0), (R0, R0, H)), stages=stages, traps={"noop": stages[-2]},
                deltas=[("bore", drilled_solid, T.volume(bore))])


# =====================================================================================
# A flange: a round in the corner, one hole in the plate, a ring of them by pattern
# =====================================================================================

_FLANGE = dict(R0="40", h0="8", r1="12", h1="15")


def _ring(Rc):
    return ((Rc, 0, 0), (-Rc, 0, 0), (0, Rc, 0), (0, -Rc, 0))


@family("chain.flange", "chain", ["R0", "h0", "r1", "h1", "rho", "rh", "Rc"],
        [dict(_FLANGE, order=o, rho=rho, rh=rh, Rc=Rc, n=n)
         for rho, rh, Rc, n in (("5", "3", "28", 4), ("5", "3", "28", 6), ("5", "3", "28", 8), ("10", "4", "30", 4))
         for o in ("round_pattern", "pattern_round")]
        + ladder(dict(_FLANGE, order="round_pattern", rho="5", rh="3", n=4), "g", values=SHRINK)
        + ladder(dict(_FLANGE, order="pattern_round", rho="5", rh="3", n=4), "g", values=SHRINK),
        "A round boss on a round plate with the corner between them rounded to radius rho, "
        "and a ring of n holes of radius rh through the plate, made as one hole and a circular "
        "pattern of it. Built with the round first and with the pattern first: the same solid. "
        "The g cases move the ring inward until the holes' rims are g from where the corner "
        "round meets the plate: at g = 0 every hole touches that circle at one point.")
def chain_flange(R0, h0, r1, h1, rho, rh, n, order, Rc=None, g=None):
    params = dict(R0=R0, h0=h0, r1=r1, h1=h1, rho=rho, rh=rh, n=n, order=order)
    if g is None:
        params["Rc"] = Rc
    else:
        params["g"] = g
        Rc = r1 + rho + rh + g
    gap = Rc - rh - r1 - rho
    apart = Q(157, 50) / n - (Q(22, 7) / n) ** 3 / 6          # a lower bound of sin(pi / n)
    if not (gap >= 0 and Rc + rh < R0 and Rc * apart > rh and rho < h1 and rh > 0):
        raise ValueError("the holes must stay on the flat of the plate, apart from each other")
    H = h0 + h1
    corner = ("in", r1 + rho, rho, -rho, Q(0))
    outer = T.check([("cyl", R0, h0), corner, ("cyl", r1, h1 - rho)])
    v0 = PI * R0 * R0 * h0
    v1 = v0 + PI * r1 * r1 * h1
    added = T.piece_volume(corner) - PI * r1 * r1 * rho
    one = PI * rh * rh * h0
    v = T.volume(outer) - n * one
    plate = cyl_step("A", (0, 0, 0), R0, h0)
    boss = cyl_step("B", (0, 0, h0), r1, h1, "+z", mode="join", target="A")
    fillet = {"op": "fillet", "body": "A", "r": D(rho), "edges": [pick(rim(r1, h0), min(R0 - r1, h1, rho, h0))]}
    hole = cyl_step("H", (Rc, 0, 0), rh, H, "+z", mode="cut", target="A")
    ring = {"op": "pattern_circular", "feature": "H", "count": n,
            "axis": {"point": ["0", "0", "0"], "dir": ["0", "0", "1"]}}
    head = ("A round plate of radius %s and thickness %s with a round boss of radius %s and height %s "
            "on its axis. " % (fmt(R0), fmt(h0), fmt(r1), fmt(h1)))
    rounding = "the corner where the boss meets the plate is rounded to radius %s" % fmt(rho)
    holes = ("a hole of radius %s is drilled through the plate at (%s, 0) and patterned about the axis, "
             "%d holes in all" % (fmt(rh), fmt(Rc), n))
    if order == "round_pattern":
        build = [plate, boss, fillet, hole, ring]
        stages = [v0, v1, v1 + added, v1 + added - one, v]
        text = head + "First " + rounding + "; then " + holes + "."
    else:
        build = [plate, boss, hole, ring, fillet]
        stages = [v0, v1, v1 - one, v1 - n * one, v]
        text = head + "First " + holes + "; then " + rounding + "."
    if g is not None:
        text += " The holes' rims are %s from the circle where the round meets the plate." % fmt(g)
    area = T.area(outer) - 2 * n * PI * rh * rh + 2 * n * PI * rh * h0
    ref = None
    if n == 4:
        ref = S.diff(T.solid(outer), S.union(*[S.cyl(rh, h0, base=p) for p in _ring(Rc)]))
    klass = "regular" if g is None else "degenerate" if g == 0 else "subtol" if g <= TAU else "regular"
    return Core("chain.flange", "chain", params, text, build, klass, ref=ref, volume=v, area=area,
                bbox=((-R0, -R0, 0), (R0, R0, H)), stages=stages, traps={"noop": stages[-2]})


# =====================================================================================
# A tapered boss: rounds where a cone meets two planes, and a hole
# =====================================================================================

_CBOSS = dict(R0="40", h0="8", rb="20", h1="24", s="0.225")


@family("chain.cone_boss", "chain", ["R0", "h0", "rb", "h1", "rho1", "rho2", "d"],
        [dict(_CBOSS, order=o, rho1=r1_, rho2=r2_, d=d)
         for r1_, r2_, d in (("4", "3", "10"), ("8", "6", "6"), ("1", "1", "20"))
         for o in ("rounds_hole", "hole_rounds")]
        + [dict(R0="40", h0="8", rb="30", h1="16", s="0.75", order=o, rho1="3", rho2="2", d="12")
           for o in ("rounds_hole", "hole_rounds")]
        + ladder(dict(_CBOSS, order="rounds_hole", rho1="4", rho2="3"), "g", values=SHRINK)
        + ladder(dict(_CBOSS, order="hole_rounds", rho1="4", rho2="3"), "g", values=SHRINK),
        "A tapered boss, a cone frustum whose radius shrinks by s per unit of height, on a "
        "round plate; the corner where it meets the plate rounded to rho1 and its top rim to "
        "rho2; and a hole of diameter d down the axis. Each round is a piece of a torus tangent "
        "to the cone and to a plane, and each is less than a quarter turn of the tube by the "
        "cone's angle. Built with the rounds first and with the hole first: the same solid. The g cases widen the hole until its rim is g from the top round.")
def chain_cone_boss(R0, h0, rb, h1, s, rho1, rho2, order, d=None, g=None):
    k = rational_sqrt(1 + s * s)
    H = h0 + h1
    rt = rb - s * h1
    rc1 = rb - s * rho1 + rho1 * k                 # the corner round's centre circle, at height h0 + rho1
    rc2 = rb - s * (h1 - rho2) - rho2 * k          # the top round's, at height H - rho2
    params = dict(R0=R0, h0=h0, rb=rb, h1=h1, s=s, rho1=rho1, rho2=rho2, order=order)
    if g is None:
        params["d"] = d
    else:
        params["g"] = g
        d = 2 * (rc2 - g)
    za = h0 + rho1 - rho1 * s / k                  # the corner round leaves the cone here
    zb = H - rho2 + rho2 * s / k                   # the top round meets it here
    if not (rt > 0 and rc2 > 0 and rc1 <= R0 and zb > za and 0 < d and d / 2 <= rc2):
        raise ValueError("the rounds and the hole must fit")
    low = ("in", rc1, rho1, -rho1, -rho1 * s / k)
    high = ("out", rc2, rho2, rho2 * s / k, rho2)

    def cone(z0, z1):
        return ("cone", rb - s * (z0 - h0), rb - s * (z1 - h0), z1 - z0)

    outer = T.check([("cyl", R0, h0), low, cone(za, zb), high])
    only_low = T.check([("cyl", R0, h0), low, cone(za, H)])
    only_high = T.check([("cyl", R0, h0), cone(h0, zb), high])
    v0 = PI * R0 * R0 * h0
    v1 = v0 + T.piece_volume(("cone", rb, rt, h1))
    drilled = PI * d * d * H / 4
    v = T.volume(outer) - drilled
    plate = cyl_step("A", (0, 0, 0), R0, h0)
    boss = cone_step("B", (0, 0, h0), rb, rt, h1, "+z", mode="join", target="A")
    r_in = {"op": "fillet", "body": "A", "r": D(rho1), "edges": [pick(rim(rb, h0), min(R0 - rb, zb - za, h0))]}
    r_top = {"op": "fillet", "body": "A", "r": D(rho2), "edges": [pick(rim(rt, H), min(zb - za, rt - d / 2))]}
    hole = hole_step("A", (0, 0, H), (0, 0, -1), d)
    head = ("A round plate of radius %s and thickness %s carrying a tapered boss on its axis: a cone "
            "frustum of radius %s at the plate and %s at the top, %s high. "
            % (fmt(R0), fmt(h0), fmt(rb), fmt(rt), fmt(h1)))
    rounds = ("the corner where the boss meets the plate is rounded to radius %s and the boss's top "
              "rim to radius %s" % (fmt(rho1), fmt(rho2)))
    drill = "a hole of diameter %s is drilled down the axis through everything" % fmt(d)
    if order == "rounds_hole":
        build = [plate, boss, r_in, r_top, hole]
        stages = [v0, v1, T.volume(only_low), T.volume(outer), v]
        text = head + "First " + rounds + "; then " + drill + "."
    else:
        build = [plate, boss, hole, r_top, r_in]
        stages = [v0, v1, v1 - drilled, T.volume(only_high) - drilled, v]
        text = head + "First " + drill + "; then " + rounds + "."
    if g is not None:
        text += " The hole's rim is %s from the top round." % fmt(g)
    area = T.area(outer) - PI * d * d / 2 + PI * d * H
    bore = S.cyl(d / 2, H)
    klass = "regular" if g is None else "degenerate" if g == 0 else "subtol" if g <= TAU else "regular"
    return Core("chain.cone_boss", "chain", params, text, build, klass,
                ref=S.diff(T.solid(outer), bore), volume=v, area=area, bbox=((-R0, -R0, 0), (R0, R0, H)),
                stages=stages, traps={"noop": stages[-2]}, deltas=[("bore", bore, drilled)])
