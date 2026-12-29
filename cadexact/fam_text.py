"""Text: letters of a font file cut into a part, raised on it, cut through it, or standing alone.

About one part in a hundred of a large set of real assemblies carries text. To a modeller it is
a sketch of many small closed curves at once, some inside others, and a boolean with a tool of
hundreds of faces. The font is the corpus's own (cadexact/font.py), handed to the program as a
file, so the outlines are known exactly: with A the area inside the letters and U the length of
all their outlines, a text pushed d deep changes a block's volume by A d and its skin by U d. A is
rational. U, which is held between proven bounds, only sets the area, a secondary measure.

`text` steps ask for the program's own text command. The text.drawn family asks for the same letters as
sketch curves, with the counters as holes in the profile, of every program that can draw a
control-point curve. Where the letters stand on the part is given, and nothing in the answer
depends on it: a program that spaces them a little differently is not wrong.
"""
from fractions import Fraction as Q

from . import font as F
from . import solid as S
from .exact import q
from .fam_base import SC3, family, box_step, box_area, fmt
from .fam_freeform import profile
from .fam_sketch import extrude_step, sketch_plane
from .item import D, P
from .item import Core as _Core

SUB = "text"
LABEL = "modeler"
FONT = "last-stand.ttf"
NEW = {"_since": "0.11.0"}
ABOUT = 'the text "%s" in the font file %s, capitals %s high'


def Core(*a, **kw):
    """Letters are too fine for the sampled check of cadexact/verify.py; tests/test_text.py reads the
    font file and the recipes by a second method instead."""
    return _Core(*a, numeric=False, **kw)


def _cases(rows, sizes=1):
    """The first `sizes` designs at three sizes, the rest at one."""
    return [dict(r, _scales=SC3 if k < sizes else ["1"], **NEW) for k, r in enumerate(rows)]


def text_step(name, plane, text, cap, d1, d2=0, mode="new", target=None):
    st = {"op": "text", "name": name, "mode": mode, "plane": plane, "font": FONT, "text": text, "cap": D(cap), "d1": D(d1), "d2": D(d2)}
    if target:
        st["target"] = target
    return st


def letters(text, cap, d1, d2=0, at=(0, 0, 0), M=S.IDENT, start=(0, 0)):
    """The text as a reference solid: from d2 below its plane to d1 above it."""
    outer, holes = F.outlines(text, cap, start)
    down = lambda o: S.prism(o, Q(d1) + Q(d2), base=(0, 0, -Q(d2)))         # noqa: E731
    out = S.union(*[down(o) for o in outer]) if len(outer) > 1 else down(outer[0])
    if holes:
        out = S.diff(out, S.union(*[down(h) for h in holes]) if len(holes) > 1 else down(holes[0]))
    return S.place(out, at, M)


def _frame(plane_x, normal):
    y = tuple(normal[(i + 1) % 3] * plane_x[(i + 2) % 3] - normal[(i + 2) % 3] * plane_x[(i + 1) % 3] for i in range(3))
    return tuple(tuple(Q(a[i]) for a in (plane_x, y, normal)) for i in range(3))


def _plate(text, cap, c, rows=1):
    """A block with room for the text: (a, b, where the baseline starts)."""
    w = F.width(text, cap)
    if (w * 10 ** 6).denominator != 1:
        raise ValueError("the text's width is no short decimal")
    return w + cap, 2 * cap * rows, (cap / 2, cap / 2)


def _counters(text):
    return sum(len(F.glyph(c)[1]) for c in text)


def _solids(text):
    return sum(len(F.glyph(c)[0]) for c in text)


# the face the text goes on: (its corner as a function of the block, x, normal)
FACES = {"top": (lambda a, b, c: (0, 0, c), (1, 0, 0), (0, 0, 1)),
         "bottom": (lambda a, b, c: (a, 0, 0), (-1, 0, 0), (0, 0, -1)),
         "front": (lambda a, b, c: (0, 0, 0), (1, 0, 0), (0, -1, 0)),
         "right": (lambda a, b, c: (a, 0, 0), (0, 1, 0), (1, 0, 0))}


def _on_block(fam, text, cap, d, c, face, up):
    """The text cut d deep into a face of a block, or raised d on it."""
    a, b, start = _plate(text, cap, c)
    size = {"top": (a, b, c), "bottom": (a, b, c), "front": (a, c, b), "right": (c, a, b)}[face]
    corner, x, n = FACES[face]
    corner = tuple(Q(v) for v in corner(*size))
    M = _frame(x, n)
    at = tuple(corner[i] + M[i][0] * start[0] + M[i][1] * start[1] for i in range(3))
    A, U = F.measures(text, cap)
    solid, v0, a0 = S.box((0, 0, 0), size), q(size[0] * size[1] * size[2]), q(box_area(*size))
    if not up and d >= c:
        raise ValueError("the text goes right through")
    tool = letters(text, cap, d if up else 0, 0 if up else d, at, M)
    build = [box_step("A", (0, 0, 0), size),
             text_step("T", sketch_plane(at, x, n), text, cap, d if up else 0, 0 if up else d, "join" if up else "cut", "A")]
    sign = 1 if up else -1
    words = ("A %s x %s x %s block with a corner at the origin; %s, on its %s face, the baseline starting at (%s), %s"
             % (*(fmt(s) for s in size), ABOUT % (text, FONT, fmt(cap)), face, ", ".join(P(*at)),
                "raised %s." % fmt(d) if up else "cut %s deep." % fmt(d)))
    return Core(fam, SUB, dict(text=text, cap=cap, d=d, c=c, face=face), words, build,
                ref=S.union(solid, tool) if up else S.diff(solid, tool), volume=v0 + sign * A * d, area=a0 + U * d,
                stages=[v0, v0 + sign * A * d], traps={"no text": v0, "counters filled": _filled(text, cap, d, v0, sign)}
                if _counters(text) else {"no text": v0})


def _filled(text, cap, d, v0, sign):
    """The volume if every counter were filled in with its letter."""
    k = Q(cap) / F.CAP
    A = F.measures(text, cap)[0] + k * k * sum(F.B.area(h) for c in text for h in F.glyph(c)[1])
    return v0 + sign * A * d


def _rows(*rows):
    return [dict(text=t, cap=cap, d=d, c=c, face=f) for t, cap, d, c, f in rows]


@family("text.engrave", SUB, ["cap", "d", "c"], _cases(_rows(
        ("CAD", "14", "1", "10", "top"), ("B8", "14", "2", "10", "top"), ("O", "14", "3", "10", "top"),
        ("LAST STAND", "7", "0.5", "5", "top"), ("0123456789", "7", "1", "6", "top"), ("PART NO. 4096-B", "3.5", "0.4", "4", "top"),
        ("REV. C", "2.8", "0.2", "2", "front"), ("S", "21", "5", "12", "top"), ("X", "70", "10", "25", "bottom"),
        ("MADE IN USA", "5.6", "0.6", "4", "bottom"), ("8", "7", "18", "20", "top"), ("ON", "10.5", "1", "8", "front"),
        ("OFF", "10.5", "1", "8", "right"), ("M6X1.0", "4.2", "0.3", "5", "right"), ("RED", "35", "0.7", "15", "top"),
        ("I", "7", "1", "3", "top"), ("ABCDEFGHIKLMNOPRSTUVXYZ", "7", "0.8", "5", "top"),
        ("1234567890ABCDEFGHIKLMNOPRSTUVXYZ-1234567890", "3.5", "0.5", "4", "top")), 3),
        "A text cut a little way into a face of a block: single letters, a part number, the whole alphabet; letters with one "
        "and two counters, whose islands must stay.", label=LABEL)
def text_engrave(text, cap, d, c, face):
    return _on_block("text.engrave", text, cap, d, c, face, False)


@family("text.emboss", SUB, ["cap", "d", "c"], _cases(_rows(
        ("NEMA 23", "7", "1", "5", "top"), ("P0", "14", "2", "8", "top"), ("A", "14", "4", "6", "top"), ("HOT", "10.5", "0.8", "4", "front"),
        ("COLD", "10.5", "0.8", "4", "right"), ("PUSH", "14", "1.5", "5", "bottom"), ("9", "21", "20", "3", "top"),
        ("V2.1", "2.8", "0.3", "2", "top"), ("EXIT", "70", "5", "10", "top"), ("6 8 9 0", "7", "0.6", "4", "top"),
        ("FRAGILE", "7", "0.5", "3", "front"), ("G", "35", "3", "5", "top"), ("LOT 5530-R", "3.5", "0.4", "3", "top"),
        ("KEEP DRY", "7", "1", "4", "bottom"), ("DO NOT OPEN BEFORE 2030", "7", "0.5", "3", "top")), 3),
        "A text raised on a face of a block, in one body with it.", label=LABEL)
def text_emboss(text, cap, d, c, face):
    return _on_block("text.emboss", text, cap, d, c, face, True)


@family("text.stencil", SUB, ["cap", "c"], _cases([dict(text=t, cap=cap, c=c) for t, cap, c in (
        ("EXIT", "14", "2"), ("CAD", "14", "3"), ("8", "14", "2"), ("CUT", "35", "1"), ("0", "7", "10"), ("ZINC", "7", "0.5"),
        ("A4", "21", "3"), ("UNIT 7", "14", "1.5"), ("SHELF", "10.5", "1"), ("B", "70", "4"), ("90-60", "7", "1"), ("THIS SIDE UP", "14", "2"),
        ("ROAD", "28", "2"), ("88888888", "7", "2"))], 3),
        "A text cut right through a plate. A counter falls out as a loose piece: the answer is the plate and one body "
        "for each counter.", label=LABEL)
def text_stencil(text, cap, c):
    a, b, start = _plate(text, cap, c)
    A, U = F.measures(text, cap)
    n = _counters(text)
    v0 = q(a * b * c)
    at = (start[0], start[1], c)
    words = ("A %s x %s x %s plate with a corner at the origin; %s, on its top face, the baseline starting at (%s), cut right through%s."
             % (fmt(a), fmt(b), fmt(c), ABOUT % (text, FONT, fmt(cap)), ", ".join(P(*at)),
                ": the plate and %d loose piece%s are left" % (n, "" if n == 1 else "s") if n else ""))
    return Core("text.stencil", SUB, dict(text=text, cap=cap, c=c), words,
                [box_step("A", (0, 0, 0), (a, b, c)),
                 text_step("T", sketch_plane(at, (1, 0, 0), (0, 0, 1)), text, cap, 0, c, "cut", "A")],
                ref=S.diff(S.box((0, 0, 0), (a, b, c)), letters(text, cap, 0, c, at)), volume=v0 - A * c,
                area=q(box_area(a, b, c)) - 2 * A + U * c, bodies=1 + n, stages=[v0, v0 - A * c],
                traps=dict({"no text": v0}, **({"loose pieces lost": _filled(text, cap, c, v0, -1)} if n else {})))


@family("text.solid", SUB, ["cap", "d"], _cases([dict(text=t, cap=cap, d=d) for t, cap, d in (
        ("CAD", "14", "3"), ("O", "14", "14"), ("8", "7", "2"), ("LAST STAND", "7", "2"), ("S", "35", "5"), ("0123456789", "14", "4"),
        ("R", "70", "0.5"), ("GO", "21", "10"), ("KIT 4", "10.5", "2"), ("ABCDEFGHIKLMNOPRSTUVXYZ", "7", "1"), ("1.5", "3.5", "1"),
        ("P-9", "14", "6"), ("H", "0.7", "0.1"), ("HOUSE", "140", "30"))], 3),
        "A text pushed out into letters that stand alone, a body each.", label=LABEL)
def text_solid(text, cap, d):
    A, U = F.measures(text, cap)
    words = "%s, in the plane z = 0, the baseline starting at the origin, pushed %s up: %d bodies." % (
        ABOUT % (text, FONT, fmt(cap)), fmt(d), _solids(text))
    words = words[0].upper() + words[1:].replace(": 1 bodies", "")
    return Core("text.solid", SUB, dict(text=text, cap=cap, d=d), words,
                [text_step("A", sketch_plane((0, 0, 0), (1, 0, 0), (0, 0, 1)), text, cap, d)],
                ref=letters(text, cap, d), volume=q(A * d), area=2 * A + U * d, bodies=_solids(text), stages=[q(A * d)],
                traps={"counters filled": _filled(text, cap, d, 0, 1)} if _counters(text) else {})


# letters that are their own image in the line half way up, and how much of that line is inside
MIDDLE = {"D": 200, "E": 380, "H": 500, "I": 100, "O": 200}
PLATES = [("flush", "CAD", "14", "2", "8"), ("sunk", "PART 08", "7", "1", "5"), ("proud", "ON", "21", "3", "8"),
          ("both", "SIDE A", "7", "1", "5"), ("both", "B", "14", "3", "8"), ("refilled", "ROD", "14", "2", "6"),
          ("two_lines", "MODEL 6", "7", "0.5", "4"), ("two_lines", "0.80", "14", "2", "8"), ("on_pad", "GEAR", "7", "1", "4"),
          ("through_pad", "TOP", "14", "2", "5"), ("halved", "HOODIE", "14", "2", "6"), ("flush", "0123456789", "7", "1", "4"),
          ("sunk", "O", "35", "4", "15"), ("two_lines", "ABCDEFGHIKLM", "7", "0.5", "3")]


@family("text.plate", SUB, ["cap", "d", "c"], _cases([dict(case=k, text=t, cap=cap, d=d, c=c) for k, t, cap, d, c in PLATES], 3),
        "Name plates: letters standing in a recess, level with the rim, below it or above it; text on both faces, in two "
        "lines, on a raised pad and right through it; a text cut and filled again by the same text; and an engraved plate cut "
        "in two along the text's middle.", label=LABEL)
def text_plate(case, text, cap, d, c):
    a, b, start = _plate(text, cap, c, 2 if case == "two_lines" else 1)
    A, U = F.measures(text, cap)
    solid, v0, a0 = S.box((0, 0, 0), (a, b, c)), q(a * b * c), q(box_area(a, b, c))
    build = [box_step("A", (0, 0, 0), (a, b, c))]
    said = ABOUT % (text, FONT, fmt(cap))
    head = "A %s x %s x %s plate with a corner at the origin; " % (fmt(a), fmt(b), fmt(c))
    X, Z = (1, 0, 0), (0, 0, 1)
    m = cap / 4
    pa, pb = a - 2 * m, b - 2 * m

    def core(text_, ref, v, area, stages, **kw):
        return Core("text.plate", SUB, dict(case=case, text=text, cap=cap, d=d, c=c), head + text_, build, ref=ref, volume=v, area=area,
                    stages=stages, traps={"the last step missing": stages[-2]}, **kw)

    if case in ("flush", "sunk", "proud"):
        h = {"flush": d, "sunk": d / 2, "proud": 2 * d}[case]
        at = (*start, c - d)
        build += [box_step("P", (m, m, c - d), (pa, pb, 2 * d), "cut", "A"), text_step("T", sketch_plane(at, X, Z), text, cap, h, 0, "join", "A")]
        v1 = v0 - pa * pb * d
        return core("a recess %s deep in its top, %s in from every side; %s, on the recess's floor, the baseline starting at (%s), raised %s: %s."
                    % (fmt(d), fmt(m), said, ", ".join(P(*at)), fmt(h),
                       {"flush": "level with the rim", "sunk": "half as high as the rim", "proud": "twice as high as the rim"}[case]),
                    S.union(S.diff(solid, S.box((m, m, c - d), (m + pa, m + pb, c + d))), letters(text, cap, h, 0, at)),
                    v1 + A * h, a0 + 2 * (pa + pb) * d + U * h, [v0, v1, v1 + A * h])
    if case == "both":
        if 2 * d >= c:
            raise ValueError("the two texts meet")
        top, low, back = (*start, c), (a - start[0], start[1], Q(0)), _frame((-1, 0, 0), (0, 0, -1))
        build += [text_step("T", sketch_plane(top, X, Z), text, cap, 0, d, "cut", "A"),
                  text_step("U", sketch_plane(low, (-1, 0, 0), (0, 0, -1)), text, cap, 0, d, "cut", "A")]
        return core("%s, on its top face, the baseline starting at (%s), cut %s deep, and the same on its bottom face, read from below, from (%s)."
                    % (said, ", ".join(P(*top)), fmt(d), ", ".join(P(*low))),
                    S.diff(solid, S.union(letters(text, cap, 0, d, top), letters(text, cap, 0, d, low, back))),
                    v0 - 2 * A * d, a0 + 2 * U * d, [v0, v0 - A * d, v0 - 2 * A * d])
    if case == "two_lines":
        lines = [(start[0], start[1], c), (start[0], start[1] + 2 * cap, c)]
        build += [text_step("T%d" % k, sketch_plane(p, X, Z), text, cap, 0, d, "cut", "A") for k, p in enumerate(lines)]
        return core("%s, twice on its top face, the baselines starting at (%s) and (%s), cut %s deep."
                    % (said, *(", ".join(P(*p)) for p in lines), fmt(d)),
                    S.diff(solid, S.union(*[letters(text, cap, 0, d, p) for p in lines])),
                    v0 - 2 * A * d, a0 + 2 * U * d, [v0, v0 - A * d, v0 - 2 * A * d])
    if case in ("on_pad", "through_pad"):
        at = (*start, c + d)
        deep = d / 2 if case == "on_pad" else d
        build += [box_step("P", (m, m, c), (pa, pb, d), "join", "A"), text_step("T", sketch_plane(at, X, Z), text, cap, 0, deep, "cut", "A")]
        v1 = v0 + pa * pb * d
        return core("a pad %s high on its top, %s in from every side; %s, on the pad, the baseline starting at (%s), cut %s."
                    % (fmt(d), fmt(m), said, ", ".join(P(*at)), "half way down the pad" if case == "on_pad" else
                       "exactly as deep as the pad is high, so its floor lies level with the plate's top"),
                    S.diff(S.union(solid, S.box((m, m, c), (m + pa, m + pb, c + d))), letters(text, cap, 0, deep, at)),
                    v1 - A * deep, a0 + 2 * (pa + pb) * d + U * deep, [v0, v1, v1 - A * deep])
    at = (*start, c)
    cut = text_step("T", sketch_plane(at, X, Z), text, cap, 0, d, "cut", "A")
    if case == "refilled":
        build += [cut, text_step("F", sketch_plane((*start, c - d), X, Z), text, cap, d, 0, "join", "A")]
        return core("%s, on its top face, the baseline starting at (%s), cut %s deep; then the same text raised from the bottom of "
                    "the cut to the top: the plate again, whole." % (said, ", ".join(P(*at)), fmt(d)),
                    solid, v0, a0, [v0, v0 - A * d, v0], klass="degenerate")
    if case == "halved":
        # every letter here is its own image in the line half way up
        k = cap / F.CAP
        chord = k * sum(MIDDLE[ch] for ch in text)
        y = start[1] + cap / 2
        build += [cut, box_step("K", (0, y, 0), (a, b - y, 2 * c), "cut", "A")]
        v1 = v0 - A * d
        v2 = q(a * y * c) - A * d / 2
        return core("%s, on its top face, the baseline starting at (%s), cut %s deep; then everything beyond y = %s, half way up the "
                    "letters, cut away." % (said, ", ".join(P(*at)), fmt(d), fmt(y)),
                    S.inter(S.diff(solid, letters(text, cap, 0, d, at)), S.half((0, 1, 0), y)), v2,
                    q(box_area(a, y, c)) + U * d / 2 - chord * d, [v0, v1, v2])
    raise ValueError(case)


def region(text, cap, start):
    """The text's outlines as a recipe's profile: every outer one, and the counters as holes."""
    outer, holes = F.outlines(text, cap, start)
    return {"kind": "region", "outlines": [profile([F.cubic(p) for p in o]) for o in outer],
            "holes": [profile([F.cubic(p) for p in h]) for h in holes]}


DRAWN = [("cut", "CAD", "14", "1", "10"), ("cut", "O", "14", "3", "10"), ("join", "B8", "14", "2", "8"), ("cut", "LAST STAND", "7", "0.5", "5"),
         ("join", "PART NO. 4096-B", "3.5", "0.4", "4"), ("cut", "ABCDEFGHIKLMNOPRSTUVXYZ", "7", "0.8", "5"), ("join", "0123456789", "7", "1", "6"),
         ("through", "EXIT", "14", "2", "2"), ("through", "CAD", "14", "3", "3"), ("through", "8", "7", "2", "2"), ("new", "S", "35", "5", "1"),
         ("new", "GO", "21", "10", "1"), ("new", "LAST STAND", "7", "2", "1"), ("cut", "I", "7", "1", "3"), ("join", "HOT", "10.5", "0.8", "4"),
         ("cut", "REV. C", "2.8", "0.2", "2")]


@family("text.drawn", SUB, ["cap", "d", "c"], _cases([dict(mode=m, text=t, cap=cap, d=d, c=c) for m, t, cap, d, c in DRAWN], 3),
        "The same letters given as sketch curves, lines and cubic control-point curves, all in one profile with the counters as "
        "holes in it: cut into a block, raised on it, cut through it and standing alone. For programs with a text command and "
        "without.", label=LABEL)
def text_drawn(mode, text, cap, d, c):
    a, b, start = _plate(text, cap, c)
    A, U = F.measures(text, cap)
    X, Z = (1, 0, 0), (0, 0, 1)
    n = len(F.outlines(text, cap)[0]) + _counters(text)
    said = "the text \"%s\", capitals %s high, drawn as %d closed outline%s of lines and cubic curves, all in one sketch" % (
        text, fmt(cap), n, "" if n == 1 else "s")
    params = dict(mode=mode, text=text, cap=cap, d=d, c=c)
    if mode == "new":
        params.pop("c")
        return Core("text.drawn", SUB, params, "In the plane z = 0, %s, pushed %s up." % (said, fmt(d)),
                    [extrude_step("A", sketch_plane((0, 0, 0), X, Z), region(text, cap, (0, 0)), d)], ref=letters(text, cap, d), volume=q(A * d),
                    area=2 * A + U * d, bodies=_solids(text), stages=[q(A * d)],
                    traps={"counters filled": _filled(text, cap, d, 0, 1)} if _counters(text) else {})
    solid, v0, a0 = S.box((0, 0, 0), (a, b, c)), q(a * b * c), q(box_area(a, b, c))
    up = mode == "join"
    sign = 1 if up else -1
    if mode == "through" and d != c:
        raise ValueError("a cut right through is as deep as the plate")
    step = extrude_step("T", sketch_plane((0, 0, c), X, Z), region(text, cap, start), d if up else 0, 0 if up else d, mode="join" if up else "cut",
                        target="A")
    tool = letters(text, cap, d if up else 0, 0 if up else d, (0, 0, c), S.IDENT, start)
    traps = {"no text": v0}
    if _counters(text):
        traps["counters filled"] = _filled(text, cap, d, v0, sign)
    return Core("text.drawn", SUB, params, "A %s x %s x %s block with a corner at the origin; on its top face, %s, %s."
                % (fmt(a), fmt(b), fmt(c), said, "raised %s" % fmt(d) if up else "cut right through" if mode == "through" else "cut %s deep" % fmt(d)),
                [box_step("A", (0, 0, 0), (a, b, c)), step], ref=S.union(solid, tool) if up else S.diff(solid, tool),
                volume=v0 + sign * A * d, area=a0 + U * d - (2 * A if mode == "through" else 0),
                bodies=1 + _counters(text) if mode == "through" else 1, stages=[v0, v0 + sign * A * d], traps=traps)
