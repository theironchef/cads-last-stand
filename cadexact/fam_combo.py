"""Families where two features meet: the order of the steps changes the answer."""
from . import solid as S
from .exact import PI
from .item import Core, D, pick
from .fam_base import family, box_step, box_area, fmt, BLOCK


def _edge_mids(a, b, c):
    out = []
    for y in (0, b):
        for z in (0, c):
            out.append((a / 2, y, z))
    for x in (0, a):
        for z in (0, c):
            out.append((x, b / 2, z))
    for x in (0, a):
        for y in (0, b):
            out.append((x, y, c / 2))
    return out


def rounded_volume(a, b, c, r):
    """A block with every edge rounded to radius r (docs/DERIVATIONS.md, blend.fillet_all)."""
    x, y, z = a - 2 * r, b - 2 * r, c - 2 * r
    return x * y * z + 2 * r * (x * y + y * z + z * x) + PI * r * r * (x + y + z) + PI * r ** 3 * 4 / 3


def rounded_area(a, b, c, r):
    x, y, z = a - 2 * r, b - 2 * r, c - 2 * r
    return 2 * (x * y + y * z + z * x) + 2 * PI * r * (x + y + z) + 4 * PI * r * r


@family("combo.fillet_shell", "interaction", ["a", "b", "c", "rho", "t"],
        [dict(BLOCK, order="fillet_shell", rho="5", t="3"), dict(BLOCK, order="shell_fillet", rho="5", t="3"),
         dict(BLOCK, order="fillet_shell", rho="5", t="5"), dict(BLOCK, order="fillet_shell", rho="3", t="5"),
         dict(BLOCK, order="shell_fillet", rho="3", t="5"),
         dict(a="20", b="20", c="20", order="fillet_shell", rho="8", t="2"),
         dict(a="20", b="20", c="20", order="shell_fillet", rho="4", t="2")],
        "A block with all twelve edges rounded and a sealed cavity, in both orders. Rounding "
        "first and then hollowing offsets the rounded skin inward, so the cavity's edges are "
        "rounded too, with radius rho - t; when t reaches rho they become sharp, and beyond it "
        "the cavity is a plain block. Hollowing first and then rounding leaves the cavity sharp. "
        "The two answers differ, and each item lists the other order's volume as a trap.")
def combo_fillet_shell(a, b, c, order, rho, t):
    x, y, z = a - 2 * t, b - 2 * t, c - 2 * t
    v0 = a * b * c
    outer = rounded_volume(a, b, c, rho)
    sharp = x * y * z
    round_in = rho - t
    soft = rounded_volume(x, y, z, round_in) if round_in > 0 else sharp
    params = dict(a=a, b=b, c=c, order=order, rho=rho, t=t)
    edges = [pick(p, min(min(a, b, c) / 2, t)) for p in _edge_mids(a, b, c)]
    fillet = {"op": "fillet", "body": "A", "r": D(rho), "edges": edges}
    shell = {"op": "shell", "body": "A", "t": D(t), "open": []}
    blk = box_step("A", (0, 0, 0), (a, b, c))
    out_ref = S.rbox((rho, rho, rho), (a - rho, b - rho, c - rho), rho)
    box_in = S.box((t, t, t), (a - t, b - t, c - t))
    if order == "fillet_shell":
        inner_v = soft
        if round_in > 0:
            inner = S.rbox((rho, rho, rho), (a - rho, b - rho, c - rho), round_in)
            area_in = rounded_area(x, y, z, round_in)
        else:
            inner, area_in = box_in, box_area(x, y, z)
        build, stages = [blk, fillet, shell], [v0, outer, outer - inner_v]
        klass = "degenerate" if round_in == 0 else "regular"
        text = ("A %s x %s x %s block: first all twelve edges are rounded to radius %s, then it is "
                "hollowed to walls %s thick with no face removed." % (fmt(a), fmt(b), fmt(c), fmt(rho), fmt(t)))
        other = outer - sharp
    else:
        # the round must not break into the cavity: its corner sphere has to clear the
        # cavity's corner, (rho - t) sqrt(3) < rho
        if 3 * (rho - t) ** 2 >= rho * rho and rho > t:
            raise ValueError("the round would break into the cavity")
        inner, inner_v, area_in = box_in, sharp, box_area(x, y, z)
        build, stages = [blk, shell, fillet], [v0, v0 - sharp, outer - sharp]
        klass = "regular"
        text = ("A %s x %s x %s block: first it is hollowed to walls %s thick with no face removed, "
                "then all twelve outer edges are rounded to radius %s." % (fmt(a), fmt(b), fmt(c), fmt(t), fmt(rho)))
        other = outer - soft
    v = outer - inner_v
    traps = {"no_round": v0 - inner_v, "no_cavity": outer}
    if round_in > 0:
        traps["other_order"] = other
    return Core("combo.fillet_shell", "interaction", params, text, build, klass,
                ref=S.diff(out_ref, inner), volume=v, area=rounded_area(a, b, c, rho) + area_in,
                centroid=(a / 2, b / 2, c / 2), bbox=((0, 0, 0), (a, b, c)), stages=stages, traps=traps,
                deltas=[("cavity", inner, inner_v)])
