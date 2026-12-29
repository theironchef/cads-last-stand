"""Surfaces that curve in two directions with no simple form: sections swept along free-form
paths, and free-form profiles turned and worked into a block.

Between a fifth and a third of the free-form faces in a large set of real assemblies are of
this kind. A program holds such a surface only to its own tolerance, and yet these have exact
measures:

  - a section swept square to a path that bends less tightly than the section is wide, its
    middle on the path, has volume (its area) x (the path's length), and skin (its perimeter) x
    (the length) where the section is its own image across the path; the paths here are curves
    whose length is rational (cadexact/bezier.py);
  - a free-form profile turned about an axis has the volume and skin Pappus's theorem gives,
    and a cut at the middle parameter of its curve leaves two such profiles.

docs/DERIVATIONS.md ("Curved in two directions") has the argument for every family. Smooth
lofts and patches through given edges are left out: programs fill them in by rules of their
own, so they have no one right volume.
"""
from fractions import Fraction as Q

from . import bezier as B
from . import solid as S
from .exact import PI, q
from .item import Core, D, P
from .fam_base import family, box_step, cyl_step, box_area, fmt
from .fam_freeform import SMOOTH, WORDS, _meridian, _revolved, outline, profile
from .fam_sketch import MERIDIAN, XY, line_to, revolve_step, sketch_plane, sweep_step

SUB = "freeform"
ONE = {"_scales": ["1"]}
NEW = {"_since": "0.10.0"}


def _cases(keys, all_sizes, one_size, **more):
    rows = [(r, {}) for r in all_sizes] + [(r, ONE) for r in one_size]
    return [dict({k: v for k, v in zip(keys, r) if v is not None}, **more, **one, **NEW) for r, one in rows]


# --- the paths, for a unit u ----------------------------------------------------------------

def _path(shape, u):
    """The pieces of a path that starts at the origin."""
    pairs = lambda *ws: [list(p) for p in zip(ws, ws[1:])]                       # noqa: E731
    a, b, c, up = (3, 0), (3, 1), (3, -1), (2, 2)
    if shape == "arch":
        return B.chain((0, 0), [[c, b]], 6 * u)
    if shape == "ess":
        return B.chain((0, 0), pairs(a, b, a), 3 * u)
    if shape == "wave":
        return B.chain((0, 0), pairs(a, b, a, c, a), 3 * u)
    if shape == "elbow":
        return B.chain((0, 0), [[a, up]], 6 * u)
    if shape == "u":
        return B.chain((0, 0), pairs(a, up, (0, 3)), 6 * u)
    if shape == "step":
        return B.chain((0, 0), [[a, (3, 3), a]], 6 * u)
    if shape == "led":                                  # an elbow with a straight run at each end
        mid = B.curve((12 * u, 0), [a, up], 6 * u)
        x, y = mid[-1]
        return [((0, 0), (12 * u, 0)), mid, ((x, y), (x, y + 12 * u))]
    raise ValueError(shape)


ROUTES = {
    "arch": "one cubic curve, an arch whose ends lean 3 in 4", "ess": "two cubic curves that make an S and end as they began, along +x",
    "wave": "four cubic curves that make a wave and end as they began, along +x",
    "elbow": "one cubic curve that turns from +x to +y", "u": "two cubic curves that turn from +x back to -x",
    "step": "one quintic curve that rises and ends as it began, along +x",
    "led": "a straight run along +x, one cubic curve that turns from +x to +y, and a straight run along +y",
}


def _path_step(pieces, plane):
    segs = [line_to(p[1]) if len(p) == 2 else
            {"kind": "bezier", "control": [P(*c) for c in p[1:-1]], "to": P(*p[-1])} for p in pieces]
    return {"plane": plane, "start": P(*pieces[0][0]), "segments": segs}


def _section(sec, r, t, w, h):
    """(the recipe's section, its words, area, perimeter, how far it reaches across the path)."""
    if sec == "disc":
        return {"kind": "disc", "r": D(r)}, "a disc of radius %s" % fmt(r), PI * r * r, 2 * PI * r, r
    if sec == "ring":
        i = r - t
        return ({"kind": "ring", "r": D(r), "t": D(t)}, "a ring of outer radius %s and wall %s" % (fmt(r), fmt(t)),
                PI * (r * r - i * i), 2 * PI * (r + i), r)
    return ({"kind": "rect", "w": D(w), "h": D(h)}, "a rectangle %s across the path in its plane and %s along Z" % (fmt(w), fmt(h)),
            q(w * h), q(2 * (w + h)), w / 2)


def _node(pieces, sec, r, t, w, h):
    if sec == "ring":
        return S.diff(S.swept(pieces, ("disc", r)), S.swept(pieces, ("disc", r - t)))
    return S.swept(pieces, ("disc", r) if sec == "disc" else ("rect", w, h))


def _bends(pieces, reach):
    if B.least_radius(pieces) <= reach:
        raise ValueError("the path bends tighter than the section reaches")


def _length(pieces):
    return sum((B.length(p) for p in pieces), q(0))


def _sized(sec, r, t, w, h):
    return {k: v for k, v in dict(sec=sec, r=r, t=t, w=w, h=h).items() if v is not None}


SEC = ("shape", "u", "sec", "r", "t", "w", "h")
LEN = ["u", "r", "t", "w", "h"]


# =====================================================================================
# a section swept along an open path
# =====================================================================================

@family("freeform.sweep", SUB, LEN,
        _cases(SEC, [("ess", "1", "disc", "5"), ("elbow", "1", "ring", "6", "1"), ("arch", "1", "rect", None, None, "10", "6"),
                     ("u", "1", "disc", "4")],
               [("arch", "1", "disc", "3"), ("wave", "1", "disc", "6"), ("step", "1", "disc", "2"), ("step", "1", "disc", "12"),
                ("elbow", "1", "disc", "20"), ("led", "1", "disc", "5"), ("led", "1", "ring", "8", "0.5"),
                ("wave", "1", "ring", "4", "1.5"), ("u", "1", "ring", "10", "2"), ("ess", "1", "rect", None, None, "4", "20"),
                ("elbow", "1", "rect", None, None, "30", "2"), ("led", "1", "rect", None, None, "8", "8"),
                ("wave", "1", "rect", None, None, "12", "3"), ("ess", "2", "disc", "0.5")]),
        "A disc, a ring or a rectangle swept along a path of cubic or quintic curves, some with straight "
        "runs at the ends: bent rods, hoses, pipes and strips whose skin bends both along the path and "
        "round it, by an amount that changes all the way.")
def freeform_sweep(shape, u, sec, r=None, t=None, w=None, h=None):
    path = _path(shape, u)
    step, words, A, per, reach = _section(sec, r, t, w, h)
    _bends(path, reach)
    L = _length(path)
    text = "In the plane z = 0, %s (unit %s), starting at the origin; %s swept along it, square to it all the way." % (
        ROUTES[shape], fmt(u), words)
    return Core("freeform.sweep", SUB, dict(shape=shape, u=u, **_sized(sec, r, t, w, h)), text,
                [sweep_step("A", step, _path_step(path, sketch_plane(*XY)))], ref=_node(path, sec, r, t, w, h),
                volume=A * L, area=per * L + 2 * A)


# =====================================================================================
# a section swept round a closed loop
# =====================================================================================

@family("freeform.loop", SUB, LEN,
        _cases(SEC, [("oval", "1", "disc", "3"), ("egg", "1", "rect", None, None, "4", "8")],
               [("long_oval", "1", "disc", "2"), ("bean", "1", "disc", "2"), ("wavy", "1", "disc", "1"),
                ("oval", "1", "rect", None, None, "6", "2"), ("bean", "1", "rect", None, None, "3", "10"),
                ("oval", "2", "ring", "5", "1")]),
        "A disc, a ring or a rectangle swept all the way round a smooth free-form loop, back to where it began: "
        "gaskets, handles and frames, with no ends.")
def freeform_loop(shape, u, sec, r=None, t=None, w=None, h=None):
    if shape not in SMOOTH:
        raise ValueError("the loop has corners")
    path = outline(shape, u)
    step, words, A, per, reach = _section(sec, r, t, w, h)
    _bends(path, reach)
    L = _length(path)
    text = "In the plane z = 0, %s (unit %s); %s swept all the way round it, square to it, and closed on itself." % (
        WORDS[shape], fmt(u), words)
    return Core("freeform.loop", SUB, dict(shape=shape, u=u, **_sized(sec, r, t, w, h)), text,
                [sweep_step("A", step, _path_step(path, sketch_plane(*XY)))], ref=_node(path, sec, r, t, w, h),
                volume=A * L, area=per * L)


# =====================================================================================
# channels, grooves and beads along free-form paths
# =====================================================================================

@family("freeform.channel", SUB, LEN,
        _cases(("case",) + SEC,
               [("bore", "ess", "1", "disc", "5"), ("groove", "ess", "1", "disc", "4"), ("bead", "elbow", "1", "disc", "3"),
                ("bore", "elbow", "1", "disc", "6"), ("groove", "wave", "1", "rect", None, None, "8", "10")],
               [("bore", "wave", "1", "disc", "3"), ("bore", "step", "1", "disc", "8"), ("bore", "ess", "1", "rect", None, None, "10", "6"),
                ("slot", "ess", "1", "disc", "5"), ("slot", "wave", "1", "rect", None, None, "6", "12"), ("slot", "elbow", "1", "disc", "8"),
                ("groove", "u", "1", "disc", "5"), ("groove", "arch", "1", "rect", None, None, "3", "20"),
                ("bead", "wave", "1", "disc", "4"), ("bead", "u", "1", "rect", None, None, "5", "8"),
                ("seal", "oval", "1", "rect", None, None, "3", "5"), ("seal", "egg", "1", "disc", "2"),
                ("seal", "bean", "1", "disc", "1.5"), ("rim", "oval", "1", "disc", "2"), ("rim", "long_oval", "1", "rect", None, None, "3", "6")]),
        "A block with a section swept through it or along its top: a curved bore from one side to another, an open "
        "slot from side to side, a groove or a bead that starts and stops in the face, and a groove (a seal's) or "
        "a bead round a closed loop.")
def freeform_channel(case, shape, u, sec, r=None, t=None, w=None, h=None):
    loop, through = case in ("seal", "rim"), case in ("bore", "slot")
    path = outline(shape, u) if loop else _path(shape, u)
    step, words, A, per, reach = _section(sec, r, t, w, h)
    _bends(path, reach)
    L = _length(path)
    xs, ys = [c[0] for p in path for c in p], [c[1] for p in path for c in p]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)  # the box of the control points holds the path
    m = 2 * reach + 6 * u                               # what the block has beyond the path
    lo, hi = [x0 - m, y0 - m], [x1 + m, y1 + m]
    if through:                                         # in at the block's side x = 0, along +x
        if shape not in ("ess", "wave", "step", "elbow"):
            raise ValueError("the path does not run from side to side")
        lo[0] = Q(0)
        if shape == "elbow":
            hi[1] = path[-1][-1][1]
        else:
            hi[0] = path[-1][-1][0]
    path = [tuple((x - lo[0], y - lo[1]) for x, y in p) for p in path]
    a, b = hi[0] - lo[0], hi[1] - lo[1]
    high = 4 * r if sec == "disc" else 2 * h            # twice as high as the section
    z = high / 2 if case == "bore" else high
    route = path
    if through:                                         # a straight run outside at each end
        out = 2 * reach
        (sx, sy), (ex, ey) = path[0][0], path[-1][-1]
        dx, dy = (0, 1) if shape == "elbow" else (1, 0)
        route = [((sx - out, sy), (sx, sy))] + path + [((ex, ey), (ex + out * dx, ey + out * dy))]
    solid, v0, a0 = S.box((0, 0, 0), (a, b, high)), q(a * b * high), q(box_area(a, b, high))
    tool = S.place(_node(route, sec, r, t, w, h), (0, 0, z))
    join = case in ("bead", "rim")
    sign = 1 if join else -1
    if case == "bore":
        vol, area = A * L, per * L - 2 * A
    else:
        # half of the section is in the block and half above it: the strip it takes from the top
        # is (its width) x L, and half of the section's outline stays, with any ends' halves
        vol = A * L / 2
        area = per * L / 2 - 2 * reach * L + (q(0) if loop else -A if case == "slot" else A)
    what = {"bore": "cut: a bore from one side of the block to another", "slot": "cut: an open slot from one side of the block to another",
            "groove": "cut: a groove half the section deep that starts and stops in the top face",
            "bead": "joined: a bead half the section high that starts and stops on the top face",
            "seal": "cut: a groove half the section deep, closed on itself",
            "rim": "joined: a bead half the section high, closed on itself"}[case]
    text = ("A %s x %s x %s block with a corner at the origin; in the plane z = %s, %s (unit %s)%s, starting at (%s); %s swept along "
            "it, square to it all the way, and %s."
            % (fmt(a), fmt(b), fmt(high), fmt(z), WORDS[shape] if loop else ROUTES[shape], fmt(u),
               ", with a straight run outside the block at each end" if through else "",
               ", ".join(P(*route[0][0])), words, what))
    return Core("freeform.channel", SUB, dict(case=case, shape=shape, u=u, **_sized(sec, r, t, w, h)), text,
                [box_step("A", (0, 0, 0), (a, b, high)),
                 sweep_step("K", step, _path_step(route, sketch_plane((0, 0, z))), mode="join" if join else "cut", target="A")],
                ref=S.union(solid, tool) if join else S.diff(solid, tool), volume=v0 + sign * vol, area=a0 + area,
                stages=[v0, v0 + sign * vol], traps={"no_feature": v0})


# =====================================================================================
# free-form profiles turned: domes, bowls and throats
# =====================================================================================

def _nose(u):
    return B.closed(_meridian("nose", u))


def _down(o):
    """The outline turned over: y to -y."""
    return B.closed([tuple((x, -y) for x, y in reversed(p)) for p in reversed(o)])


def _split(o):
    """A nose's curve cut at its middle parameter: ((radius, height) there, the lower half)."""
    low, _ = B.halve(o[1])
    return low[-1], low


@family("freeform.dome", SUB, ["u"],
        _cases(("case", "u"), [("dome", "1"), ("bowl", "1"), ("bored", "1"), ("throat", "1")],
               [("cut_off", "1"), ("cup", "1"), ("spindle", "1"), ("drained", "1"), ("bored_dome", "1"), ("four_domes", "1"),
                ("four_bowls", "1"), ("small_dome", "1"), ("small_bowl", "1"), ("refilled", "1")]),
        "A free-form profile turned about an axis and worked: a dome on a block and a bowl cut into one, a small "
        "one and four of each, a bowl drained by a hole down its axis, a bowl filled again by the dome that fits it, a throat with "
        "an S-shaped wall through a block, and a dome drilled down its axis, cut off flat, hollowed by a smaller "
        "copy of itself, or joined to its mirror image. The holes and the cut meet the "
        "free-form surface at the middle of its curve.")
def freeform_dome(case, u):
    o = _nose(u * {"small_dome": Q(1, 5), "small_bowl": Q(3, 10)}.get(case, 1))
    V, _ = _revolved(o, 360)
    skin = PI * 2 * B.x_moment_of_length(o[1])
    R, H = o[0][1][0], o[1][-1][1]
    disc = PI * R * R
    (rm, zm), low = _split(o)
    a = b = 60 * u if case not in ("four_domes", "four_bowls") else 50 * u
    c = 40 * u
    params = dict(case=case, u=u)
    curve = "the profile of a nose: %s out from the axis along a straight base, and back to the axis %s farther on in one cubic " \
            "curve square to both" % (fmt(R), fmt(H))
    v0, a0 = q(a * b * c), q(box_area(a, b, c))
    block = [box_step("A", (0, 0, 0), (a, b, c))]
    solid = S.box((0, 0, 0), (a, b, c))
    host = "A %s x %s x %s block with a corner at the origin; " % (fmt(a), fmt(b), fmt(c))

    def turned(name, prof, at=(Q(0), Q(0), Q(0)), mode="new"):
        ax = {"point": P(*at), "dir": P(0, 0, 1)}
        return revolve_step(name, sketch_plane(at, *MERIDIAN[1:]), profile(prof), Q(360), axis=ax, mode=mode,
                            target=None if mode == "new" else "A")

    def core(text, build, ref, v, area, **kw):
        return Core("freeform.dome", SUB, params, text, build, ref=ref, volume=v, area=area, **kw)
    mid = (a / 2, b / 2, c)
    if case in ("dome", "small_dome", "bored_dome"):
        build, ref = block + [turned("K", o, mid, "join")], S.union(solid, S.place(S.turn(o), mid))
        text = host + "%s, standing on the middle of its top, turned all the way about its axis and joined: a dome." % curve
        if case != "bored_dome":
            return core(text, build, ref, v0 + V, a0 + skin - disc, stages=[v0, v0 + V], traps={"no_feature": v0})
        # the hole takes the dome's top off where the curve is as wide as the hole
        ring, _ = _revolved(B.closed([((rm, 0), (R, 0)), low, ((rm, zm), (rm, 0))]), 360)
        v = v0 + ring - PI * rm * rm * c
        side = PI * 2 * B.x_moment_of_length(low)
        return core(text + " Then a hole of radius %s cut down its axis, from the dome's tip through the block." % fmt(rm),
                    build + [cyl_step("H", (a / 2, b / 2, 0), rm, c + H, mode="cut", target="A")],
                    S.diff(ref, S.cyl(rm, c + H, base=(a / 2, b / 2, 0))), v,
                    a0 - disc + side + PI * 2 * rm * (c + zm) - PI * rm * rm, stages=[v0, v0 + V, v], traps={"no hole": v0 + V})
    if case in ("bowl", "small_bowl", "drained", "refilled"):
        d = _down(o)
        build, ref = block + [turned("K", d, mid, "cut")], S.diff(solid, S.place(S.turn(d), mid))
        text = host + "%s, hanging down from the middle of its top, turned all the way about its axis and cut: a bowl." % curve
        if case in ("bowl", "small_bowl"):
            return core(text, build, ref, v0 - V, a0 + skin - disc, stages=[v0, v0 - V], traps={"no_feature": v0})
        if case == "refilled":
            return core(text + " Then the same profile turned again and joined: the block again, whole.",
                        build + [turned("F", d, mid, "join")], solid, v0, a0, klass="degenerate", stages=[v0, v0 - V, v0],
                        traps={"not filled": v0 - V})
        ring, _ = _revolved(B.closed([((rm, 0), (R, 0)), low, ((rm, zm), (rm, 0))]), 360)
        v = v0 - ring - PI * rm * rm * c
        side = PI * 2 * B.x_moment_of_length(low)
        return core(text + " Then a hole of radius %s cut down its axis right through the block." % fmt(rm),
                    build + [cyl_step("H", (a / 2, b / 2, 0), rm, c, mode="cut", target="A")],
                    S.diff(ref, S.cyl(rm, c, base=(a / 2, b / 2, 0))), v,
                    a0 - disc + side + PI * 2 * rm * (c - zm) - PI * rm * rm, stages=[v0, v0 - V, v], traps={"no hole": v0 - V})
    if case in ("four_domes", "four_bowls"):
        up = case == "four_domes"
        d = o if up else _down(o)
        spots = [(a * i / 4, b * j / 4, c) for j in (1, 3) for i in (1, 3)]
        if not a / 4 > R:
            raise ValueError("the domes meet")
        tools = S.union(*[S.place(S.turn(d), p) for p in spots])
        sign = 1 if up else -1
        return core(host + "%s, %s, turned all the way about its axis and %s: %s; four of them, one step each, a quarter of the "
                    "way in from two sides." % (curve, "standing on its top" if up else "hanging down from its top",
                                                "joined" if up else "cut", "a dome" if up else "a bowl"),
                    block + [turned("K%d" % k, d, p, "join" if up else "cut") for k, p in enumerate(spots)],
                    S.union(solid, tools) if up else S.diff(solid, tools), v0 + sign * 4 * V, a0 + 4 * (skin - disc),
                    stages=[v0 + sign * k * V for k in range(5)], traps={"one missing": v0 + sign * 3 * V})
    if case == "throat":
        t = B.closed(_meridian("vase", u))
        v, _ = _revolved(t, 360)
        top, (r0, r1) = t[1][-1][1], (t[1][0][0], t[1][-1][0])
        a = b = 60 * u
        solid = S.box((0, 0, 0), (a, b, top))
        v0 = q(a * b * top)
        at = (a / 2, b / 2, Q(0))
        return core("A %s x %s x %s block with a corner at the origin; the profile of a vase as high as the block (a straight base %s "
                    "out from the axis, a straight top %s out, and an S-shaped quintic side), standing in the middle of its bottom face, "
                    "turned all the way about its axis and cut: a throat right through the block."
                    % (fmt(a), fmt(b), fmt(top), fmt(r0), fmt(r1)),
                    [box_step("A", (0, 0, 0), (a, b, top)), turned("K", t, at, "cut")], S.diff(solid, S.place(S.turn(t), at)),
                    v0 - v, box_area(a, b, top) + PI * 2 * B.x_moment_of_length(t[1]) - PI * (r0 * r0 + r1 * r1),
                    stages=[v0, v0 - v], traps={"no_feature": v0})
    body, text = [turned("A", o)], "In the plane y = 0, %s, turned all the way about Z: a dome on the plane z = 0. " % curve
    whole = S.turn(o)
    if case == "bored":
        ring = B.closed([((rm, 0), (R, 0)), low, ((rm, zm), (rm, 0))])
        v, area = _revolved(ring, 360)
        return core(text + "Then a hole of radius %s cut down its axis all the way." % fmt(rm),
                    body + [cyl_step("H", (0, 0, 0), rm, H, mode="cut", target="A")], S.diff(whole, S.cyl(rm, H)), v, area,
                    stages=[V, v], traps={"no hole": V})
    if case == "cut_off":
        part = B.closed([((0, 0), (R, 0)), low, ((rm, zm), (0, zm)), ((0, zm), (0, 0))])
        v, area = _revolved(part, 360)
        return core(text + "Then everything above z = %s cut away with a block." % fmt(zm),
                    body + [box_step("T", (-2 * R, -2 * R, zm), (4 * R, 4 * R, H), mode="cut", target="A")],
                    S.inter(whole, S.half((0, 0, 1), zm)), v, area, stages=[V, v], traps={"not cut": V})
    if case == "cup":
        k = Q(3, 4)
        i = tuple(tuple((k * x, k * y) for x, y in p) for p in o)
        return core(text + "Then the same profile drawn three quarters of its size about the origin, turned and cut from it: a cup.",
                    body + [turned("K", i, mode="cut")], S.diff(whole, S.turn(i)), V * (1 - k ** 3),
                    skin * (1 + k * k) + disc * (1 - k * k), stages=[V, V * (1 - k ** 3)], traps={"not hollow": V})
    if case == "spindle":
        return core(text + "Then joined to its mirror image in the plane z = 0, where its base lies.",
                    body + [{"op": "mirror", "body": "A", "plane": {"point": P(0, 0, 0), "normal": P(0, 0, 1)}, "join": True}],
                    S.union(whole, S.turn(_down(o))), 2 * V, 2 * skin, stages=[V, 2 * V], traps={"not mirrored": V})
    raise ValueError(case)
