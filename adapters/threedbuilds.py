"""Run the corpus on Claude 3D Builds (the claude.ai artifact type), through its own command.

    python adapters/threedbuilds.py --cad PATH/cad --version KERNEL [--ids FILE] [--jobs 4]

3D Builds keeps a design as text files in its CAD language, Partdown, and ships a command
(`cli.mjs`) that builds them with the same kernel as its page. This adapter writes each
recipe as Partdown, builds it, and copies down what the command reports: no language model
takes part, so what is measured is the kernel and the language, not how well Claude reads a
brief. `--cad` is a script that runs `cli.mjs`.

Which command each step uses:
  box, extrude            a sketch on a frame, `extrude` / `cut` (intersect: `cut(loft:, outside:)`)
  cylinder                a circle, `extrude` / `cut` (intersect: `cut(axis:, outside:)`)
  cone, sphere, torus     Partdown has no such primitive: half its section, `revolve` / `cut(axis:)`
  fillet, chamfer, shell, draft, hole, loft, helix sweep, pipe, patterns
                          the language's own feature of that kind
  offset_face, move_face, delete_face    `offset`, `move`, `delete`
  split                   `split`, one part file used once for each half in an assembly
  mirror                  the part so far as one `import`, and `mirror` of that
  scale                   `import` of the part so far, with `origin:` and `scale:`
  move                    an assembly that fixes the part on a frame
  roundtrip (STEP, mm)    the command's STEP export, then `import` of that file
  edit                    the step's numbers changed in the text and the design rebuilt, where
                          no later step picks an edge or a face

Edges are picked with `edges(near: point)`. Faces have no such pick on a whole part, only on
a named feature, so the adapter works out from the recipe which feature's surface the point
is on; where it cannot tell, the item is `unsupported`. Volume is the command's own
`--check` figure, multiplied up so that it prints it unrounded. (Its area and centre of mass
come from a mesh, which takes gigabytes on a large sphere, so they are not asked.) Bodies
are the solids in its STEP export, and `area` is that file's, by Open CASCADE, where
`cadquery-ocp` is installed. `valid` is false where the command prints "Fault found".
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from decimal import Decimal as D, getcontext

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _run  # noqa: E402

getcontext().prec = 40
AX = {"+x": (1, 0, 0), "+y": (0, 1, 0), "+z": (0, 0, 1), "-x": (-1, 0, 0), "-y": (0, -1, 0), "-z": (0, 0, -1)}
UP = 10 ** 9
LIMIT = 150


class Unsupported(Exception):
    pass


def vec(p):
    return tuple(D(str(c)) for c in p)


def axis(a):
    return vec(AX[a]) if isinstance(a, str) else vec(a)


def add(a, b, k=1):
    return tuple(x + D(k) * y for x, y in zip(a, b))


def dot(a, b):
    return sum((x * y for x, y in zip(a, b)), D(0))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def perp(a):
    """A direction square to `a`, exact where `a` lies along an axis or in a coordinate plane."""
    if a[0] == 0 and a[1] == 0:
        return vec((1, 0, 0))
    return (-a[1], a[0], D(0))


def n(x):
    s = format(D(x).normalize(), "f")
    return "0" if s in ("-0", "") else s


def pt(p):
    return "[" + ", ".join(n(c) for c in p) + "]"


def length(v):
    return math.sqrt(sum(float(c) ** 2 for c in v))


class Local:
    """Coordinates of a point in a frame, as floats: along x, y, z."""

    def __init__(self, o, x, y, z):
        self.o, self.axes = o, [(v, length(v)) for v in (x, y, z)]

    def __call__(self, p):
        d = add(p, self.o, -1)
        return [float(dot(d, v)) / l for v, l in self.axes]


def rect_edge(x, y, x0, x1, y0, y1):
    """Distance from (x, y) to the outline of a rectangle."""
    dx, dy = max(x0 - x, x - x1), max(y0 - y, y - y1)
    if dx <= 0 and dy <= 0:
        return min(-dx, -dy)
    return math.hypot(max(dx, 0), max(dy, 0))


def poly_edge(x, y, pts):
    best, inside = 1e300, False
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        ex, ey = bx - ax, by - ay
        l2 = ex * ex + ey * ey
        t = max(0, min(1, ((x - ax) * ex + (y - ay) * ey) / l2)) if l2 else 0
        best = min(best, math.hypot(x - ax - t * ex, y - ay - t * ey))
        if (ay > y) != (by > y) and x < ax + (y - ay) * ex / ey:
            inside = not inside
    return best, inside


class Part:
    def __init__(self, recipe):
        self.recipe = recipe
        self.lines, self.k = [], 0
        self.feats = []          # (name, distance function or None, kind, pick points)
        self.byname = {}         # recipe step name -> feature names
        self.first = None
        self.halves = False
        self.files = {}
        self.stage = 0
        self.moved = False       # a face has been offset, moved or tilted

    # writing
    def new(self, stem):
        self.k += 1
        return f"{stem}{self.k}"

    def out(self, s):
        self.lines.append("  " + s)

    def frame(self, o, z, x):
        f = self.new("f")
        self.out(f"frame {f} = place(origin: {pt(o)}, z: {pt(z)}, x: {pt(x)})")
        return f

    def sketch(self, frame, shape, extra=()):
        s = self.new("s")
        self.out(f"sketch {s} on {frame} {{")
        self.out(f"  o = {shape}")
        for e in extra:
            self.out("  " + e)
        self.out("}")
        return s

    def feat(self, stem, call, dist=None, picks=()):
        f = self.new(stem)
        self.out(f"{f} = {call}")
        self.feats.append((f, dist, stem, [vec(p) for p in picks]))
        self.first = self.first or f
        return f

    # picking
    def edges(self, picks):
        e = [f"edges(near: {pt(vec(p['point']))})" for p in picks]
        while len(e) > 24:          # the language takes no longer sum in one line
            parts = [e[i:i + 24] for i in range(0, len(e), 24)]
            e = []
            for q in parts:
                name = self.new("g")
                self.out(f"let {name} = {' + '.join(q)}")
                e.append(name)
        return " + ".join(e)

    def face(self, pick):
        p = vec(pick["point"] if isinstance(pick, dict) else pick)
        return f"{self.owner(p)}.near({pt(p)})"

    def owner(self, p):
        if len(self.feats) == 1:
            return self.feats[0][0]
        size = max(1e-9, max(abs(float(c)) for c in p))
        near = sorted(((abs(d(p)), i) for i, (_, d, _, _) in enumerate(self.feats) if d), key=lambda t: t)
        if near and near[0][0] <= 1e-9 * size + 1e-9:
            return self.feats[near[0][1]][0]
        soft = [(min(length(add(p, q, -1)) for q in ps), f) for f, _, k, ps in self.feats if ps and k in ("fillet", "chamfer")]
        if soft and not self.moved:
            return min(soft)[1]
        if near and self.moved and not soft:
            return self.feats[near[0][1]][0]
        raise Unsupported("the adapter cannot name the feature that a picked face belongs to")

    # shapes
    def turned(self, mode, o, a, prof, dist):
        """A solid of revolution about the axis `a` through `o`; `prof` is in (radius, along)."""
        z = perp(a)
        f = self.frame(o, z, cross(a, z))
        s = self.sketch(f, prof)
        call = {"new": f"revolve({s}, axis: y)", "join": f"revolve({s}, axis: y)",
                "cut": f"cut({s}, axis: y)", "intersect": f"cut({s}, axis: y, outside: true)"}[mode]
        return self.feat("t", call, dist)

    def profile(self, p):
        """(expression, extra sketch lines, polygon points or None)"""
        k = p["kind"]
        if k == "polygon":
            return f"polygon([{', '.join(pt(vec(q)) for q in p['points'])}])", [], [vec(q) for q in p["points"]]
        if k == "circle":
            return f"circle(r: {n(p['r'])}, center: {pt(vec(p['center']))})", [], None
        if k == "halfdisc":
            c, r = vec(p["center"]), D(p["r"])
            a, b = (c[0], c[1] - r), (c[0], c[1] + r)
            return f"path({pt(a)}, arc({pt(b)}, center: {pt(c)}, way: ccw))", [], None
        if k == "offset":
            e, extra, _ = self.profile(p["of"])
            return f"offset({e}, {n(p['d'])})", extra, None
        if k == "constrained":
            e = "polygon([" + ", ".join("[" + ", ".join("~" + n(c) for c in q) + "]" for q in p["points"]) + "])"
            extra = []
            for c in p["constraints"]:
                if c["type"] == "length":
                    extra.append(f"keep length(o.edge[{c['line']}]) == {n(c['value'])}")
                else:
                    i, j = c["lines"]
                    extra.append(f"keep {c['type']}(o.edge[{i}], o.edge[{j}])")
            return e, extra, None
        raise Unsupported("profile " + k)

    # steps
    def build(self):
        for i, st in enumerate(self.recipe):
            m = getattr(self, "do_" + st["op"], None)
            if m is None:
                raise Unsupported("the adapter has no translation of the step " + st["op"])
            if st.get("mode") == "new" and self.feats:
                raise Unsupported("the adapter builds one body")
            if self.halves:
                raise Unsupported("the adapter does nothing to a body after its split")
            before = len(self.feats)
            m(st)
            if st.get("name"):
                self.byname[st["name"]] = [f[0] for f in self.feats[before:]]
        return self

    def do_box(self, s):
        o, w = vec(s["min"]), vec(s["size"])
        shape = f"rect({n(w[0])}, {n(w[1])}, center: {pt((w[0] / 2, w[1] / 2))})"
        lo, hi = [float(c) for c in o], [float(c) for c in add(o, w)]

        def dist(p):
            q = [float(c) for c in p]
            d = [max(a - c, c - b) for a, b, c in zip(lo, hi, q)]
            return min(-e for e in d) if max(d) <= 0 else math.hypot(*[max(e, 0) for e in d])
        x, z = vec((1, 0, 0)), vec((0, 0, 1))
        if s["mode"] in ("new", "join"):
            k = self.sketch(self.frame(o, z, x), shape)
            self.feat("b", f"extrude({k}, {n(w[2])})", dist)
        elif s["mode"] == "cut":
            k = self.sketch(self.frame(add(o, (0, 0, w[2])), z, x), shape)
            self.feat("b", f"cut({k}, depth: {n(w[2])})", dist)
        else:
            a = self.sketch(self.frame(o, z, x), shape)
            b = self.sketch(self.frame(add(o, (0, 0, w[2])), z, x), shape)
            self.feat("b", f"cut(loft: [{a}, {b}], outside: true)", dist)

    def do_cylinder(self, s):
        o, a, r, h = vec(s["base"]), axis(s["axis"]), D(s["r"]), D(s["h"])
        x = perp(a)
        loc = Local(o, x, cross(a, x), a)

        def dist(p):
            q = loc(p)
            return rect_edge(math.hypot(q[0], q[1]), q[2], -1e300, float(r), 0, float(h))
        if s["mode"] == "intersect":
            self.turned("intersect", o, a, f"polygon([[0, 0], [{n(r)}, 0], [{n(r)}, {n(h)}], [0, {n(h)}]])", dist)
        elif s["mode"] == "cut":
            k = self.sketch(self.frame(add(o, a, h), a, x), f"circle(r: {n(r)})")
            self.feat("c", f"cut({k}, depth: {n(h)})", dist)
        else:
            k = self.sketch(self.frame(o, a, x), f"circle(r: {n(r)})")
            self.feat("c", f"extrude({k}, {n(h)})", dist)

    def do_cone(self, s):
        o, a, r0, r1, h = vec(s["base"]), axis(s["axis"]), D(s["r0"]), D(s["r1"]), D(s["h"])
        pts = [(D(0), D(0)), (r0, D(0)), (r1, h), (D(0), h)]
        pts = [p for i, p in enumerate(pts) if p not in pts[:i]]
        x = perp(a)
        loc = Local(o, x, cross(a, x), a)
        wide = [(-float(r0), 0.0), (float(r0), 0.0), (float(r1), float(h)), (-float(r1), float(h))]

        def dist(p):
            q = loc(p)
            return poly_edge(math.hypot(q[0], q[1]), q[2], wide)[0]
        self.turned(s["mode"], o, a, f"polygon([{', '.join(pt(p) for p in pts)}])", dist)

    def do_sphere(self, s):
        o, r = vec(s["center"]), D(s["r"])
        self.turned(s["mode"], o, vec((0, 0, 1)),
                    f"path([0, {n(-r)}], arc([0, {n(r)}], center: [0, 0], way: ccw))",
                    lambda p: abs(length(add(p, o, -1)) - float(r)))

    def do_torus(self, s):
        o, a, R, r = vec(s["center"]), axis(s["axis"]), D(s["R"]), D(s["r"])
        x = perp(a)
        loc = Local(o, x, cross(a, x), a)

        def dist(p):
            q = loc(p)
            return abs(math.hypot(math.hypot(q[0], q[1]) - float(R), q[2]) - float(r))
        self.turned(s["mode"], o, a, f"circle(r: {n(r)}, center: [{n(R)}, 0])", dist)

    def do_extrude(self, s):
        o, x, z = (vec(s["plane"][k]) for k in ("point", "x", "normal"))
        shape, extra, poly = self.profile(s["profile"])
        d1, d2 = D(s["d1"]), D(s["d2"])
        loc = Local(o, x, cross(z, x), z)
        fp = poly and [(float(a), float(b)) for a, b in poly]

        def dist(p):
            q = loc(p)
            lo, hi = -float(d2), float(d1)
            e, inside = poly_edge(q[0], q[1], fp)
            up = max(lo - q[2], q[2] - hi)
            if inside:
                return min(e, -up) if up <= 0 else up
            return e if up <= 0 else math.hypot(e, up)
        dist = dist if fp else None
        more = ""
        if D(s.get("taper") or 0) != 0:
            if d2 != 0 or s["mode"] not in ("new", "join"):
                raise Unsupported("a tapered extrusion against its plane's normal, or a tapered cut")
            more = f", draft: atan({n(-D(s['taper']))})"
        if s["mode"] in ("new", "join"):
            k = self.sketch(self.frame(add(o, z, -d2), z, x), shape, extra)
            self.feat("e", f"extrude({k}, {n(d1 + d2)}{more})", dist)
        elif s["mode"] == "cut":
            k = self.sketch(self.frame(add(o, z, d1), z, x), shape, extra)
            self.feat("e", f"cut({k}, depth: {n(d1 + d2)})", dist)
        else:
            a = self.sketch(self.frame(add(o, z, -d2), z, x), shape, extra)
            b = self.sketch(self.frame(add(o, z, d1), z, x), shape, extra)
            self.feat("e", f"cut(loft: [{a}, {b}], outside: true)", dist)

    def do_revolve(self, s):
        # The language turns a sketch about -y of its frame, so the frame's y is the axis reversed.
        o, x, z = (vec(s["plane"][k]) for k in ("point", "x", "normal"))
        y = cross(z, x)
        ao, ad = vec(s["axis"]["point"]), vec(s["axis"]["dir"])
        fy = tuple(-c for c in ad)
        fz = z
        fx = cross(fy, fz)

        def to(q):
            w = add(add(add(o, x, q[0]), y, q[1]), ao, -1)
            return (dot(w, fx), dot(w, fy))
        p = s["profile"]
        if p["kind"] == "polygon":
            q = [to(vec(c)) for c in p["points"]]
            shape = f"polygon([{', '.join(pt(c) for c in q)}])"
        elif p["kind"] == "circle":
            shape = f"circle(r: {n(p['r'])}, center: {pt(to(vec(p['center'])))})"
        elif p["kind"] == "halfdisc":
            c, r = vec(p["center"]), D(p["r"])
            a, b, m = to((c[0], c[1] - r)), to((c[0], c[1] + r)), to((c[0] + r, c[1]))
            shape = f"path({pt(a)}, arc({pt(b)}, through: {pt(m)}))"
        else:
            raise Unsupported("a revolved profile of kind " + p["kind"])
        k = self.sketch(self.frame(ao, fz, fx), shape)
        turn = "" if D(s["angle"]) == 360 else f", angle: {n(s['angle'])} deg"
        if turn and s["mode"] in ("cut", "intersect"):
            raise Unsupported("a revolved cut of part of a turn")
        self.feat("r", {"new": f"revolve({k}, axis: y{turn})", "join": f"revolve({k}, axis: y{turn})",
                        "cut": f"cut({k}, axis: y)", "intersect": f"cut({k}, axis: y, outside: true)"}[s["mode"]])

    def run(self, s, plane, pts, bend, sec):
        """A tube or a sweep along a polyline whose corners are bent to one radius."""
        o, x, z = (vec(plane[k]) for k in ("point", "x", "normal"))
        y = cross(z, x)
        world = [add(add(o, x, p[0]), y, p[1]) for p in pts]
        along = "[" + ", ".join(pt(p) for p in world) + "]"
        b = f", bend: {n(bend)}" if bend is not None else ""
        cut = {"new": "", "join": "", "cut": "cut"}.get(s["mode"])
        if cut is None:
            raise Unsupported("an intersection with a sweep")
        if sec["kind"] in ("disc", "ring"):
            wall = f", wall: {n(sec['t'])}" if sec["kind"] == "ring" else ""
            if cut and wall:
                raise Unsupported("a cut by a tube")
            self.feat("w", f"{cut or 'tube'}(along: {along}, d: {n(2 * D(sec['r']))}{wall}{b})")
            return
        if cut:
            raise Unsupported("a cut by a swept outline")
        t = add(world[1], world[0], -1)
        side = cross(z, t)
        k = self.sketch(self.frame(world[0], t, side), f"rect({n(sec['w'])}, {n(sec['h'])})")
        self.feat("w", f"sweep({k}, along: {along}{b})")

    def do_sweep(self, s):
        path, pts, bend = s["path"], [], None
        here = vec(path["start"])
        pts.append(here)
        segs = path["segments"]
        for i, g in enumerate(segs):
            to = vec(g["to"])
            if g["kind"] == "bezier":
                raise Unsupported("a path with a Bezier curve")
            if g["kind"] == "arc":
                if i == 0 or i == len(segs) - 1 or segs[i - 1]["kind"] != "line" or segs[i + 1]["kind"] != "line":
                    raise Unsupported("a path whose arcs do not each lie between two lines")
                c = vec(g["center"])
                m = add(add(here, to), c, -2)          # from the centre toward the corner
                l2 = dot(m, m)
                r2 = dot(add(here, c, -1), add(here, c, -1))
                if l2 == 0:
                    raise Unsupported("a path with a half turn")
                a, b2 = add(here, c, -1), add(to, c, -1)
                turn = a[0] * b2[1] - a[1] * b2[0]
                if (turn > 0) != (g["turn"] == "left"):
                    raise Unsupported("a path with an arc of more than half a turn")
                corner = add(c, m, 2 * r2 / l2)
                r = r2.sqrt()
                if bend is not None and abs(bend - r) > D("1e-20"):
                    raise Unsupported("a path with bends of different radii")
                bend = r
                pts.append(corner)
            elif i == len(segs) - 1 or segs[i + 1]["kind"] == "line":
                pts.append(to)
            here = to
        self.run(s, path["plane"], pts, bend, s["section"])

    def do_pipe(self, s):
        self.run(s, s["plane"], [vec(p) for p in s["points"]], D(s["bend_radius"]), s["section"])

    def do_loft(self, s):
        if s["mode"] == "intersect":
            raise Unsupported("an intersection with a loft")
        secs = []
        for c in s["sections"]:
            if "apex" in c:
                secs.append(("tip", pt(vec(c["apex"]["point"]))))
            else:
                p = c["plane"]
                e, extra, _ = self.profile(c["profile"])
                secs.append(("s", self.sketch(self.frame(vec(p["point"]), vec(p["normal"]), vec(p["x"])), e, extra)))
        for a, b in zip(secs, secs[1:]):
            if a[0] == "s" and b[0] == "s":
                e = f"[{a[1]}, {b[1]}]"
            elif a[0] == "s":
                e = f"[{a[1]}], to: {b[1]}"
            else:
                e = f"[{b[1]}], from: {a[1]}"
            self.feat("l", f"cut(loft: {e})" if s["mode"] == "cut" else f"loft({e})")

    def do_helix_sweep(self, s):
        if s["mode"] not in ("new", "join"):
            raise Unsupported("a cut along a helix")
        p = s["plane"]
        e, extra, _ = self.profile(s["profile"])
        k = self.sketch(self.frame(vec(p["point"]), vec(p["normal"]), vec(p["x"])), e, extra)
        a = self.frame(vec(s["axis"]["point"]), vec(s["axis"]["dir"]), vec(p["x"]))
        self.feat("x", f"sweep({k}, along: helix(pitch: {n(s['pitch'])}, turns: {n(s['turns'])}, about: {a}))")

    def do_fillet(self, s):
        self.feat("fillet", f"fillet({self.edges(s['edges'])}, {n(s['r'])})", picks=[e["point"] for e in s["edges"]])

    def do_chamfer(self, s):
        size = n(s["d1"])
        if s.get("d1_face"):
            size = f"[{n(s['d1'])}, {n(s['d2'])}], along: {self.face(s['d1_face'])}"
        self.feat("chamfer", f"chamfer({self.edges(s['edges'])}, {size})", picks=[e["point"] for e in s["edges"]])

    def do_chamfer_angle(self, s):
        self.feat("chamfer", f"chamfer({self.edges(s['edges'])}, {n(s['d'])}, angle: atan({n(s['tan'])}), "
                             f"along: {self.face(s['d_face'])})", picks=[e["point"] for e in s["edges"]])

    def do_fillet_variable(self, s):
        # every item's pick is the middle of its edge, so the far end is as far again
        a, m = vec(s["start"]["point"]), vec(s["edge"]["point"])
        b = add(add(m, m), a, -1)
        self.feat("fillet", f"fillet({self.edges([s['edge']])}, [{n(s['r0'])}, {n(s['r1'])}], at: [{pt(a)}, {pt(b)}])",
                  picks=[s["edge"]["point"]])

    def do_full_round(self, s):
        a, b = (self.face(f) for f in s["sides"])
        self.feat("fillet", f"fillet(between: [{a}, {b}], full: {self.face(s['middle'])})", picks=[s["middle"]["point"]])

    def do_shell(self, s):
        o = f"open: {' + '.join(self.face(f) for f in s['open'])}, " if s["open"] else ""
        self.feat("h", f"shell({o}wall: {n(s['t'])})")

    def do_offset_face(self, s):
        self.feat("o", f"offset({self.face(s['face'])}, by: {n(s['d'])})")
        self.moved = True

    def do_draft(self, s):
        f = self.frame(vec(s["neutral"]["point"]), vec(s["neutral"]["normal"]), perp(vec(s["neutral"]["normal"])))
        self.feat("d", f"draft({' + '.join(self.face(p) for p in s['faces'])}, angle: atan({n(s['slope'])}), from: {f})")
        self.moved = True

    def do_move_face(self, s):
        self.feat("m", f"move({' + '.join(self.face(f) for f in s['faces'])}, by: {pt(vec(s['by']))})")
        self.moved = True

    def do_delete_face(self, s):
        self.feat("z", f"delete({' + '.join(self.face(f) for f in s['faces'])})")

    def do_hole(self, s):
        # On a frame at the point rather than on the picked face: a hole's `at:` on a face takes no
        # coordinate past 100000 mm, which items placed far from the origin have.
        z = tuple(-c for c in vec(s["dir"]))
        f = self.frame(vec(s["at"]["point"]), z, perp(z))
        a = [f"hole({f}", "at: [0, 0]", f"d: {n(s['d'])}"]
        if s.get("depth") is not None:
            a.append(f"depth: {n(s['depth'])}")
        if s.get("tip") == "cone":
            a.append("point: 90 deg")
        if s["kind"] == "counterbore":
            a += [f"counterbore_d: {n(s['cb_d'])}", f"counterbore_depth: {n(s['cb_depth'])}"]
        if s["kind"] == "countersink":
            a.append(f"countersink_d: {n(s['cs_d'])}")
        self.feat("j", ", ".join(a) + ")")

    def copied(self, name, maps, namer):
        """The distance functions of a feature's copies; each map takes a point back to the original."""
        for f, d, k, ps in [t for t in self.feats if t[0] == name]:
            if d:
                for i, m in enumerate(maps):
                    self.feats.append((namer(i, f), lambda p, d=d, m=m: d(m(p)), k, []))

    def do_pattern_linear(self, s):
        fs = self.byname[s["feature"]]
        src, v = " + ".join(fs), vec(s["dir"])
        c, q = int(s["count"]), D(s["pitch"])
        a = self.feat("p", f"repeat({src}, count: {c}, by: {pt(tuple(q * e for e in v))})")
        for f in fs:
            self.copied(f, [lambda p, i=i: add(p, v, -q * i) for i in range(1, c)], lambda i, f: f"{a}[{i}].{f}")
        if s.get("dir2"):
            w = tuple(D(s["pitch2"]) * e for e in vec(s["dir2"]))
            self.feat("p", f"repeat({src} + {a}, count: {int(s['count2'])}, by: {pt(w)})")

    def do_pattern_circular(self, s):
        fs = self.byname[s["feature"]]
        o, a = vec(s["axis"]["point"]), vec(s["axis"]["dir"])
        c = int(s["count"])
        about = "z" if o == (0, 0, 0) and a == (0, 0, 1) else self.frame(o, a, perp(a))
        r = self.feat("p", f"spin({' + '.join(fs)}, count: {c}, about: {about})")
        x = perp(a)
        y = cross(a, x)
        loc = Local(o, x, y, a)

        def back(i):
            t = -2 * math.pi * i / c

            def m(p):
                q = loc(p)
                u, v = q[0] * math.cos(t) - q[1] * math.sin(t), q[0] * math.sin(t) + q[1] * math.cos(t)
                w = o
                for e, ax in ((u, x), (v, y), (q[2], a)):
                    w = add(w, ax, D(e) / D(length(ax)))
                return w
            return m
        for f in fs:
            self.copied(f, [back(i) for i in range(1, c)], lambda i, f: f"{r}[{i}].{f}")

    def do_mirror(self, s):
        if not s["join"]:
            raise Unsupported("the adapter builds one body")
        o, z = vec(s["plane"]["point"]), vec(s["plane"]["normal"])
        plain = {(1, 0, 0): "yz", (0, 1, 0): "xz", (0, 0, 1): "xy"}.get(tuple(z))
        if not plain:
            raise Unsupported("a mirror plane that is not square to an axis")
        at = dot(o, z) * (-1 if plain == "xz" else 1)
        fs = [f[0] for f in self.feats if "." not in f[0]]
        if len(fs) > 1:
            # `mirror` copies features, and not every feature can be copied; the step is a
            # mirror of the body, so the body goes in as one feature.
            self.stage += 1
            self.files[f"stage{self.stage}.part.txt"] = self.text()
            self.restart(f"import(\"stage{self.stage}.part\")")
            fs = [self.first]
        m = self.feat("q", f"mirror({' + '.join(fs)}, across: {plain}({n(at)}))")
        for f in fs:
            self.copied(f, [lambda p: add(p, z, 2 * dot(add(o, p, -1), z))], lambda i, f: f"{m}.{f}")

    def do_split(self, s):
        f = self.frame(vec(s["plane"]["point"]), vec(s["plane"]["normal"]), perp(vec(s["plane"]["normal"])))
        self.lines.insert(0, "  param half: count = 0 in 0..1")
        self.feat("v", f"split(by: {f}, half: half)")
        self.halves = True

    def text(self, title="Item"):
        return ("partdown 2\npart \"" + title + "\" {\n  material \"Test\" (density: 1000 kg/m3)\n" + "\n".join(self.lines)
                + "\n  frame base = place(origin: [0, 0, 0], z: [0, 0, 1], x: [1, 0, 0])\n}\n")

    def restart(self, call):
        """Go on in a new part that imports the one so far."""
        self.lines, self.feats, self.byname, self.first = [], [], {}, None
        self.moved = False
        self.feat("imp", call)

    def do_scale(self, s):
        if len(s["bodies"]) != 1:
            raise Unsupported("the adapter builds one body")
        o = vec(s["about"]["point"])
        self.stage += 1
        self.files[f"stage{self.stage}.part.txt"] = self.text()
        self.restart(f"import(\"stage{self.stage}.part\", origin: {pt(o)}, scale: [{', '.join(n(f) for f in s['factors'])}])")
        if o != (0, 0, 0):
            self.stage += 1
            self.files[f"stage{self.stage}.part.txt"] = self.text()
            self.restart(f"import(\"stage{self.stage}.part\", origin: {pt(tuple(-c for c in o))})")


FATAL = re.compile(r"^ERROR ")
FIGURE = re.compile(r'The check "(volume) \*.*?It is (-?[0-9.]+(?:e[+-]?\d+)?)')
CHECKS = [("volume", "mm3")]


def command(cad, args):
    try:
        p = subprocess.run([cad] + args, capture_output=True, text=True, timeout=LIMIT)
    except subprocess.TimeoutExpired:
        return None, ["timeout"]
    return p.returncode, (p.stdout + p.stderr).splitlines()


def measure(cad, folder, step):
    """Build the design in `folder` and read what the command says of it."""
    args = [folder, "--step", step]
    for what, unit in CHECKS:
        # Always false, so that the command prints the figure, and far more digits than it shows alone.
        args += ["--check", f"{what} * {UP} <= -1000000000000000000000000000000 {unit}".rstrip()]
    code, lines = command(cad, args)
    if code is None:
        return {"status": "timeout", "message": f"no answer in {LIMIT} s"}
    got, bad = {}, []
    for l in lines:
        if not FATAL.match(l):
            continue
        m = FIGURE.search(l)
        if m:
            got[m.group(1)] = float(m.group(2)) / UP
        elif 'The check "' not in l:
            bad.append(l[6:])
    if any("kernel crashed" in b for b in bad):
        return {"status": "crash", "message": " | ".join(bad)[:600]}
    if bad:
        late = any(re.search(r"took too long|out of time|timed out|more than \d+ seconds", b) for b in bad)
        return {"status": "timeout" if late else "refused", "message": " | ".join(bad)[:600]}
    solids = 0
    if os.path.exists(step):
        with open(step, encoding="utf-8", errors="replace") as f:
            solids = len(re.findall(r"=\s*(?:MANIFOLD_SOLID_BREP|BREP_WITH_VOIDS)\(", f.read()))
    fault = [l for l in lines if "Fault found" in l]
    notes = [l for l in lines if re.match(r"(WARNING|NOTE) (main|item|stage)", l)]
    if not got and not solids:
        text = " | ".join(l for l in lines if not l.startswith("Names and words"))[-600:]
        return {"status": "crash" if code not in (0, 1) else "refused", "message": text or f"exit code {code}"}
    r = {"status": "built", "bodies": solids, "valid": not fault}
    if "volume" not in got:
        r.update(status="unmeasured", message=" | ".join(lines)[-600:])
        r.pop("valid")
        return r
    r["volume"] = got["volume"]
    if notes:
        r["message"] = " | ".join(notes)[:600]
    return r


def area(step):
    """The surface area of the exported solids by Open CASCADE (`pip install cadquery-ocp`), or
    None without it. In a process of its own: its STEP reader does not work on several threads."""
    p = subprocess.run([sys.executable, os.path.abspath(__file__), "--area", step], capture_output=True, text=True)
    return float(p.stdout) if p.returncode == 0 and p.stdout.strip() else None


def print_area(step):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.STEPControl import STEPControl_Reader
    reader, g = STEPControl_Reader(), GProp_GProps()
    reader.ReadFile(step)
    reader.TransferRoots()
    BRepGProp.SurfaceProperties_s(reader.OneShape(), g, 1e-9)
    print(repr(g.Mass()))


def write(folder, part, move):
    os.makedirs(folder, exist_ok=True)
    for name, text in part.files.items():
        with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
            f.write(text)
    if not move and not part.halves:
        with open(os.path.join(folder, "main.part.txt"), "w", encoding="utf-8") as f:
            f.write(part.text())
        return
    with open(os.path.join(folder, "item.part.txt"), "w", encoding="utf-8") as f:
        f.write(part.text())
    o, z, x = vec((0, 0, 0)), vec((0, 0, 1)), vec((1, 0, 0))
    if move:
        R, o = move["rotation"], vec(move["translation"])
        x, z = vec([r[0] for r in R]), vec([r[2] for r in R])
    a = ["partdown 2", "assembly \"Item\" {"]
    for i in range(2 if part.halves else 1):
        a.append(f"  use b{i} = part(\"item.part\"{f', half: {i}' if part.halves else ''})")
    a.append(f"  frame spot = place(origin: {pt(o)}, z: {pt(z)}, x: {pt(x)})")
    for i in range(2 if part.halves else 1):
        a.append(f"  joint j{i} = fixed(spot, b{i}.base, same_way: true)")
    with open(os.path.join(folder, "main.asm.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(a + ["}", ""]))


def edited(build):
    """The recipe with its edits made in the earlier steps."""
    done = []
    for s in build:
        if s["op"] == "edit":
            done = [dict(t, **s["set"]) if t.get("name") == s["step"] else t for t in done]
        else:
            done.append(s)
    return done


def translate(build):
    """[(part, move)] for each stretch between STEP round trips."""
    if any(s["op"] == "edit" for s in build):
        plain = [s for s in build if s["op"] != "edit"]
        cut = next(i for i, s in enumerate(build) if s["op"] == "edit")
        if any(s["op"] not in ("edit", "move") for s in build[cut:]) or any(s["op"] == "roundtrip" for s in plain):
            raise Unsupported("steps after an edit")
        if any(k in s for s in plain for k in ("edge", "edges", "face", "faces", "open", "at", "middle")):
            # The adapter picks by points, which stay where they were when a size changes. The
            # language can also pick by name, which follows; the points would test the adapter.
            raise Unsupported("an edit under picked edges or faces")
        part = Part([s for s in edited(build) if s["op"] != "move"]).build()
        return [(part, next((s for s in plain if s["op"] == "move"), None))]
    runs, cur = [], []
    for s in build:
        if s["op"] == "roundtrip":
            if s["format"] != "step" or s.get("unit", "mm") != "mm":
                raise Unsupported("the command exports STEP in mm only")
            runs.append(cur)
            cur = []
        else:
            cur.append(s)
    runs.append(cur)
    out = []
    for i, r in enumerate(runs):
        move = None
        if r and r[-1]["op"] == "move":
            move, r = r[-1], r[:-1]
        p = Part(r)
        if i:
            p.restart("import(\"back.step\")")
        out.append((p.build(), move))
    return out


def observe(cad, version, item):
    base = {"id": item["id"], "adapter": "3dbuilds", "version": version}
    t0 = time.time()
    try:
        runs = translate(item["build"])
    except Unsupported as e:
        return {**base, "status": "unsupported", "message": str(e)}
    with tempfile.TemporaryDirectory() as tmp:
        step = None
        for i, (part, move) in enumerate(runs):
            folder = os.path.join(tmp, f"r{i}", "project")
            write(folder, part, move)
            if step:
                os.replace(step, os.path.join(folder, "back.step.txt"))
            step = os.path.join(tmp, f"out{i}.step")
            r = measure(cad, folder, step)
            if r["status"] != "built" or not os.path.exists(step):
                break
        surface = area(step) if r["status"] == "built" and os.path.exists(step) else None
        if surface:
            r["area"] = surface
    return {**base, **r, "seconds": round(time.time() - t0, 3)}


def main():
    if sys.argv[1:2] == ["--area"]:
        return print_area(sys.argv[2])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cad", required=True, help="a script that runs the artifact type's cli.mjs")
    ap.add_argument("--version", required=True, help="the kernel's name in the header of its STEP files")
    ap.add_argument("--out")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--set", help="only the items of this set (core)")
    ap.add_argument("--show", help="print one item's design files, and run nothing")
    _run.add_arguments(ap)
    o = ap.parse_args()
    with open(os.path.join(_run.ROOT, "corpus", "items.jsonl"), encoding="utf-8") as f:
        # The recipe and nothing else: the answers never reach the translation.
        items = [{k: d.get(k) for k in ("id", "build", "set")} for d in map(json.loads, f)]
    order = [i["id"] for i in items]
    if o.show:
        for part, move in translate(next(i for i in items if i["id"] == o.show)["build"]):
            for name, text in part.files.items():
                print("//", name)
                print(text)
            print(part.text(), move or "")
        return
    if o.set:
        items = [i for i in items if i["set"] == o.set]
    items = _run.select(items, o)
    out = o.out or os.path.join(_run.ROOT, "results", f"3dbuilds-{o.version}.jsonl")
    rows, new = _run.run(items, order, out, lambda it: observe(o.cad, o.version, it), o)
    print(f"{new} observed, {len(rows)} in {out}")


if __name__ == "__main__":
    main()
