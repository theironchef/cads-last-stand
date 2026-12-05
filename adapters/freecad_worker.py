"""Build one recipe inside freecadcmd and write down what happened.

Started by adapters/freecad.py with two environment variables: OC_BUILD, a JSON file that
holds only the item's id and build recipe, and OC_OUT, where the observation goes. This
file sees no expected value. It uses FreeCAD's public Python API (the Part module, and
PartDesign's Draft feature) the way a user of the Part workbench would.

Where the Part workbench has no command for a step:
  pattern_linear, pattern_circular   the feature's own boolean is repeated with moved
                                     copies of its tool
  split                              the body is intersected with each half-space
  shell with no face removed         the body less its inward offset
  offset_face                        unsupported
"""
import json
import math
import os
import time
import traceback

import FreeCAD as App
import Part

V = App.Vector
AXES = {"+x": V(1, 0, 0), "+y": V(0, 1, 0), "+z": V(0, 0, 1)}


class Unsupported(Exception):
    pass


class Refused(Exception):
    pass


def F(x):
    return float(x)


def P(p):
    return V(*[float(c) for c in p])


def dist(shape, pt):
    return shape.distToShape(Part.Vertex(pt))[0]


def tol_of(pick):
    return max(1e-9, float(pick["margin"]) / 4)


def edges_at(shape, pick):
    pt, tol = P(pick["point"]), tol_of(pick)
    found = [e for e in shape.Edges if dist(e, pt) < tol]
    if not found:
        raise Refused("no edge at the picked point")
    return found


def face_at(shape, pick):
    pt = P(pick["point"])
    best = min(shape.Faces, key=lambda f: dist(f, pt))
    if dist(best, pt) > tol_of(pick):
        raise Refused("no face at the picked point")
    return best


def plane_face(shape, plane):
    """The flat face that lies in the given plane."""
    pt, n = P(plane["point"]), P(plane["normal"])
    n.normalize()
    size = max(shape.BoundBox.DiagonalLength, 1e-9)
    for f in shape.Faces:
        if f.Surface.TypeId != "Part::GeomPlane":
            continue
        fn = f.normalAt(0, 0)
        if abs(abs(fn.dot(n)) - 1) < 1e-9 and abs((f.CenterOfMass - pt).dot(n)) < 1e-9 * size:
            return f
    raise Refused("no face in the neutral plane")


def checked(shape, what):
    if shape is None or shape.isNull():
        raise Refused("%s returned no shape" % what)
    return shape


def tool_of(st):
    op = st["op"]
    if op == "box":
        s = [F(x) for x in st["size"]]
        return Part.makeBox(s[0], s[1], s[2], P(st["min"]))
    if op == "cylinder":
        return Part.makeCylinder(F(st["r"]), F(st["h"]), P(st["base"]),
                                 AXES[st["axis"]] if isinstance(st["axis"], str) else P(st["axis"]))
    if op == "cone":
        return Part.makeCone(F(st["r0"]), F(st["r1"]), F(st["h"]), P(st["base"]), AXES[st["axis"]])
    if op == "sphere":
        return Part.makeSphere(F(st["r"]), P(st["center"]))
    if op == "torus":
        return Part.makeTorus(F(st["R"]), F(st["r"]), P(st["center"]), AXES[st["axis"]])
    return None


def combine(bodies, mode, target, tool):
    if mode == "join":
        bodies[target] = checked(bodies[target].fuse(tool), "the union")
    elif mode == "cut":
        bodies[target] = checked(bodies[target].cut(tool), "the cut")
    elif mode == "intersect":
        bodies[target] = checked(bodies[target].common(tool), "the intersection")
    else:
        raise Unsupported("mode %r" % mode)


def chamfer(shape, st):
    edges = [e for pk in st["edges"] for e in edges_at(shape, pk)]
    d1, d2 = F(st["d1"]), F(st["d2"])
    if d1 == d2 or "d1_face" not in st:
        return checked(shape.makeChamfer(d1, edges), "the chamfer")
    # Part's chamfer takes two distances and no face. Build it both ways and keep the one
    # whose new edge on the d1 face is d1 from the picked edge.
    pe, pf = P(st["edges"][0]["point"]), P(st["d1_face"]["point"])
    t = edges[0].tangentAt(edges[0].FirstParameter)
    u = pf - pe
    u = u - t * u.dot(t)
    u.normalize()
    want = pe + u * d1
    last = None
    for a, b in ((d1, d2), (d2, d1)):
        try:
            s = checked(shape.makeChamfer(a, b, edges), "the chamfer")
        except Exception as e:  # noqa: PERF203
            last = e
            continue
        if any(dist(e, want) < max(1e-9, d1 * 1e-6) for e in s.Edges):
            return s
    raise Refused("the chamfer did not put d1 on the picked face: %s" % last)


def shell(shape, st):
    t = F(st["t"])
    if t <= 0:
        raise Refused("a wall thickness of %r" % t)
    if st["open"]:
        return checked(shape.makeThickness([face_at(shape, pk) for pk in st["open"]], -t, 1e-6), "the shell")
    last = None
    for join in (0, 2):
        try:
            inner = shape.makeOffsetShape(-t, 1e-6, join=join)
            if inner.isNull() or not inner.Solids:
                raise Refused("the inward offset is empty")
            return checked(shape.cut(inner), "the shell")
        except Exception as e:  # noqa: PERF203
            last = e
    raise Refused(str(last))


def draft(shape, st):
    def index(f):
        return next(i for i, g in enumerate(shape.Faces) if g.isSame(f)) + 1

    sides = ["Face%d" % index(face_at(shape, pk)) for pk in st["faces"]]
    neutral = "Face%d" % index(plane_face(shape, st["neutral"]))
    angle = math.degrees(math.atan(F(st["slope"])))
    v0 = shape.Volume
    doc = App.newDocument("draft")
    try:
        base = doc.addObject("Part::Feature", "Base")
        base.Shape = shape
        body = doc.addObject("PartDesign::Body", "Body")
        body.BaseFeature = base
        d = body.newObject("PartDesign::Draft", "Draft")
        d.Base = (base, sides)
        d.NeutralPlane = (base, [neutral])
        d.Angle = angle
        status = ""
        for rev in (False, True):
            d.Reversed = rev
            doc.recompute()
            status = d.getStatusString()
            if not d.isValid() or d.Shape.isNull():
                continue
            s = d.Shape.copy()
            if s.Volume < v0:           # the recipe leans the faces inward
                return s
        raise Refused("the draft did not build leaning inward: %s" % status)
    finally:
        App.closeDocument(doc.Name)


def split(shape, plane):
    n = P(plane["normal"])
    n.normalize()
    bb = shape.BoundBox
    size = 4 * bb.DiagonalLength + 1
    half = Part.makeBox(2 * size, 2 * size, size, V(-size, -size, 0))
    sols = []
    for sign in (1, -1):
        h = half.copy()
        h.Placement = App.Placement(P(plane["point"]), App.Rotation(V(0, 0, 1), n * sign))
        sols += shape.common(h).Solids
    if len(sols) < 2:
        raise Refused("the plane does not split the body")
    return Part.makeCompound(sols)


def run(build):
    bodies, feats, stages = {}, {}, []

    def total():
        return sum(s.Volume for b in bodies.values() for s in b.Solids)

    for st in build:
        op = st["op"]
        tool = tool_of(st)
        if tool is not None:
            if not tool.isValid() or tool.Volume <= 0:
                raise Refused("the %s is not a solid" % op)
            feats[st["name"]] = (st.get("mode"), st.get("target"), tool)
            if st["mode"] == "new":
                bodies[st["name"]] = tool
            else:
                combine(bodies, st["mode"], st["target"], tool)
        elif op == "fillet":
            r = F(st["r"])
            if r <= 0:
                raise Refused("a round of radius %r" % r)
            b = bodies[st["body"]]
            bodies[st["body"]] = checked(b.makeFillet(r, [e for pk in st["edges"] for e in edges_at(b, pk)]), "the round")
        elif op == "chamfer":
            if F(st["d1"]) <= 0 or F(st["d2"]) <= 0:
                raise Refused("a chamfer of size 0")
            bodies[st["body"]] = chamfer(bodies[st["body"]], st)
        elif op == "shell":
            bodies[st["body"]] = shell(bodies[st["body"]], st)
        elif op == "draft":
            bodies[st["body"]] = draft(bodies[st["body"]], st)
        elif op in ("pattern_linear", "pattern_circular"):
            mode, target, tool = feats[st["feature"]]
            for k in range(1, int(st["count"])):
                t = tool.copy()
                if op == "pattern_linear":
                    d = P(st["dir"])
                    d.normalize()
                    t.translate(d * (F(st["pitch"]) * k))
                else:
                    t.rotate(P(st["axis"]["point"]), P(st["axis"]["dir"]), 360.0 * k / int(st["count"]))
                combine(bodies, mode, target, t)
        elif op == "mirror":
            b = bodies[st["body"]]
            m = b.mirror(P(st["plane"]["point"]), P(st["plane"]["normal"]))
            if st["join"]:
                bodies[st["body"]] = checked(b.fuse(m), "the union")
            else:
                bodies[st["body"] + "_mirror"] = m
        elif op == "split":
            bodies[st["body"]] = split(bodies[st["body"]], st["plane"])
        elif op == "move":
            r, t = st["rotation"], [F(x) for x in st["translation"]]
            m = App.Matrix(F(r[0][0]), F(r[0][1]), F(r[0][2]), t[0],
                           F(r[1][0]), F(r[1][1]), F(r[1][2]), t[1],
                           F(r[2][0]), F(r[2][1]), F(r[2][2]), t[2], 0, 0, 0, 1)
            for k in list(bodies):
                s = bodies[k].copy()
                s.transformShape(m)
                bodies[k] = s
        else:
            raise Unsupported("no Part command for %r" % op)
        stages.append(total())
    return bodies, stages


def observe(build):
    bodies, stages = run(build)
    sols = [s for b in bodies.values() for s in b.Solids]
    obs = {"status": "built", "bodies": len(sols), "stage_volumes": stages}
    if not sols:
        obs.update(volume=0.0, valid=True)
        return obs
    vol = sum(s.Volume for s in sols)
    obs["volume"] = vol
    obs["area"] = sum(s.Area for s in sols)
    if vol > 0:
        obs["centroid"] = [sum(s.Volume * s.CenterOfMass[i] for s in sols) / vol for i in range(3)]
    bbs = [s.BoundBox for s in sols]
    obs["bbox"] = {"min": [min(b.XMin for b in bbs), min(b.YMin for b in bbs), min(b.ZMin for b in bbs)],
                   "max": [max(b.XMax for b in bbs), max(b.YMax for b in bbs), max(b.ZMax for b in bbs)]}
    obs["valid"] = bool(all(b.isValid() for b in bodies.values())
                        and all(s.isValid() and all(sh.isClosed() for sh in s.Shells) for s in sols))
    if os.environ.get("OC_MESH"):
        write_mesh(sols, obs, os.environ["OC_MESH"])
    return obs


def write_mesh(sols, obs, path):
    """The program's own triangulation of every body, as an OBJ file for the adapter to
    measure. The chord is 1e-5 of the body's size: fine enough to tell a wrong body from
    a wrong volume report."""
    size = max(obs["bbox"]["max"][i] - obs["bbox"]["min"][i] for i in range(3))
    chord = max(size * 1e-5, 1e-9)
    try:
        lines, base = [], 1
        for s in sols:
            pts, tris = s.tessellate(chord)
            lines.extend("v %r %r %r" % (p.x, p.y, p.z) for p in pts)
            lines.extend("f %d %d %d" % (a + base, b + base, c + base) for a, b, c in tris)
            base += len(pts)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        obs["mesh_chord"] = chord
    except Exception as e:  # no mesh is an observation too
        obs["mesh_error"] = ("%s: %s" % (type(e).__name__, e))[:200]


def main():
    with open(os.environ["OC_BUILD"], encoding="utf-8") as f:
        job = json.load(f)
    t0 = time.perf_counter()
    try:
        obs = observe(job["build"])
    except Unsupported as e:
        obs = {"status": "unsupported", "message": str(e)}
    except Refused as e:
        obs = {"status": "refused", "message": str(e)}
    except Exception as e:  # an error FreeCAD or its kernel raised: a refusal in its own words
        obs = {"status": "refused", "message": ("%s: %s" % (type(e).__name__, e))[:400]}
        if isinstance(e, (KeyError, AttributeError, TypeError, NameError, IndexError)):
            obs = {"status": "crash", "message": traceback.format_exc()[-400:]}
    obs["id"] = job["id"]
    obs["seconds"] = round(time.perf_counter() - t0, 3)
    with open(os.environ["OC_OUT"], "w", encoding="utf-8") as f:
        json.dump(obs, f)


main()
