"""Contact ladders: one gap swept through zero, with an exact value at every step."""
from fractions import Fraction as Q

from . import solid as S
from .exact import PI, sqrt, acos
from .item import Core
from .fam_base import (family, box_step, cyl_step, sphere_step, box_area, segment, cap,
                       gap_class, fmt, ladder, BLOCK)


@family("contact.wall", "contact", ["a", "b", "c", "r"],
        ladder(dict(BLOCK, r="5"), "g")
        + [dict(BLOCK, r="5", g="-5", _scales=["1"]), dict(BLOCK, r="5", g="-2", _scales=["1"])],
        "A through hole whose side is g from a wall. g > 0 leaves a wall g thick; g = 0 leaves "
        "a wall of zero thickness along a line; g < 0 breaks through into a slot.")
def contact_wall(a, b, c, r, g):
    d = r + g                       # hole axis to the wall X = 0
    if d < 0 or b / 2 <= r:
        raise ValueError("out of range")
    v0 = a * b * c
    blk = S.box((0, 0, 0), (a, b, c))
    build = [box_step("A", (0, 0, 0), (a, b, c)),
             cyl_step("H", (d, b / 2, 0), r, c, mode="cut", target="A")]
    ref = S.diff(blk, S.cyl(r, c, base=(d, b / 2, 0)))
    params = dict(a=a, b=b, c=c, r=r, g=g)
    text = ("A %s x %s x %s block with a through hole of radius %s along Z, its axis at X = %s, "
            "Y = %s: " % (fmt(a), fmt(b), fmt(c), fmt(r), fmt(d), fmt(b / 2)))
    if g >= 0:
        v = v0 - PI * r * r * c
        area = box_area(a, b, c) - 2 * PI * r * r + 2 * PI * r * c
        text += ("the hole's side is %s inside the wall X = 0." % fmt(g)) if g else \
            "the hole's side touches the wall X = 0 along a line."
        return Core("contact.wall", "contact", params, text, build, gap_class(g, "nonmanifold"),
                    ref=ref, volume=v, area=area, stages=[v0, v])
    out = segment(r, d)             # the part of the tool's disc outside the block
    removed = PI * r * r - out
    chord = 2 * sqrt(r * r - d * d)
    arc_in = 2 * PI * r - 2 * r * acos(d / r)
    v = v0 - removed * c
    area = box_area(a, b, c) - 2 * removed - chord * c + arc_in * c
    return Core("contact.wall", "contact", params,
                text + "the hole breaks %s through the wall X = 0, leaving a slot." % fmt(-g),
                build, gap_class(g, "nonmanifold"), ref=ref, volume=v, area=area, stages=[v0, v])


@family("contact.boss", "contact", ["a", "b", "c", "r", "h"], ladder(dict(BLOCK, r="5", h="10"), "g"),
        "A boss on the top face whose side is g inside the face's edge. At g = 0 the boss's "
        "base circle is tangent to the edge; for g < 0 the boss overhangs. The volume never "
        "changes, and at every g the result is a proper solid.")
def contact_boss(a, b, c, r, h, g):
    d = r + g
    v0 = a * b * c
    v = v0 + PI * r * r * h
    area = box_area(a, b, c) + 2 * PI * r * h
    if g < 0:
        area = area + 2 * segment(r, d)
    text = ("A %s x %s x %s block with a boss of radius %s and height %s on its top face, the "
            "boss's axis at X = %s, Y = %s: " % (fmt(a), fmt(b), fmt(c), fmt(r), fmt(h), fmt(d), fmt(b / 2)))
    text += ("its side is %s inside the edge X = 0." % fmt(g) if g > 0 else
             "its side is tangent to the edge X = 0." if g == 0 else
             "it overhangs the edge X = 0 by %s." % fmt(-g))
    return Core("contact.boss", "contact", dict(a=a, b=b, c=c, r=r, h=h, g=g), text,
                [box_step("A", (0, 0, 0), (a, b, c)),
                 cyl_step("B", (d, b / 2, c), r, h, mode="join", target="A")],
                gap_class(g, "degenerate"),
                ref=S.union(S.box((0, 0, 0), (a, b, c)), S.cyl(r, h, base=(d, b / 2, c))),
                volume=v, area=area, stages=[v0, v])


@family("contact.flush", "contact", ["a", "b", "c", "w", "d"], ladder(dict(BLOCK, w="10", d="8"), "e"),
        "A pocket cut from the top face up to the side face X = a. e = 0 puts the tool's face "
        "in the block's face; e > 0 passes it; e < 0 leaves a wall |e| thick.")
def contact_flush(a, b, c, w, d, e):
    v0 = a * b * c
    y0 = (b - w) / 2
    wx = w + min(e, Q(0))
    v = v0 - wx * w * d
    if e >= 0:
        area = box_area(a, b, c) + 2 * w * d
    else:
        area = box_area(a, b, c) + 2 * wx * d + 2 * w * d
    klass = gap_class(e, "regular")
    alts = {}
    if klass == "subtol" and e < 0:
        alts = {"snapped": {"bodies": 1, "volume": v0 - w * w * d}}
    text = ("A %s x %s x %s block with a pocket %s wide and %s deep cut from the top face, from "
            "X = %s " % (fmt(a), fmt(b), fmt(c), fmt(w), fmt(d), fmt(a - w)))
    text += ("to the side face X = %s exactly." % fmt(a) if e == 0 else
             "to %s past the side face X = %s." % (fmt(e), fmt(a)) if e > 0 else
             "to %s short of the side face X = %s." % (fmt(-e), fmt(a)))
    return Core("contact.flush", "contact", dict(a=a, b=b, c=c, w=w, d=d, e=e), text,
                [box_step("A", (0, 0, 0), (a, b, c)),
                 box_step("K", (a - w, y0, c - d), (w + e, w, d), mode="cut", target="A")],
                klass,
                ref=S.diff(S.box((0, 0, 0), (a, b, c)), S.box((a - w, y0, c - d), (a + e, y0 + w, c))),
                volume=v, area=area, stages=[v0, v], alts=alts)


@family("contact.edge", "contact", ["a"],
        ladder(dict(a="20"), "e", ["-0.01", "0", "0.000001", "0.00001", "0.00002", "0.0001", "0.01"]),
        "Two cubes joined corner to corner. e = 0: they share one edge and nothing else, which "
        "is not a solid; e > 0: they overlap in a square bar e wide.")
def contact_edge(a, e):
    v0 = a ** 3
    A = S.box((0, 0, 0), (a, a, a))
    B = S.box((a - e, a - e, 0), (2 * a - e, 2 * a - e, a))
    build = [box_step("A", (0, 0, 0), (a, a, a)),
             box_step("B", (a - e, a - e, 0), (a, a, a), mode="join", target="A")]
    params = dict(a=a, e=e)
    text = ("Two cubes of side %s joined: one at the origin, the other with its corner at "
            "(%s, %s, 0)." % (fmt(a), fmt(a - e), fmt(a - e)))
    if e < 0:
        return Core("contact.edge", "contact", params, text + " They are apart.", build,
                    "convention", ref=S.union(A, B), volume=2 * v0, area=12 * a * a, bodies=2,
                    stages=[v0, None])
    if e == 0:
        return Core("contact.edge", "contact", params,
                    text + " They share only the edge X = Y = %s." % fmt(a), build,
                    "nonmanifold", ref=S.union(A, B), volume=2 * v0, area=12 * a * a, bodies=1,
                    alts={"split": {"bodies": 2}}, stages=[v0, 2 * v0])
    v = 2 * v0 - e * e * a
    klass = gap_class(e, "regular")
    return Core("contact.edge", "contact", params, text + " They overlap by %s." % fmt(e), build,
                klass, ref=S.union(A, B), volume=v, area=12 * a * a - 4 * e * a - 2 * e * e,
                stages=[v0, v],
                alts={"snapped": {"bodies": 2, "volume": 2 * v0}} if klass == "subtol" else {})


@family("contact.void", "contact", ["a", "R"],
        ladder(dict(a="40", R="10"), "g",
               ["-0.01", "-0.00002", "-0.00001", "0", "0.00001", "0.00002", "0.01"])
        + [dict(a="40", R="10", g="5", _scales=["1"])],
        "A spherical void cut inside a cube, g above the bottom face. g > 0: a closed void; "
        "g = 0: the void touches the face at one point; g < 0: it opens through the face.")
def contact_void(a, R, g):
    v0 = a ** 3
    vs = PI * R ** 3 * 4 / 3
    zc = R + g
    build = [box_step("A", (0, 0, 0), (a, a, a)),
             sphere_step("V", (a / 2, a / 2, zc), R, mode="cut", target="A")]
    ref = S.diff(S.box((0, 0, 0), (a, a, a)), S.sphere(R, (a / 2, a / 2, zc)))
    params = dict(a=a, R=R, g=g)
    text = ("A cube of side %s with a spherical void of radius %s cut at (%s, %s, %s): "
            % (fmt(a), fmt(R), fmt(a / 2), fmt(a / 2), fmt(zc)))
    if g >= 0:
        text += ("the void is %s above the bottom face." % fmt(g) if g else
                 "the void touches the bottom face at one point.")
        return Core("contact.void", "contact", params, text, build, gap_class(g, "nonmanifold"),
                    ref=ref, volume=v0 - vs, area=6 * a * a + 4 * PI * R * R, stages=[v0, v0 - vs])
    h = -g
    v = v0 - (vs - cap(R, h))
    area = 6 * a * a - PI * (2 * R * h - h * h) + 4 * PI * R * R - 2 * PI * R * h
    return Core("contact.void", "contact", params,
                text + "the void breaks %s through the bottom face." % fmt(h),
                build, gap_class(g, "nonmanifold"), ref=ref, volume=v, area=area, stages=[v0, v])


@family("contact.coaxial", "contact", ["r", "h"],
        ladder(dict(r="10", h="30", mode="cut"), "e",
               ["-0.01", "-0.00002", "-0.00001", "-0.000001", "0", "0.00001", "0.01"])
        + ladder(dict(r="10", h="30", mode="join"), "e", ["-0.01", "-0.00001", "0", "0.00001", "0.01"]),
        "A cylinder with a coaxial tool of radius r + e. e = 0: the two side faces are the same "
        "surface. cut: the tool removes the upper half, and for e < 0 a tube |e| thick is "
        "left. join: the tool is stacked on top, and for e != 0 a step |e| wide is left.")
def contact_coaxial(r, h, e, mode):
    h1 = h / 2
    v0 = PI * r * r * h
    rt = r + e
    params = dict(r=r, h=h, e=e, mode=mode)
    text = "A cylinder of radius %s and height %s along Z from the origin; " % (fmt(r), fmt(h))
    klass = gap_class(e, "regular")
    if mode == "cut":
        build = [cyl_step("A", (0, 0, 0), r, h),
                 cyl_step("K", (0, 0, h1), rt, h - h1, mode="cut", target="A")]
        ref = S.diff(S.cyl(r, h), S.cyl(rt, h - h1, base=(0, 0, h1)))
        text += ("a coaxial cylinder of radius %s cut from it between Z = %s and Z = %s."
                 % (fmt(rt), fmt(h1), fmt(h)))
        if e >= 0:
            v = PI * r * r * h1
            return Core("contact.coaxial", "contact", params, text, build, klass, ref=ref,
                        volume=v, area=2 * PI * r * r + 2 * PI * r * h1, stages=[v0, v])
        v = PI * r * r * h1 + PI * (r * r - rt * rt) * (h - h1)
        area = (2 * PI * r * h + PI * r * r + PI * (r * r - rt * rt) + PI * rt * rt
                + 2 * PI * rt * (h - h1))
        return Core("contact.coaxial", "contact", params, text, build, klass, ref=ref, volume=v,
                    area=area, stages=[v0, v],
                    alts={"snapped": {"bodies": 1, "volume": PI * r * r * h1}} if klass == "subtol" else {})
    build = [cyl_step("A", (0, 0, 0), r, h), cyl_step("B", (0, 0, h), rt, h, mode="join", target="A")]
    v = v0 + PI * rt * rt * h
    hi, lo = max(r, rt), min(r, rt)
    area = PI * r * r + PI * rt * rt + 2 * PI * r * h + 2 * PI * rt * h + PI * (hi * hi - lo * lo)
    text += "a coaxial cylinder of radius %s and the same height joined on top of it." % fmt(rt)
    return Core("contact.coaxial", "contact", params, text, build, klass,
                ref=S.union(S.cyl(r, h), S.cyl(rt, h, base=(0, 0, h))), volume=v, area=area,
                stages=[v0, v])


@family("contact.ball", "contact", ["a", "b", "c", "R"],
        ladder(dict(BLOCK, R="8"), "g", ["-2", "-0.01", "-0.00002", "-0.00001", "0", "0.01"]),
        "A sphere joined to the top of a block, its lowest point g above the face. g = 0: the "
        "sphere rests on the face at one point; g < 0: it sinks in.")
def contact_ball(a, b, c, R, g):
    v0 = a * b * c
    vs = PI * R ** 3 * 4 / 3
    zc = c + R + g
    A, B = S.box((0, 0, 0), (a, b, c)), S.sphere(R, (a / 2, b / 2, zc))
    build = [box_step("A", (0, 0, 0), (a, b, c)),
             sphere_step("B", (a / 2, b / 2, zc), R, mode="join", target="A")]
    params = dict(a=a, b=b, c=c, R=R, g=g)
    text = ("A %s x %s x %s block with a sphere of radius %s joined to it at (%s, %s, %s): "
            % (fmt(a), fmt(b), fmt(c), fmt(R), fmt(a / 2), fmt(b / 2), fmt(zc)))
    full = box_area(a, b, c) + 4 * PI * R * R
    if g > 0:
        return Core("contact.ball", "contact", params,
                    text + "the sphere is %s above the top face." % fmt(g), build, "convention",
                    ref=S.union(A, B), volume=v0 + vs, area=full, bodies=2, stages=[v0, None])
    if g == 0:
        return Core("contact.ball", "contact", params,
                    text + "the sphere rests on the top face at one point.", build, "nonmanifold",
                    ref=S.union(A, B), volume=v0 + vs, area=full, bodies=1,
                    alts={"split": {"bodies": 2}}, stages=[v0, v0 + vs])
    h = -g
    v = v0 + vs - cap(R, h)
    area = full - 2 * PI * R * h - PI * (2 * R * h - h * h)
    klass = gap_class(g, "regular")
    return Core("contact.ball", "contact", params,
                text + "the sphere sinks %s into the top face." % fmt(h), build, klass,
                ref=S.union(A, B), volume=v, area=area, stages=[v0, v],
                alts={"snapped": {"bodies": 2, "volume": v0 + vs}} if klass == "subtol" else {})
