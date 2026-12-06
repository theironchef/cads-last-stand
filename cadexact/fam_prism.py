"""Feature chains on blocks: rounds on rounds, hollowings of rounded and drafted blocks,
pockets, and holes, one after another.

The volumes come from two shapes with exact formulas (cadexact/shapes.py): a block with
its vertical edges rounded, and the same block with one end loop of edges rounded as
well. docs/DERIVATIONS.md ("Feature chains") has each argument.
"""
from fractions import Fraction as Q

from . import shapes as T
from . import solid as S
from .exact import PI, sqrt
from .item import Core, D, pick
from .fam_base import (family, box_step, cyl_step, box_area, plane, gap_class, fmt, ladder,
                       rational_sqrt, BLOCK)
from .fam_turn import SHRINK


def _verticals(lo, hi, z):
    (x0, y0), (x1, y1) = lo, hi
    return [(x0, y0, z), (x1, y0, z), (x0, y1, z), (x1, y1, z)]


def _loop(lo, hi, rho, z, depth, extra=None):
    """Picks for the eight edges of a rounded rectangle's loop at height z: four straight
    sides and four corner arcs. `depth` is how far the nearest parallel loop is."""
    (x0, y0), (x1, y1) = lo, hi
    more = [] if extra is None else [extra]
    out = []
    for p in T.side_mids(lo, hi, z):
        along = (x1 - x0) if p[1] in (y0, y1) else (y1 - y0)
        out.append(pick(p, min([(along - 2 * rho) / 2, depth] + more)))
    for p in T.corner_picks(lo, hi, rho, z):
        out.append(pick(p, min([rho / 2, depth] + more)))
    return out


# =====================================================================================
# A tray: round the vertical edges, hollow from the top, drill the floor
# =====================================================================================

_TRAY = dict(BLOCK, r="5")


@family("chain.tray", "chain", ["a", "b", "c", "r", "rho", "t"],
        [dict(_TRAY, order=o, rho=rho, t=t)
         for rho, t in (("8", "3"), ("3", "4"), ("12", "2"))
         for o in ("round_shell_hole", "shell_round_hole", "hole_round_shell")
         if not (o == "shell_round_hole" and rho == "12")]
        + ladder(dict(_TRAY, order="round_shell_hole", t="3"), "eps")
        + ladder(dict(_TRAY, order="hole_round_shell", t="3"), "eps"),
        "A block with its four vertical edges rounded to radius rho, hollowed from the top to "
        "walls t thick, and a hole of radius r through the middle of the floor, in three "
        "orders with three different answers. Rounding before hollowing rounds the cavity's "
        "corners too, to rho - t; hollowing first leaves them sharp; drilling first makes the "
        "hollowing leave a tube of wall t standing around the hole. The eps cases set "
        "rho = t + eps: the cavity's corner rounds shrink to nothing.")
def chain_tray(a, b, c, r, order, t, rho=None, eps=None):
    params = dict(a=a, b=b, c=c, r=r, order=order, t=t)
    if eps is None:
        params["rho"] = rho
    else:
        params["eps"] = eps
        rho = t + eps
    if not (0 < 2 * rho < min(a, b) and 0 < t < c and r > 0 and r + 2 * t < min(a, b) / 2 and r < 3 * a / 8):
        raise ValueError("the rounds, the wall and the hole must fit")
    x, y, z = a - 2 * t, b - 2 * t, c - t
    ri = max(rho - t, Q(0))
    v0 = a * b * c
    out_v = T.plan_area(a, b, rho) * c
    soft, sharp = T.plan_area(x, y, ri) * z, x * y * z
    breaks = rho > t and 2 * (rho - t) ** 2 >= rho * rho
    floor_hole, bore = PI * r * r * t, PI * r * r * c
    tube = PI * (r + t) ** 2 * z
    answers = {"round_shell_hole": out_v - soft - floor_hole,
               "hole_round_shell": out_v - bore - (soft - tube)}
    if not breaks:
        answers["shell_round_hole"] = out_v - sharp - floor_hole
    if order not in answers:
        raise ValueError("the round would break into the cavity")
    blk = box_step("A", (0, 0, 0), (a, b, c))
    fillet = {"op": "fillet", "body": "A", "r": D(rho),
              "edges": [pick(p, min(a, b, c / 2, t)) for p in _verticals((0, 0), (a, b), c / 2)]}
    px = a - a / 8
    shell = {"op": "shell", "body": "A", "t": D(t),
             "open": [pick((px, b / 2, c), min(a / 8, b / 2 - rho, px - a / 2 - r))]}
    hole = cyl_step("H", (a / 2, b / 2, 0), r, c, "+z", mode="cut", target="A")
    outer = T.pill_solid((0, 0, 0), (a, b, c), rho)
    cav_soft = T.pill_solid((t, t, t), (a - t, b - t, c), ri)
    cav_sharp = S.box((t, t, t), (a - t, b - t, c))
    drill = S.cyl(r, c, base=(a / 2, b / 2, 0))
    say = dict(round="its four vertical edges are rounded to radius %s" % fmt(rho),
               shell="it is hollowed to walls %s thick with the top face removed" % fmt(t),
               hole="a hole of radius %s is drilled down through its middle" % fmt(r))
    if order == "round_shell_hole":
        build, steps = [blk, fillet, shell, hole], ("round", "shell", "hole")
        stages = [v0, out_v, out_v - soft, answers[order]]
        ref, cavity, cav_v = S.diff(S.diff(outer, cav_soft), drill), cav_soft, soft
    elif order == "shell_round_hole":
        build, steps = [blk, shell, fillet, hole], ("shell", "round", "hole")
        stages = [v0, v0 - sharp, out_v - sharp, answers[order]]
        ref, cavity, cav_v = S.diff(S.diff(outer, cav_sharp), drill), cav_sharp, sharp
    else:
        build, steps = [blk, hole, fillet, shell], ("hole", "round", "shell")
        stages = [v0, v0 - bore, out_v - bore, answers[order]]
        cavity = S.diff(cav_soft, S.cyl(r + t, c, base=(a / 2, b / 2, 0)))
        ref, cav_v = S.diff(S.diff(outer, drill), cavity), soft - tube
    text = ("A %s x %s x %s block: first %s, then %s, then %s."
            % (fmt(a), fmt(b), fmt(c), say[steps[0]], say[steps[1]], say[steps[2]]))
    v = answers[order]
    traps = {"noop": stages[-2]}
    for o, w in answers.items():
        if o != order and not (rho <= t and {o, order} == {"round_shell_hole", "shell_round_hole"}):
            traps["order_" + o] = w
    # every face lies on the skin of the block, on the skin of the cavity (a convex body
    # inside the block), on the top plane, or on the hole or the tube around it
    area_hi = 2 * box_area(a, b, c) + a * b + 2 * PI * (2 * r + t) * c
    return Core("chain.tray", "chain", params, text, build,
                "regular" if eps is None else gap_class(eps, "degenerate"),
                ref=ref, volume=v, area_hi=area_hi, bbox=((0, 0, 0), (a, b, c)), stages=stages,
                traps=traps, deltas=[("cavity", cavity, cav_v)])


# =====================================================================================
# A crown: round the vertical edges, round the top loop, hollow from the bottom
# =====================================================================================

@family("chain.crown", "chain", ["a", "b", "c", "rho", "r2", "t"],
        [dict(BLOCK, order="round_shell", rho="8", r2="5", t="2"),
         dict(BLOCK, order="round_shell", rho="8", r2="8", t="2"),
         dict(BLOCK, order="round_shell", rho="8", r2="3", t="5"),
         dict(BLOCK, order="round_shell", rho="4", r2="2", t="6"),
         dict(BLOCK, order="shell_round", rho="4", r2="2", t="6"),
         dict(BLOCK, order="round_shell", rho="5", r2="5", t="5"),
         dict(BLOCK, order="shell_round", rho="5", r2="5", t="5"),
         dict(a="30", b="30", c="30", order="round_shell", rho="10", r2="10", t="4")]
        + ladder(dict(BLOCK, order="round_shell", rho="8", t="3"), "eps"),
        "A block with its four vertical edges rounded to radius rho, then the whole top loop "
        "of edges, four straight and four curved, rounded to radius r2, then hollowed from the "
        "bottom to walls t thick. The second round runs over the first: at each corner it is "
        "a piece of a torus, or of a sphere when r2 = rho. The hollowing offsets all of it: "
        "the cavity has rounds rho - t and r2 - t, each gone once t reaches it. With t at "
        "least rho the cavity is a plain block, and hollowing first gives the same solid. The "
        "eps cases set r2 = t + eps: the cavity's top rounds shrink to nothing.")
def chain_crown(a, b, c, order, rho, t, r2=None, eps=None):
    params = dict(a=a, b=b, c=c, order=order, rho=rho, t=t)
    if eps is None:
        params["r2"] = r2
    else:
        params["eps"] = eps
        r2 = t + eps
    if not (0 < r2 <= rho and 2 * rho < min(a, b) and r2 < c and 0 < t < c and 2 * t < min(a, b)):
        raise ValueError("the rounds and the wall must fit")
    x, y, z = a - 2 * t, b - 2 * t, c - t
    v0 = a * b * c
    v1 = T.plan_area(a, b, rho) * c
    v2 = T.pill_volume(a, b, c, rho, r2)
    ri, r2i = max(rho - t, Q(0)), max(r2 - t, Q(0))
    cav_v = T.pill_volume(x, y, z, ri, r2i)
    cavity = T.pill_solid((t, t, 0), (a - t, b - t, z), ri, r2i)
    blk = box_step("A", (0, 0, 0), (a, b, c))
    first = order == "round_shell"
    if not first and t < rho:
        raise ValueError("the rounds would break into the cavity")
    near = None if first else t
    vert = {"op": "fillet", "body": "A", "r": D(rho),
            "edges": [pick(p, min([a, b, c / 2] + ([] if first else [t]))) for p in _verticals((0, 0), (a, b), c / 2)]}
    loop = {"op": "fillet", "body": "A", "r": D(r2), "edges": _loop((0, 0), (a, b), rho, c, c, near)}
    shell = {"op": "shell", "body": "A", "t": D(t), "open": [pick((a / 2, b / 2, 0), min(a / 2, b / 2, c - r2))]}
    if first:
        build, stages = [blk, vert, loop, shell], [v0, v1, v2, v2 - cav_v]
        text = ("A %s x %s x %s block: first its four vertical edges are rounded to radius %s, then "
                "all eight edges around its top face to radius %s, then it is hollowed to walls %s "
                "thick with the bottom face removed." % (fmt(a), fmt(b), fmt(c), fmt(rho), fmt(r2), fmt(t)))
    else:
        build, stages = [blk, shell, vert, loop], [v0, v0 - cav_v, v1 - cav_v, v2 - cav_v]
        text = ("A %s x %s x %s block: first it is hollowed to walls %s thick with the bottom face "
                "removed, then its four outer vertical edges are rounded to radius %s, then all "
                "eight edges around its top face to radius %s." % (fmt(a), fmt(b), fmt(c), fmt(t), fmt(rho), fmt(r2)))
    # outside and inside are convex bodies within the block; the rim lies in the bottom plane
    area_hi = 2 * box_area(a, b, c) + a * b
    return Core("chain.crown", "chain", params, text, build,
                "regular" if eps is None else gap_class(eps, "degenerate"),
                ref=S.diff(T.pill_solid((0, 0, 0), (a, b, c), rho, r2), cavity), volume=v2 - cav_v,
                area_hi=area_hi, bbox=((0, 0, 0), (a, b, c)), stages=stages, traps={"noop": stages[-2]},
                deltas=[("cavity", cavity, cav_v)])


# =====================================================================================
# A drafted tub: draft the four sides, hollow from the top
# =====================================================================================

@family("chain.draft_tub", "chain", ["a", "b", "c", "t"],
        [dict(BLOCK, order="draft_shell", s="0.225", t="3"), dict(BLOCK, order="shell_draft", s="0.1", t="3"),
         dict(BLOCK, order="draft_shell", s="0.02371875", t="2"), dict(BLOCK, order="shell_draft", s="0.02371875", t="2"),
         dict(a="60", b="60", c="20", order="draft_shell", s="0.75", t="2"),
         dict(BLOCK, order="draft_shell", s="0.225", t="0.5")]
        + ladder(dict(BLOCK, order="shell_draft", t="3"), "w"),
        "A block with its four sides drafted about the bottom face with slope s and hollowed "
        "from the top to walls t thick, in both orders. Drafting first, the hollowing offsets "
        "the leaning faces: the walls are t thick measured square to them. Hollowing first, "
        "the cavity stays a block and the draft thins the walls toward the top. The w cases "
        "choose the slope that leaves the walls w thick at the top: at w = 0 they end in a "
        "knife edge, and for w < 0 the leaning faces cut the top of the walls away.")
def chain_draft_tub(a, b, c, order, t, s=None, w=None):
    params = dict(a=a, b=b, c=c, order=order, t=t)
    if w is None:
        params["s"] = s
    else:
        params["w"] = w
        s = (t - w) / c
    at, bt = a - 2 * s * c, b - 2 * s * c
    if not (0 < s < 1 and at > 0 and bt > 0 and 0 < t < c and 2 * t < min(a, b)):
        raise ValueError("the draft and the wall must fit")
    v0 = a * b * c
    out_v = c * (a * b - s * c * (a + b) + s * s * c * c * Q(4, 3))
    frustum = S.inter(S.box((0, 0, 0), (a, b, c)), S.half((-1, 0, s), 0), S.half((1, 0, s), a),
                      S.half((0, -1, s), 0), S.half((0, 1, s), b))
    blk = box_step("A", (0, 0, 0), (a, b, c))
    sides = [(0, b / 2, c / 2), (a, b / 2, c / 2), (a / 2, 0, c / 2), (a / 2, b, c / 2)]
    X, Y = a - 2 * t, b - 2 * t
    block_cut = X * Y * (c - t)
    if order == "draft_shell":
        k = rational_sqrt(1 + s * s)
        A, B = a - 2 * t * k, b - 2 * t * k        # the cavity's width at height 0, were it that deep
        if not (A - 2 * s * c > 0 and B - 2 * s * c > 0):
            raise ValueError("the wall does not leave a cavity")
        cav_v = (A * B * (c - t) - s * (A + B) * (c * c - t * t) + s * s * (c ** 3 - t ** 3) * Q(4, 3))
        cavity = S.inter(S.box((0, 0, t), (a, b, c)), S.half((-1, 0, s), -t * k), S.half((1, 0, s), a - t * k),
                         S.half((0, -1, s), -t * k), S.half((0, 1, s), b - t * k))
        draft = {"op": "draft", "body": "A", "slope": D(s), "neutral": plane((0, 0, 0), (0, 0, 1)),
                 "faces": [pick(p, min(a, b, c) / 2) for p in sides]}
        shell = {"op": "shell", "body": "A", "t": D(t),
                 "open": [pick((a / 2, b / 2, c), min((a / 2 - s * c) / k, (b / 2 - s * c) / k, c))]}
        build, stages = [blk, draft, shell], [v0, out_v, out_v - cav_v]
        Ab, Bb, At, Bt = A - 2 * s * t, B - 2 * s * t, A - 2 * s * c, B - 2 * s * c
        area = (a * b + (a + at + b + bt) * c * k + (at * bt - At * Bt)
                + (Ab + At + Bb + Bt) * (c - t) * k + Ab * Bb)
        kw = dict(area=area)
        traps = {"noop": out_v}
        if s * c < t:
            traps["other_order"] = out_v - block_cut
        text = ("A %s x %s x %s block: first its four side faces are drafted about the bottom face, "
                "each leaning inward by %s per unit of height, then it is hollowed to walls %s thick "
                "with the top face removed." % (fmt(a), fmt(b), fmt(c), fmt(s), fmt(t)))
        klass, top = "regular", c
    else:
        cavity = S.box((t, t, t), (a - t, b - t, c))
        if s * c <= t:
            cav_v, top = block_cut, c
            area = (a * b + (a + at + b + bt) * c * sqrt(1 + s * s) + (at * bt - X * Y)
                    + 2 * (X + Y) * (c - t) + X * Y)
            kw = dict(area=area)
        else:
            # above the height zs the leaning faces lie inside the cavity: nothing is left there
            zs = t / s
            cav_v = (X * Y * (zs - t) + a * b * (c - zs) - s * (a + b) * (c * c - zs * zs)
                     + s * s * (c ** 3 - zs ** 3) * Q(4, 3))
            top = zs
            kw = dict(area_hi=2 * box_area(a, b, c) + a * b)
        draft = {"op": "draft", "body": "A", "slope": D(s), "neutral": plane((0, 0, 0), (0, 0, 1)),
                 "faces": [pick(p, min(a / 2, b / 2, c / 2, t)) for p in sides]}
        shell = {"op": "shell", "body": "A", "t": D(t), "open": [pick((a / 2, b / 2, c), min(a / 2, b / 2, c))]}
        build, stages = [blk, shell, draft], [v0, v0 - block_cut, out_v - cav_v]
        traps = {"noop": v0 - block_cut}
        text = ("A %s x %s x %s block: first it is hollowed to walls %s thick with the top face "
                "removed, then its four outer side faces are drafted about the bottom face, each "
                "leaning inward by %s per unit of height.%s"
                % (fmt(a), fmt(b), fmt(c), fmt(t), fmt(s),
                   "" if w is None else " At the top the walls are left %s thick." % fmt(w) if w > 0 else
                   " At the top the walls end in a knife edge." if w == 0 else
                   " The leaning faces cut the top of the walls away: nothing is left above the "
                   "height t / s."))
        klass = "regular" if w is None else gap_class(w, "degenerate")
    return Core("chain.draft_tub", "chain", params, text, build, klass,
                ref=S.diff(frustum, cavity), volume=out_v - cav_v,
                bbox=((0, 0, 0), (a, b, top)) if top == c else None,
                stages=stages, traps=traps, **kw)


# =====================================================================================
# A pocket: cut it, round its vertical edges, round its floor loop, drill its floor
# =====================================================================================

_POCKET = dict(a="80", b="60", c="30", wx="50", wy="30", p="18")


@family("chain.pocket", "chain", ["a", "b", "c", "wx", "wy", "p", "rho", "r2", "rh"],
        [dict(_POCKET, order=o, rho=rho, r2=r2, rh=rh)
         for rho, r2, rh in (("6", "3", "5"), ("6", "6", "5"), ("10", "2", "8"), ("3", "1", "2"))
         for o in ("pocket_hole", "hole_pocket")]
        + ladder(dict(_POCKET, order="pocket_hole", r2="4", rh="5"), "eps", values=SHRINK)
        + ladder(dict(_POCKET, order="pocket_hole", rho="6", r2="3"), "g", values=SHRINK)
        + ladder(dict(_POCKET, order="hole_pocket", rho="6", r2="3"), "g", values=SHRINK),
        "A rectangular pocket cut into a block from the top, its four vertical edges rounded to "
        "radius rho, then the whole loop of edges around its floor rounded to radius r2, and a "
        "hole of radius rh drilled through the middle of its floor. These are rounds in "
        "inside corners: they add material. Around each corner the floor round is a piece of "
        "a torus, or of a sphere when r2 = rho. Built with the hole last and with the hole "
        "first: the same solid. The eps cases set rho = r2 + eps: the torus pieces close up "
        "into spheres. The g cases widen the hole until its rim is g short of the floor round.")
def chain_pocket(a, b, c, wx, wy, p, order, r2, rho=None, rh=None, eps=None, g=None):
    params = dict(a=a, b=b, c=c, wx=wx, wy=wy, p=p, order=order, r2=r2)
    if eps is not None:
        rho = r2 + eps
        params.update(rh=rh, eps=eps)
    elif g is not None:
        rh = min(wx, wy) / 2 - r2 - g
        params.update(rho=rho, g=g)
    else:
        params.update(rho=rho, rh=rh)
    flat = min(wx, wy) / 2 - r2 - rh               # from the hole's rim to the floor round
    if not (0 < r2 <= rho and 2 * rho < min(wx, wy) and r2 < p < c and wx < a and wy < b
            and rh > 0 and flat >= 0):
        raise ValueError("the pocket, its rounds and the hole must fit")
    x0, y0 = (a - wx) / 2, (b - wy) / 2
    x1, y1 = x0 + wx, y0 + wy
    zf = c - p                                     # the pocket's floor
    v0 = a * b * c
    void1, void2 = wx * wy * p, T.plan_area(wx, wy, rho) * p
    void = T.pill_volume(wx, wy, p, rho, r2)
    v = v0 - void - PI * rh * rh * zf
    blk = box_step("A", (0, 0, 0), (a, b, c))
    cut = box_step("P", (x0, y0, zf), (wx, wy, p), mode="cut", target="A")
    vert = {"op": "fillet", "body": "A", "r": D(rho),
            "edges": [pick(q_, min(p / 2, wx, wy, x0, y0)) for q_ in _verticals((x0, y0), (x1, y1), c - p / 2)]}
    loop = {"op": "fillet", "body": "A", "r": D(r2), "edges": _loop((x0, y0), (x1, y1), rho, zf, p)}
    hole = cyl_step("H", (a / 2, b / 2, 0), rh, c, "+z", mode="cut", target="A")
    head = "A %s x %s x %s block. " % (fmt(a), fmt(b), fmt(c))
    pocket = ("a pocket %s x %s and %s deep is cut into the middle of its top face, the pocket's four "
              "vertical edges are rounded to radius %s, and then all eight edges around its floor to "
              "radius %s" % (fmt(wx), fmt(wy), fmt(p), fmt(rho), fmt(r2)))
    drill = "a hole of radius %s is drilled down through the middle of the block" % fmt(rh)
    if order == "pocket_hole":
        build = [blk, cut, vert, loop, hole]
        stages = [v0, v0 - void1, v0 - void2, v0 - void, v]
        text = head + "First " + pocket + "; then " + drill + "."
    else:
        build = [blk, hole, cut, vert, loop]
        bore = PI * rh * rh * c
        tail = PI * rh * rh * zf                   # what is left of the hole under the pocket
        stages = [v0, v0 - bore, v0 - void1 - tail, v0 - void2 - tail, v]
        text = head + "First " + drill + "; then " + pocket + "."
    if g is not None:
        text += " The hole's rim is %s short of the floor round." % fmt(g)
    hollow = T.pill_solid((x0, y0, zf), (x1, y1, c), rho, r2, end="bottom")
    ref = S.diff(S.diff(S.box((0, 0, 0), (a, b, c)), hollow), S.cyl(rh, zf, base=(a / 2, b / 2, 0)))
    klass = ("regular" if eps is None and g is None else gap_class(eps, "regular") if eps is not None
             else gap_class(g, "degenerate"))
    # the block's skin, the pocket's (a convex hollow inside a wx x wy x p box), the hole's wall
    area_hi = box_area(a, b, c) + box_area(wx, wy, p) + 2 * PI * rh * c
    return Core("chain.pocket", "chain", params, text, build, klass, ref=ref, volume=v, area_hi=area_hi,
                bbox=((0, 0, 0), (a, b, c)), stages=stages, traps={"noop": stages[-2]},
                deltas=[("pocket", hollow, void)])


# =====================================================================================
# A tray made as a half and mirrored
# =====================================================================================

_HALF = dict(a="30", b="40", c="25")


@family("chain.mirror_tray", "chain", ["a", "b", "c", "rho", "t"],
        [dict(_HALF, order=o, rho=rho, t=t)
         for rho, t in (("8", "3"), ("3", "4"), ("12", "2"))
         for o in ("round_shell_mirror", "mirror_round_shell", "shell_mirror_round")
         if not (o == "shell_mirror_round" and rho == "12")]
        + ladder(dict(_HALF, order="round_shell_mirror", t="3"), "eps"),
        "A tray made from half of it: an a x b x c block with the face X = 0 as the cut. Its "
        "two far vertical edges are rounded, it is hollowed with the top and the cut face both "
        "removed, and it is mirrored across X = 0 and joined to its image: thin walls meeting "
        "end to end. Mirroring the block first and then rounding and hollowing gives the same "
        "solid; hollowing and mirroring before rounding leaves the cavity's corners sharp, a "
        "different one. The eps cases set rho = t + eps.")
def chain_mirror_tray(a, b, c, order, t, rho=None, eps=None):
    params = dict(a=a, b=b, c=c, order=order, t=t)
    if eps is None:
        params["rho"] = rho
    else:
        params["eps"] = eps
        rho = t + eps
    if not (0 < rho < min(a, b / 2) and 0 < t < min(a, b / 2, c)):
        raise ValueError("the rounds and the wall must fit")
    ri = max(rho - t, Q(0))
    x, y, z = 2 * a - 2 * t, b - 2 * t, c - t
    v0 = a * b * c
    out_v = T.plan_area(2 * a, b, rho) * c
    soft, sharp = T.plan_area(x, y, ri) * z, x * y * z
    breaks = rho > t and 2 * (rho - t) ** 2 >= rho * rho
    answers = {"round_shell_mirror": out_v - soft, "mirror_round_shell": out_v - soft}
    if not breaks:
        answers["shell_mirror_round"] = out_v - sharp
    if order not in answers:
        raise ValueError("the round would break into the cavity")
    blk = box_step("A", (0, 0, 0), (a, b, c))
    mirror = {"op": "mirror", "body": "A", "plane": plane((0, 0, 0), (1, 0, 0)), "join": True}
    top = pick((a / 2, b / 2, c), min(min(a, b) / 2 - rho, c))
    cut_face = pick((0, b / 2, c / 2), min(b / 2, c / 2, a))

    def fillet(xs, near):
        return {"op": "fillet", "body": "A", "r": D(rho),
                "edges": [pick((x_, y_, c / 2), min([a, b, c / 2] + near)) for x_ in xs for y_ in (0, b)]}

    say = dict(round2="its two vertical edges at X = %s are rounded to radius %s" % (fmt(a), fmt(rho)),
               round4="its four vertical edges are rounded to radius %s" % fmt(rho),
               shell2="it is hollowed to walls %s thick with the top face and the face X = 0 removed" % fmt(t),
               shell1="it is hollowed to walls %s thick with the top face removed" % fmt(t),
               mirror="it is mirrored across the plane X = 0 and joined to its image")
    if order == "round_shell_mirror":
        build = [blk, fillet((a,), []), {"op": "shell", "body": "A", "t": D(t), "open": [top, cut_face]}, mirror]
        stages = [v0, out_v / 2, (out_v - soft) / 2, out_v - soft]
        words = ("round2", "shell2", "mirror")
    elif order == "mirror_round_shell":
        build = [blk, mirror, fillet((-a, a), []), {"op": "shell", "body": "A", "t": D(t), "open": [top]}]
        stages = [v0, 2 * v0, out_v, out_v - soft]
        words = ("mirror", "round4", "shell1")
    else:
        build = [blk, {"op": "shell", "body": "A", "t": D(t), "open": [top, cut_face]}, mirror, fillet((-a, a), [t])]
        half = v0 - sharp / 2
        stages = [v0, half, 2 * half, out_v - sharp]
        words = ("shell2", "mirror", "round4")
    text = ("A %s x %s x %s block with one face on the plane X = 0: first %s, then %s, then %s."
            % (fmt(a), fmt(b), fmt(c), say[words[0]], say[words[1]], say[words[2]]))
    v = answers[order]
    traps = {"noop": stages[-2]}
    for o, w in answers.items():
        if o != order and rho > t and (o == "shell_mirror_round") != (order == "shell_mirror_round"):
            traps["order_" + o] = w
    outer = T.pill_solid((-a, 0, 0), (a, b, c), rho)
    if order == "shell_mirror_round":
        cavity, cav_v = S.box((-a + t, t, t), (a - t, b - t, c)), sharp
    else:
        cavity, cav_v = T.pill_solid((-a + t, t, t), (a - t, b - t, c), ri), soft
    area_hi = 2 * box_area(2 * a, b, c) + 2 * a * b
    return Core("chain.mirror_tray", "chain", params, text, build,
                "regular" if eps is None else gap_class(eps, "degenerate"),
                ref=S.diff(outer, cavity), volume=v, area_hi=area_hi, bbox=((-a, 0, 0), (a, b, c)),
                stages=stages, traps=traps, deltas=[("cavity", cavity, cav_v)])
