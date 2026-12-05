"""Two features that meet, swept through the position where they first touch.

Each family is built in both orders. Where the order changes the answer (a hole and a
hollowing), each item lists the other order's volume as a trap; where it does not (a hole
and a draft, a hole and a round), the two orders must agree with each other.
docs/DERIVATIONS.md has each argument.
"""
from . import solid as S
from .exact import PI, sqrt, acos, between
from .item import Core, D, pick
from .fam_base import (family, box_step, cyl_step, box_area, plane, segment, gap_class, fmt,
                       ladder, BLOCK)
from .fam_feature import _corner_cut


def _both(base, orders, name="g"):
    out = [dict(base, order=o) for o in orders]
    for o in orders:
        out += ladder(dict(base, order=o), name)
    return out


# =====================================================================================
# A hole and a hollowing
# =====================================================================================

@family("combo.hole_shell", "interaction", ["a", "b", "c", "r", "t"],
        _both(dict(BLOCK, r="5", t="3"), ("hole_shell", "shell_hole")),
        "A block with a vertical through hole, hollowed from the top to walls t thick, in both "
        "orders. Hole first: the hollowing leaves a wall around the hole too, a tube of outer "
        "radius r + t standing in the cavity. Hollowing first: the hole only pierces the floor. "
        "The two answers differ. The ladders move the hole toward a side wall: with the hole "
        "first, until the tube touches the wall's inner face (g is the gap between them); with "
        "the hollowing first, until the hole itself touches it and then bites into the wall.")
def combo_hole_shell(a, b, c, r, t, order, g=None):
    params = dict(a=a, b=b, c=c, r=r, t=t, order=order)
    if g is None:
        x0 = a / 2
    else:
        params["g"] = g
        x0 = (r + 2 * t + g) if order == "hole_shell" else (r + t + g)
    if not (x0 - r > 0 and x0 + r + 2 * t < a and b / 2 - r - 2 * t > 0 and c > t):
        raise ValueError("the hole and its tube must fit")
    d = x0 - t                                     # hole axis to the wall's inner face
    v0 = a * b * c
    x, y, z = a - 2 * t, b - 2 * t, c - t
    inner = x * y * z
    R = r + t
    tube = (PI * R * R - segment(R, d)) * z        # the part of the tube inside the cavity
    v_hole_first = v0 - PI * r * r * c - (inner - tube)
    v_shell_first = v0 - inner - PI * r * r * t - segment(r, d) * z
    blk = box_step("A", (0, 0, 0), (a, b, c))
    hole = cyl_step("H", (x0, b / 2, 0), r, c, "+z", mode="cut", target="A")
    px = a - a / 8
    shell = {"op": "shell", "body": "A", "t": D(t),
             "open": [pick((px, b / 2, c), min(a / 8, b / 2, px - x0 - r))]}
    box, cavity = S.box((0, 0, 0), (a, b, c)), S.box((t, t, t), (a - t, b - t, c))
    bore = S.cyl(r, c, base=(x0, b / 2, 0))
    where = "at the centre" if g is None else "with its axis %s from the face X = 0" % fmt(x0)
    if order == "hole_shell":
        v, other = v_hole_first, v_shell_first
        build, stages = [blk, hole, shell], [v0, v0 - PI * r * r * c, v]
        ref = S.diff(S.diff(box, bore), S.diff(cavity, S.cyl(R, c, base=(x0, b / 2, 0))))
        clear = (a * b - PI * r * r + 2 * (a + b) * c + 2 * PI * r * c        # outside, hole
                 + a * b - x * y + PI * (R * R - r * r)                       # rim, tube top
                 + 2 * (x + y) * z + x * y - PI * R * R + 2 * PI * R * z)     # cavity, tube wall
        tail = ("" if g is None else
                " The tube left around the hole touches the side wall's inner face along a line."
                if g == 0 else
                " The tube left around the hole stands %s clear of the side wall." % fmt(g) if g > 0 else
                " The tube left around the hole runs %s into the side wall." % fmt(-g))
        text = ("A %s x %s x %s block: first a hole of radius %s is drilled down through it %s, "
                "then it is hollowed to walls %s thick with the top face removed.%s"
                % (fmt(a), fmt(b), fmt(c), fmt(r), where, fmt(t), tail))
        zero = "nonmanifold"
    else:
        v, other = v_shell_first, v_hole_first
        build, stages = [blk, shell, hole], [v0, v0 - inner, v]
        ref = S.diff(S.diff(box, cavity), bore)
        clear = (a * b - PI * r * r + 2 * (a + b) * c + a * b - x * y
                 + 2 * (x + y) * z + x * y - PI * r * r + 2 * PI * r * t)
        tail = ("" if g is None else
                " The hole touches the side wall's inner face along a line." if g == 0 else
                " The hole is %s clear of the side wall." % fmt(g) if g > 0 else
                " The hole bites %s into the side wall." % fmt(-g))
        text = ("A %s x %s x %s block: first it is hollowed to walls %s thick with the top face "
                "removed, then a hole of radius %s is drilled down through it %s.%s"
                % (fmt(a), fmt(b), fmt(c), fmt(t), fmt(r), where, tail))
        zero = "degenerate"
    klass = "regular" if g is None else gap_class(g, zero)
    kw = dict(area=clear) if g is None or g > 0 else dict(area_hi=clear + 2 * PI * R * c)
    return Core("combo.hole_shell", "interaction", params, text, build, klass, ref=ref, volume=v,
                bbox=((0, 0, 0), (a, b, c)), stages=stages,
                traps={"noop": stages[1], "other_order": other}, **kw)


# =====================================================================================
# A hole and a draft
# =====================================================================================

def _segment_integral(r, d):
    """The integral of segment(r, x) for x from d to r (d <= r): the volume, per unit of
    slope, of the part of a cylinder beyond a plane that leans across it."""
    w = r * r - d * d
    return -(r * r * (acos(d / r) * d - sqrt(w)) + sqrt(w) * w / 3)


@family("combo.draft_hole", "interaction", ["a", "b", "c", "r"],
        _both(dict(BLOCK, r="5", s="0.2"), ("hole_draft", "draft_hole")),
        "A block with one side face drafted inward and a vertical through hole beside it, in "
        "both orders. The answers are the same solid, so the two orders must agree. g is the "
        "wall left between the hole and the drafted face at the top: at g = 0 they touch at "
        "one point of the top edge, and for g < 0 the leaning face cuts into the hole and "
        "opens a notch that runs out part-way down.")
def combo_draft_hole(a, b, c, r, s, order, g=None):
    params = dict(a=a, b=b, c=c, r=r, s=s, order=order)
    top = a - s * c                                # where the drafted face meets the top
    if g is None:
        x0 = a / 2
        if x0 + r >= top:
            raise ValueError("the hole must clear the drafted face")
    else:
        params["g"] = g
        x0 = top - g - r
        if not (-s * c < g and x0 - r > 0):
            raise ValueError("the notch must run out above the bottom face")
    v0 = a * b * c
    wedge = s * c * c * b / 2
    lost = 0 if g is None or g >= 0 else _segment_integral(r, r + g) / s
    v = v0 - wedge - (PI * r * r * c - lost)
    blk = box_step("A", (0, 0, 0), (a, b, c))
    hole = cyl_step("H", (x0, b / 2, 0), r, c, "+z", mode="cut", target="A")
    draft = {"op": "draft", "body": "A", "slope": D(s), "neutral": plane((0, 0, 0), (0, 0, 1)),
             "faces": [pick((a, b / 2, c / 2), min(b, c) / 2)]}
    ref = S.diff(S.inter(S.box((0, 0, 0), (a, b, c)), S.half((1, 0, s), a)), S.cyl(r, c, base=(x0, b / 2, 0)))
    clear = (a * b + top * b + b * c + (a + top) * c + b * c * sqrt(1 + s * s)
             - 2 * PI * r * r + 2 * PI * r * c)
    where = "at the centre" if g is None else "with its axis %s from the face X = 0" % fmt(x0)
    tail = ("" if g is None else
            " At the top the hole touches the drafted face at one point." if g == 0 else
            " At the top a wall %s thick is left between the hole and the drafted face." % fmt(g) if g > 0 else
            " At the top the drafted face cuts %s into the hole." % fmt(-g))
    if order == "hole_draft":
        build, stages = [blk, hole, draft], [v0, v0 - PI * r * r * c, v]
        text = ("A %s x %s x %s block: first a hole of radius %s is drilled down through it %s, then "
                "the face X = %s is drafted about the bottom face, leaning inward by %s per unit of "
                "height.%s" % (fmt(a), fmt(b), fmt(c), fmt(r), where, fmt(a), fmt(s), tail))
    else:
        build, stages = [blk, draft, hole], [v0, v0 - wedge, v]
        text = ("A %s x %s x %s block: first the face X = %s is drafted about the bottom face, "
                "leaning inward by %s per unit of height, then a hole of radius %s is drilled down "
                "through it %s.%s" % (fmt(a), fmt(b), fmt(c), fmt(a), fmt(s), fmt(r), where, tail))
    klass = "regular" if g is None else gap_class(g, "degenerate")
    kw = dict(area=clear) if g is None or g > 0 else dict(area_hi=clear + b * c)
    return Core("combo.draft_hole", "interaction", params, text, build, klass, ref=ref, volume=v,
                bbox=((0, 0, 0), (a, b, c)), stages=stages, traps={"noop": stages[1]}, **kw)


# =====================================================================================
# A hole and a round
# =====================================================================================

@family("combo.fillet_hole", "interaction", ["a", "b", "c", "rho", "r"],
        _both(dict(BLOCK, rho="8", r="5"), ("fillet_hole", "hole_fillet")),
        "A block with one vertical edge rounded and a horizontal through hole in the face "
        "beside it, in both orders: the same solid either way. g is the distance from the "
        "hole's rim to the line where the round meets the flat face. At g = 0 the rim touches "
        "that line at one point; for g < 0 the hole opens partly onto the round. The round "
        "takes at most g^2 / (2 rho) off the hole there, so for g < 0 the volume is given "
        "between proven bounds a fraction of the tolerance apart.")
def combo_fillet_hole(a, b, c, rho, r, order, g=None):
    params = dict(a=a, b=b, c=c, rho=rho, r=r, order=order)
    edge = a - rho                                 # where the round meets the face Y = 0
    if g is None:
        x0 = a / 2
        if x0 + r >= edge:
            raise ValueError("the hole must clear the round")
    else:
        params["g"] = g
        x0 = edge - g - r
        if not (-rho < g and x0 - r > 0):
            raise ValueError("the hole must stay on the face")
    if not 2 * r < c:
        raise ValueError("the hole must fit in the height")
    v0 = a * b * c
    corner = (1 - PI / 4) * rho * rho * c
    bore = PI * r * r * b
    plain = v0 - corner - bore
    if g is None or g >= 0:
        v = plain
    else:
        # The round has already removed part of what the hole would: the part of the hole's
        # disc beyond the line, to a depth of at most rho - sqrt(rho^2 - g^2).
        v = between(plain, plain + segment(r, r + g) * (rho - sqrt(rho * rho - g * g)),
                    "the round and the hole share at most the part of the hole's disc beyond the "
                    "round's edge, times the depth of the round there")
    blk = box_step("A", (0, 0, 0), (a, b, c))
    hole = cyl_step("H", (x0, 0, c / 2), r, b, "+y", mode="cut", target="A")
    fillet = {"op": "fillet", "body": "A", "r": D(rho), "edges": [pick((a, 0, c / 2), min(a, b, c / 2))]}
    ref = S.diff(S.diff(S.box((0, 0, 0), (a, b, c)), _corner_cut(a, 0, -1, 1, rho, c)),
                 S.cyl(r, b, base=(x0, 0, c / 2), axis="+y"))
    clear = (box_area(a, b, c) - 2 * rho * c + (PI / 2) * rho * c - 2 * (1 - PI / 4) * rho * rho
             - 2 * PI * r * r + 2 * PI * r * b)
    where = "midway along it" if g is None else "with its axis %s from the face X = 0" % fmt(x0)
    tail = ("" if g is None else
            " The hole's rim touches the edge of the round at one point." if g == 0 else
            " The hole's rim is %s from the edge of the round." % fmt(g) if g > 0 else
            " The hole's rim runs %s onto the round." % fmt(-g))
    if order == "fillet_hole":
        build, stages = [blk, fillet, hole], [v0, v0 - corner, v]
        text = ("A %s x %s x %s block: first the vertical edge at (%s, 0) is rounded to radius %s, "
                "then a hole of radius %s is drilled through it along Y at half height, %s.%s"
                % (fmt(a), fmt(b), fmt(c), fmt(a), fmt(rho), fmt(r), where, tail))
    else:
        build, stages = [blk, hole, fillet], [v0, v0 - bore, v]
        text = ("A %s x %s x %s block: first a hole of radius %s is drilled through it along Y at "
                "half height, %s, then the vertical edge at (%s, 0) is rounded to radius %s.%s"
                % (fmt(a), fmt(b), fmt(c), fmt(r), where, fmt(a), fmt(rho), tail))
    klass = "regular" if g is None else gap_class(g, "degenerate")
    kw = dict(area=clear) if g is None or g > 0 else dict(area_hi=clear + 2 * PI * r * b)
    return Core("combo.fillet_hole", "interaction", params, text, build, klass, ref=ref, volume=v,
                bbox=((0, 0, 0), (a, b, c)), stages=stages, traps={"noop": stages[1]}, **kw)
