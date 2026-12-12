"""Build corpus recipes in SOLIDWORKS and write down what happened.

Started by adapters/solidworks.py with a Python that has pywin32. It reads one JSON object per
line on its standard input and answers each with one line on its standard output. An item
carries the item's id and build recipe and nothing else (adapters/README.md). Every item is
built in a new part document, which is closed without saving.

The recipe is turned into the commands a SOLIDWORKS user would use, through the COM API:
  box, cylinder                  a sketch on a plane (a principal plane or a plane offset from
                                 one; for an oblique axis, a plane normal to a 3D sketch line)
                                 and Extruded Boss/Base or Extruded Cut
  cone, sphere, torus            a sketched profile and a centerline, Revolved Boss/Base or
                                 Revolved Cut
  join, cut                      Merge result, or the cut, with Feature Scope set to the target
  intersect                      the shape as a body of its own, then Combine (Common) with the
                                 target
  fillet, chamfer, shell, draft  Fillet (constant radius, tangent propagation off), Chamfer
                                 (distance-distance; Flip direction when d1 is not on the d1
                                 face), Shell, Draft (neutral plane)
  offset_face, move_face         Move Face (Offset, Translate)
  delete_face                    Delete Face (Delete and Patch)
  hole                           Hole Wizard (Hole, Counterbore, Countersink; flat bottom or a
                                 90 degree drill angle), placed where its face is picked
  pattern_linear, _circular      Linear Pattern, Circular Pattern of the feature
  mirror, split, scale           Mirror (bodies), Split, Scale (about the origin, or about a
                                 coordinate system at the point)
  vertex_chamfer                 Chamfer (vertex)
  extrude, revolve, sweep, loft  Extruded and Revolved Boss/Cut, Swept Boss/Base (the section
                                 on a plane normal to the path at its start), Lofted Boss/Base
                                 (each profile picked at its first point)
  move                           Move/Copy Body: one rotation about the origin, then one
                                 translation (one feature cannot hold both)
  roundtrip                      Save As STEP, close, open the STEP file
  measure                        Mass Properties (inertia); the volume of the intersection of
                                 temporary copies of the two bodies (interference);
                                 IModelDoc2.ClosestDistance between them, or 0 when that
                                 intersection has volume (clearance)
Edges, faces and vertices are picked by the nearest entity within a quarter of the pick's
margin; for an edge, with any other no more than 0.0001 farther (the pieces of an edge split at
the point). Volumes, areas and centres of mass are SOLIDWORKS' Mass Properties at its higher
accuracy level, the box comes from IBody2.GetExtremePoint and `valid` from IBody2.Check3.
"""
import json
import math
import os
import re
import shutil
import sys
import tempfile
import time
import traceback
import types

import pythoncom
import pywintypes
import win32com.client
import win32com.client.dynamic
from win32com.client import VARIANT, gencache

# Every object late-bound: a cached makepy wrapper would change how out-parameters are passed.
gencache.GetClassForCLSID = lambda clsid: None

M = 1e-3                       # the recipe is in millimetres, the API in metres
PROBE = 1e-4                   # mm: the pieces of an edge split at the picked point are all taken
NULLDISP = VARIANT(pythoncom.VT_DISPATCH, None)
swDefaultTemplatePart, swDocPART, swSolidBody = 8, 1, 0
swEndCondBlind, swEndCondThroughAll = 0, 1
SWBODYINTERSECT, swBodyOperationNoIntersect = 15901, 1067
swRefPlaneDistance, swRefPlanePerpendicular, swRefPlaneCoincident, swRefPlaneFlip = 8, 2, 4, 256
swFmFillet, swConstRadiusFillet = 1, 0
swChamferDistanceDistance, swChamferVertex = 2, 3
swWzdCounterBore, swWzdCounterSink, swWzdHole = 0, 1, 2
swStandardAnsiMetric = 1
swAnsiMetricSocketHeadCapScrew, swAnsiMetricFlatHead82, swAnsiMetricDrillSizes = 33, 36, 39
swMoveFaceTypeOffset, swMoveFaceTypeTranslate = 0, 1
swScaleAboutOrigin, swScaleAboutCoordinateSystem = 1, 2
swMassPropertyAccuracyLevel_Higher = 2
swSelFACES = 2
swSaveAsOptions_Silent, swSaveAsOptions_Copy = 1, 2
swWindowMinimized = 2           # swWindowState_e: Normal 0, Maximized 1, Minimized 2
MARK_SCOPE, MARK_PROFILE, MARK_PATH, MARK_SEED, MARK_DIR = 8, 1, 4, 4, 1
MARK_REVOLVE_SCOPE = 1          # FeatureRevolve2 takes its feature-scope bodies with mark 1, the extrusions with 8
MARK_MIRROR_PLANE, MARK_MIRROR_BODY = 2, 256
DEAD = {-2147417848, -2147023174, -2147023170, -2147417851, -2147418113}   # RPC: SOLIDWORKS is gone
AXES = {"+x": (1.0, 0.0, 0.0), "+y": (0.0, 1.0, 0.0), "+z": (0.0, 0.0, 1.0)}


class Unsupported(Exception):
    pass


class Refused(Exception):
    pass


# ------------------------------------------------------------------ small things
def F(x):
    return float(x)


def P(p):
    return [float(c) for c in p]


def add(a, b, s=1.0):
    return [a[i] + s * b[i] for i in range(3)]


def dot(a, b):
    return sum(a[i] * b[i] for i in range(3))


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def unit(a):
    n = math.sqrt(dot(a, a))
    if n == 0:
        raise Refused("a direction of length 0")
    return [c / n for c in a]


def aligned(n):
    """The index of the axis a unit vector lies along, or None."""
    for k in range(3):
        if abs(abs(n[k]) - 1.0) < 1e-12 and all(abs(n[j]) < 1e-12 for j in range(3) if j != k):
            return k
    return None


def gone(ses):
    """SOLIDWORKS has quit. A call to a SOLIDWORKS that has gone can come out of win32com as an AttributeError, its
    RPC error lost, so the process and SOLIDWORKS itself are asked here."""
    if ses is None:
        return False
    import ctypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x00100000 | 0x1000, False, ses.pid)    # SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return True
    try:
        if k.WaitForSingleObject(h, 0) != 0x102:            # not WAIT_TIMEOUT: the process has ended
            return True
    finally:
        k.CloseHandle(h)
    try:
        ses.sw._oleobj_.GetIDsOfNames(0, "RevisionNumber")
        return False
    except pywintypes.com_error as e:
        return e.hresult in DEAD
    except Exception:
        return False


def g(obj, name, *args):
    """A member of a late-bound object: SOLIDWORKS' methods without arguments come out as properties."""
    v = getattr(obj, name)
    return v(*args) if isinstance(v, types.MethodType) else v


def method(obj, name):
    try:
        obj._FlagAsMethod(name)
    except Exception:
        pass
    return getattr(obj, name)


def safe(f, default=None):
    try:
        return f()
    except Exception:
        return default


def darr(vals):
    return VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, [float(v) for v in vals])


def oarr(objs):
    return VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, list(objs))


BLANK = {pythoncom.VT_I4: 0, pythoncom.VT_BOOL: False, pythoncom.VT_BSTR: "", pythoncom.VT_VARIANT: None,
         pythoncom.VT_R8: 0.0}


def outcall(obj, name, args, kinds):
    """Call a method whose last parameters are out-parameters: (its return value, [their values])."""
    refs = [VARIANT(pythoncom.VT_BYREF | k, BLANK[k]) for k in kinds]
    r = method(obj, name)(*(list(args) + refs))
    return r, [x.value for x in refs]


def is_feature(obj):
    return safe(lambda: g(obj, "GetTypeName2")) is not None


def fmt(p):
    return "(%s)" % ", ".join("%.10g" % c for c in p)


# ------------------------------------------------------------------ the session
class Session:
    """The running SOLIDWORKS (started if asked and none runs), and what this process opened in it."""

    def __init__(self, start=False, progid="SldWorks.Application", own_file=None):
        pythoncom.CoInitialize()
        try:
            o = pythoncom.GetActiveObject("SldWorks.Application")
            self.sw = win32com.client.dynamic.Dispatch(o.QueryInterface(pythoncom.IID_IDispatch))
        except pythoncom.com_error:
            if not start:
                raise RuntimeError("SOLIDWORKS is not running")
            self.sw = win32com.client.dynamic.Dispatch(progid)
            self.sw.Visible = True
            self.sw.UserControl = True
            t0 = time.time()
            while not safe(lambda: g(self.sw, "StartupProcessCompleted"), False) and time.time() - t0 < 300:
                time.sleep(2)
        self.mu = g(self.sw, "GetMathUtility")
        self.pid = int(g(self.sw, "GetProcessID"))
        self.tmp = tempfile.mkdtemp(prefix="cadexact-sw-")
        self.mine = set()
        self.own_file = own_file
        self._enums = {}

    def note(self, title, opened):
        """Keep the titles of the documents this adapter has open, and the SOLIDWORKS they are open in, in a file
        the runner reads if this process dies."""
        (self.mine.add if opened else self.mine.discard)(title)
        if self.own_file:
            with open(self.own_file, "w", encoding="utf-8") as f:
                json.dump({"pid": self.pid, "titles": sorted(self.mine)}, f)

    def version(self):
        """'2027-sp0.0' from ISldWorks.RevisionNumber '35.0.0' (major 35 is 2027)."""
        major, sp, sub = (int(x) for x in str(g(self.sw, "RevisionNumber")).split(".")[:3])
        return "%d-sp%d.%d" % (1992 + major, sp, sub)

    def docs(self):
        return [str(g(d, "GetTitle")) for d in list(g(self.sw, "GetDocuments") or [])]

    def messages(self):
        """ISldWorks.GetErrorMessages: the session's pending messages (cleared once read), without the document
        headers ('Part3 - Rebuild Errors')."""
        try:
            _, (texts, _ids, _types) = outcall(self.sw, "GetErrorMessages", [],
                                               [pythoncom.VT_VARIANT, pythoncom.VT_VARIANT, pythoncom.VT_VARIANT])
        except Exception:
            return []
        texts = [texts] if isinstance(texts, str) else list(texts or [])
        lines = [x.strip() for m in texts for x in str(m or "").replace("\r\n", "\n").split("\n") if x.strip()]
        return [x for x in lines if not re.search(r" - Rebuild (Errors|Warnings)$", x)]

    def enum_name(self, enum, code):
        if enum not in self._enums:
            names = {}
            try:
                tlb = pythoncom.LoadTypeLib(os.path.join(g(self.sw, "GetExecutablePath"), "swconst.tlb"))
                for i in range(tlb.GetTypeInfoCount()):
                    if tlb.GetDocumentation(i)[0] == enum:
                        ti = tlb.GetTypeInfo(i)
                        for j in range(ti.GetTypeAttr().cVars):
                            vd = ti.GetVarDesc(j)
                            names[vd.value] = ti.GetDocumentation(vd.memid)[0]
            except Exception:
                pass
            self._enums[enum] = names
        return self._enums[enum].get(code, "%s %s" % (enum, code))

    def apply(self, xf, p):
        """A point (m) through an IMathTransform."""
        pt = method(self.mu, "CreatePoint")(darr(p))
        return list(method(pt, "MultiplyTransform")(xf).ArrayData)


# ------------------------------------------------------------------ one part document
class Sketch:
    """A 2D sketch on a plane; points are given in model millimetres."""

    def __init__(self, model, plane):
        self.m, doc, skm = model, model.doc, model.skm
        doc.ClearSelection2(True)
        if not plane.Select2(False, 0):
            raise Refused("Sketch: the plane could not be selected")
        skm.InsertSketch(True)
        self.sk = g(doc, "GetActiveSketch2")
        if self.sk is None:
            raise Refused("Sketch: SOLIDWORKS opened no sketch on the plane")
        self.xf = self.sk.ModelToSketchTransform
        inv = method(self.xf, "Inverse")()
        o, z = model.ses.apply(inv, [0.0, 0.0, 0.0]), model.ses.apply(inv, [0.0, 0.0, 1.0])
        self.normal = unit([z[i] - o[i] for i in range(3)])
        skm.AddToDB = True
        skm.DisplayWhenAdded = False

    def uv(self, p):
        q = self.m.ses.apply(self.xf, [c * M for c in p])
        return q[0], q[1]

    def _made(self, s, what):
        if s is None:
            raise Refused("Sketch: SOLIDWORKS made no %s" % what)
        return s

    def line(self, a, b, construction=False):
        (x1, y1), (x2, y2) = self.uv(a), self.uv(b)
        f = self.m.skm.CreateCenterLine if construction else self.m.skm.CreateLine
        return self._made(f(x1, y1, 0.0, x2, y2, 0.0), "line from %s to %s" % (fmt(a), fmt(b)))

    def polygon(self, pts):
        return [self.line(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]

    def circle(self, c, r):
        x, y = self.uv(c)
        return self._made(self.m.skm.CreateCircleByRadius(x, y, 0.0, r * M), "circle of radius %.10g" % r)

    def arc(self, a, b, mid):
        (x1, y1), (x2, y2), (x3, y3) = self.uv(a), self.uv(b), self.uv(mid)
        return self._made(self.m.skm.Create3PointArc(x1, y1, 0.0, x2, y2, 0.0, x3, y3, 0.0),
                          "arc from %s to %s" % (fmt(a), fmt(b)))

    def point(self, p):
        x, y = self.uv(p)
        return self._made(self.m.skm.CreatePoint(x, y, 0.0), "point at %s" % fmt(p))

    def close(self):
        skm = self.m.skm
        skm.AddToDB = False
        skm.DisplayWhenAdded = True
        skm.InsertSketch(True)
        return self.m.last()


def frame(pl):
    """A recipe plane's origin, x, y and normal: y is normal x x."""
    o, x, n = P(pl["point"]), unit(P(pl["x"])), unit(P(pl["normal"]))
    return o, x, cross(n, x), n


def on(fr, uv):
    return [fr[0][i] + fr[1][i] * F(uv[0]) + fr[2][i] * F(uv[1]) for i in range(3)]


class Model:
    def __init__(self, ses):
        self.ses, self.sw = ses, ses.sw
        tpl = self.sw.GetUserPreferenceStringValue(swDefaultTemplatePart)
        doc = self.sw.NewDocument(tpl, 0, 0.0, 0.0)
        if doc is None or g(doc, "GetType") != swDocPART:
            raise RuntimeError("SOLIDWORKS made no part document")
        self.doc = None
        self.attach(doc)
        self.feats = {}

    def attach(self, doc):
        self.doc = doc
        self.ses.note(str(g(doc, "GetTitle")), True)
        safe(lambda: setattr(doc, "ShowFeatureErrorDialog", False))
        self.ext, self.fm, self.skm = doc.Extension, doc.FeatureManager, doc.SketchManager
        view = safe(lambda: g(doc, "ActiveView"))
        if view is not None:
            safe(lambda: setattr(view, "EnableGraphicsUpdate", False))
        safe(lambda: setattr(self.fm, "EnableFeatureTree", False))
        safe(lambda: setattr(self.fm, "EnableFeatureTreeWindow", False))
        self.planes, self.cache, self.alias = {}, {}, {}
        f = g(doc, "FirstFeature")
        while f is not None and len(self.planes) < 3:
            if g(f, "GetTypeName2") == "RefPlane":
                n = self.plane_normal(f)
                k = max(range(3), key=lambda i: abs(n[i]))
                self.planes[k] = f
            f = g(f, "GetNextFeature")
        if len(self.planes) != 3:
            raise RuntimeError("the part template has no three principal planes")

    def close(self):
        if self.doc is not None:
            title = str(g(self.doc, "GetTitle"))
            self.sw.CloseDoc(title)
            self.ses.note(title, False)
            self.doc = None

    # -- basics
    def last(self):
        return self.doc.FeatureByPositionReverse(0)

    def solids(self):
        return list(self.doc.GetBodies2(swSolidBody, False) or [])

    def names(self):
        return {str(b.Name) for b in self.solids()}

    def sw_name(self, name):
        return self.alias.get(name, name)

    def body(self, name):
        hits = [b for b in self.solids() if str(b.Name) == self.sw_name(name)]
        if not hits:
            raise Refused("there is no body %s" % name)
        return hits[0]

    def bodies_for(self, name):
        """The body named, for picking its entities; every body when it has lost its name."""
        hits = [b for b in self.solids() if str(b.Name) == self.sw_name(name)]
        return hits or self.solids()

    def call_it(self, body, name):
        """Give a body the recipe's name. SOLIDWORKS keeps the body's own name when one earlier in the history holds
        the name (a Combine leaves 'Combine1' while the body it consumed is still 'A'): the recipe's name then
        stands for that one."""
        safe(lambda: setattr(body, "Name", name))
        got = str(body.Name)
        if got == name:
            self.alias.pop(name, None)
        else:
            self.alias[name] = got

    def name_new(self, before, name):
        new = [b for b in self.solids() if str(b.Name) not in before]
        if new:
            self.call_it(new[0], name)
            return new[0]
        return None

    def keep_name(self, others, name):
        """After a feature on the body `name`: what is left of it is every body not named in `others`; if SOLIDWORKS
        gave none of them the name, the first takes it."""
        if self.sw_name(name) in self.names():
            return
        left = [b for b in self.solids() if str(b.Name) not in others]
        if left:
            self.call_it(left[0], name)

    def select(self, objs, mark=0, append=False):
        """Select features (Select2) and entities, bodies or sketch items (MultiSelect2) with a mark."""
        sm = g(self.doc, "SelectionManager")
        if not append:
            self.doc.ClearSelection2(True)
        n0 = g(sm, "GetSelectedObjectCount2", -1) or 0
        ents = []
        for o in objs:
            if is_feature(o):
                o.Select2(True, mark)
            else:
                ents.append(o)
        if ents:
            sd = g(sm, "CreateSelectData")
            sd.Mark = mark
            self.ext.MultiSelect2(oarr(ents), True, sd)
        if (g(sm, "GetSelectedObjectCount2", -1) or 0) != n0 + len(objs):
            raise Refused("the entities for the feature could not be selected")

    def feature(self, call, what):
        """Run the call that makes one feature and return the feature. Refused when SOLIDWORKS makes none (with
        the reasons it gives) or makes it with an error (swFeatureError_e and the message)."""
        before = safe(lambda: self.last().Name)
        self.ses.messages()
        f = call()
        if f is None or not is_feature(f):
            last = self.last()
            f = last if last is not None and last.Name != before else None
        self.doc.ClearSelection2(True)
        msgs = self.ses.messages()
        if f is None:
            why = self.create_errors() + msgs
            raise Refused("%s: %s" % (what, "; ".join(why) if why else "SOLIDWORKS made no feature"))
        code, warning = self.error_code(f)
        if code and not warning:
            raise Refused("%s: %s%s" % (what, self.ses.enum_name("swFeatureError_e", code),
                                        (": " + "; ".join(msgs)) if msgs else ""))
        return f

    def create_errors(self):
        try:
            _, (msgs, _) = outcall(self.fm, "GetCreateFeatureErrors", [], [pythoncom.VT_VARIANT, pythoncom.VT_VARIANT])
        except Exception:
            return []
        return [str(m) for m in ([msgs] if isinstance(msgs, str) else list(msgs or [])) if m]

    def error_code(self, f):
        try:
            code, (warning,) = outcall(f, "GetErrorCode2", [], [pythoncom.VT_BOOL])
            return code or 0, bool(warning)
        except Exception:
            return 0, False

    # -- reference geometry
    def plane_normal(self, f):
        a = list(g(g(f, "GetSpecificFeature2"), "Transform").ArrayData)
        return unit(a[6:9])

    def plane(self, k, offset):
        """The plane normal to axis k at that coordinate: a principal plane, or a plane offset from one."""
        if offset == 0:
            return self.planes[k]
        key = (k, offset)
        if key not in self.cache:
            base = self.planes[k]

            def call():
                self.select([base])
                return self.fm.InsertRefPlane(swRefPlaneDistance | (swRefPlaneFlip if offset < 0 else 0),
                                              abs(offset) * M, 0, 0.0, 0, 0.0)
            self.cache[key] = self.feature(call, "Plane")
        return self.cache[key]

    def line3d(self, a, b):
        """A line of a new 3D sketch (model millimetres)."""
        self.doc.ClearSelection2(True)
        self.skm.Insert3DSketch(True)
        self.skm.AddToDB = True
        seg = self.skm.CreateLine(a[0] * M, a[1] * M, a[2] * M, b[0] * M, b[1] * M, b[2] * M)
        self.skm.AddToDB = False
        self.skm.Insert3DSketch(True)
        if seg is None:
            raise Refused("3D Sketch: SOLIDWORKS made no line from %s to %s" % (fmt(a), fmt(b)))
        return seg

    def plane_through(self, p, n):
        n = unit(n)
        k = aligned(n)
        if k is not None:
            return self.plane(k, p[k])
        key = ("normal", tuple(p), tuple(n))
        if key not in self.cache:
            seg = self.line3d(p, add(p, n))

            def call():
                self.select([seg], 0)
                self.select([g(seg, "GetStartPoint2")], 1, append=True)
                return self.fm.InsertRefPlane(swRefPlanePerpendicular, 0.0, swRefPlaneCoincident, 0.0, 0, 0.0)
            self.cache[key] = self.feature(call, "Plane")
        return self.cache[key]

    def axis(self, p, d):
        seg = self.line3d(p, add(p, unit(d)))

        def call():
            self.select([seg], 0)
            self.doc.InsertAxis2(True)
            return None
        return self.feature(call, "Axis")

    # -- picks
    def _dist(self, ent, pt):
        q = list(ent.GetClosestPointOn(pt[0] * M, pt[1] * M, pt[2] * M))[:3]
        return math.dist([c / M for c in q], pt)

    @staticmethod
    def tol(pick):
        return max(1e-9, F(pick["margin"]) / 4)

    def edges_at(self, bodies, pick):
        """The nearest edge within a quarter of the pick's margin, and any other no more than PROBE farther (the
        pieces of an edge split at the point). Not every edge within the margin: a margin can be wider than the gap
        to a neighbouring edge, and a program that picks the nearest is what the margin is written for."""
        pt, tol = P(pick["point"]), self.tol(pick)
        near = [(self._dist(e, pt), e) for b in bodies for e in list(g(b, "GetEdges") or [])]
        near = sorted([de for de in near if de[0] < tol], key=lambda de: de[0])
        if not near:
            raise Refused("no edge at the picked point %s" % fmt(pt))
        return [e for d, e in near if d <= near[0][0] + PROBE]

    def face_at(self, bodies, pick):
        pt, tol = P(pick["point"]), self.tol(pick)
        best = None
        for b in bodies:
            for f in list(g(b, "GetFaces") or []):
                d = self._dist(f, pt)
                if best is None or d < best[0]:
                    best = (d, f)
        if best is None or best[0] > tol:
            raise Refused("no face at the picked point %s" % fmt(pt))
        return best[1]

    def vertex_at(self, bodies, pick):
        pt, tol = P(pick["point"]), self.tol(pick)
        best = None
        for b in bodies:
            for v in list(g(b, "GetVertices") or []):
                d = math.dist([c / M for c in list(g(v, "GetPoint"))[:3]], pt)
                if best is None or d < best[0]:
                    best = (d, v)
        if best is None or best[0] > tol:
            raise Refused("no vertex at the picked point %s" % fmt(pt))
        return best[1]

    # -- numbers
    def mass(self, bodies):
        mp = g(self.ext, "CreateMassProperty2")
        mp.UseSystemUnits = True
        mp.SelectedItems = oarr(bodies)
        mp.AccuracyLevel = swMassPropertyAccuracyLevel_Higher
        g(mp, "Recalculate")
        return mp

    def total_volume(self):
        sols = self.solids()
        return self.mass(sols).Volume / M ** 3 if sols else 0.0

    # -- the features every shape is made with
    def extrude(self, skf, snorm, direction, d1, d2, taper, st):
        """Extruded Boss/Base or Extruded Cut of a closed sketch: d1 along `direction`, d2 against it."""
        mode, name = st["mode"], st["name"]
        along = dot(snorm, direction) > 0
        if d1 == 0 and d2 != 0:
            depth1, depth2, sense = d2, 0.0, -1
        else:
            depth1, depth2, sense = d1, d2, 1
        sd = depth2 == 0
        cut = mode == "cut"
        rev = ((sense > 0) == along) if cut else ((sense > 0) != along)   # a cut goes against the sketch normal
        dchk = taper is not None
        ang = math.atan(abs(taper)) if dchk else 0.0
        outward = bool(dchk and taper > 0)              # Ddir: True drafts outward, False inward
        scope = mode in ("join", "cut")
        target = self.body(st["target"]) if scope else None
        before = self.names()

        def call():
            self.select([skf])
            if scope:
                self.select([target], MARK_SCOPE, append=True)
            if cut:
                return self.fm.FeatureCut4(sd, False, rev, swEndCondBlind, swEndCondBlind, depth1 * M, depth2 * M,
                                           dchk, dchk and not sd, outward, outward, ang, ang, False, False, False,
                                           False, False, True, False, False, False, False, 0, 0.0, False, False)
            return self.fm.FeatureExtrusion3(sd, False, rev, swEndCondBlind, swEndCondBlind, depth1 * M, depth2 * M,
                                             dchk, dchk and not sd, outward, outward, ang, ang, False, False, False,
                                             False, mode == "join", scope, not scope, 0, 0.0, False)
        f = self.feature(call, "Extruded Cut" if cut else "Extruded Boss/Base")
        self.finish(f, before, st)

    def revolve(self, skf, angle, st):
        """Revolved Boss/Base or Revolved Cut of a sketch about its centerline. A Revolved Cut must be made with
        Merge result on: without it SOLIDWORKS says the cut does not intersect the model."""
        mode = st["mode"]
        cut = mode == "cut"
        scope = mode in ("join", "cut")
        target = self.body(st["target"]) if scope else None
        before = self.names()

        def call():
            self.select([skf])
            if scope:
                self.select([target], MARK_REVOLVE_SCOPE, append=True)
            return self.fm.FeatureRevolve2(True, True, False, cut, False, False, swEndCondBlind, swEndCondBlind,
                                           angle, 0.0, False, False, 0.0, 0.0, 0, 0.0, 0.0, scope, scope, not scope)
        f = self.feature(call, "Revolved Cut" if cut else "Revolved Boss/Base")
        self.finish(f, before, st)

    def finish(self, f, before, st):
        """Name the body a step made, or keep the target's name; an intersection is a Combine (Common)."""
        mode, name = st["mode"], st["name"]
        self.feats[name] = f
        if mode == "new":
            self.name_new(before, name)
        elif mode == "intersect":
            tool = self.name_new(before, name + "~tool")
            if tool is None:
                raise Refused("the shape to intersect with made no body")
            target = self.body(st["target"])
            others = self.names() - {self.sw_name(st["target"]), str(tool.Name)}
            self.feature(lambda: self.fm.InsertCombineFeature(SWBODYINTERSECT, NULLDISP, oarr([target, tool])),
                         "Combine")
            self.feats.pop(name, None)       # the step is two features: nothing to pattern
            self.keep_name(others, st["target"])
        else:
            self.keep_name(before - {self.sw_name(st["target"])}, st["target"])


# ------------------------------------------------------------------ the steps
def op_box(m, st):
    mn, sz = P(st["min"]), P(st["size"])
    sk = Sketch(m, m.plane(2, mn[2]))
    x0, y0, z0 = mn
    x1, y1 = x0 + sz[0], y0 + sz[1]
    sk.polygon([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]])
    m.extrude(sk.close(), sk.normal, [0.0, 0.0, 1.0], sz[2], 0.0, None, st)


def axis_of(st):
    return list(AXES[st["axis"]]) if isinstance(st["axis"], str) else unit(P(st["axis"]))


def op_cylinder(m, st):
    a, b, r, h = axis_of(st), P(st["base"]), F(st["r"]), F(st["h"])
    sk = Sketch(m, m.plane_through(b, a))
    sk.circle(b, r)
    m.extrude(sk.close(), sk.normal, a, h, 0.0, None, st)


def side_plane(m, a, p):
    """A principal-direction plane through p that holds the axis a, and the radial direction in it."""
    k = aligned(a)
    if k is None:
        raise Unsupported("a %s on an oblique axis" % "revolved shape")
    j = 1 if k == 2 else 2                     # the sketch plane's normal axis
    n = [0.0, 0.0, 0.0]
    n[j] = 1.0
    return m.plane(j, p[j]), unit(cross(n, a))


def op_cone(m, st):
    a, b, r0, r1, h = axis_of(st), P(st["base"]), F(st["r0"]), F(st["r1"]), F(st["h"])
    pl, u = side_plane(m, a, b)
    top = add(b, a, h)
    pts = [b, add(b, u, r0), add(top, u, r1), top]
    pts = [p for i, p in enumerate(pts) if p != pts[i - 1]]
    sk = Sketch(m, pl)
    sk.polygon(pts)
    sk.line(b, top, construction=True)
    m.revolve(sk.close(), 2 * math.pi, st)


def op_sphere(m, st):
    c, r = P(st["center"]), F(st["r"])
    a = [0.0, 0.0, 1.0]
    pl, u = side_plane(m, a, c)
    lo, hi = add(c, a, -r), add(c, a, r)
    sk = Sketch(m, pl)
    sk.arc(lo, hi, add(c, u, r))
    sk.line(hi, lo)
    sk.line(lo, hi, construction=True)
    m.revolve(sk.close(), 2 * math.pi, st)


def op_torus(m, st):
    a, c, R, r = axis_of(st), P(st["center"]), F(st["R"]), F(st["r"])
    pl, u = side_plane(m, a, c)
    sk = Sketch(m, pl)
    sk.circle(add(c, u, R), r)
    sk.line(c, add(c, a, max(R, r)), construction=True)
    m.revolve(sk.close(), 2 * math.pi, st)


def op_fillet(m, st):
    bodies = m.bodies_for(st["body"])
    edges = [e for pk in st["edges"] for e in m.edges_at(bodies, pk)]
    r = F(st["r"])

    def call():
        data = m.fm.CreateDefinition(swFmFillet)
        data.Initialize(swConstRadiusFillet)
        data.DefaultRadius = r * M
        data.PropagateToTangentFaces = False
        data.Edges = oarr(edges)
        m.doc.ClearSelection2(True)
        return m.fm.CreateFeature(data)
    m.feature(call, "Fillet")


def op_chamfer(m, st):
    bodies = m.bodies_for(st["body"])
    edges = [e for pk in st["edges"] for e in m.edges_at(bodies, pk)]
    d1, d2 = F(st["d1"]), F(st["d2"])

    def call():
        m.select(edges)
        return m.fm.InsertFeatureChamfer(0, swChamferDistanceDistance, d1 * M, 0.0, d2 * M, 0.0, 0.0, 0.0)
    f = m.feature(call, "Chamfer")
    if d1 == d2 or "d1_face" not in st:
        return
    # SOLIDWORKS puts the first distance on a face of its own choosing; the user flips the chamfer when it is
    # on the other face. On the d1 face the setback from the picked edge (now cut away) is d1.
    pe = P(st["edges"][0]["point"])

    def setback():
        return m._dist(m.face_at(m.bodies_for(st["body"]), st["d1_face"]), pe)
    s = setback()
    if abs(s - d1) <= abs(s - d2):
        return
    data = g(f, "GetDefinition")
    data.AccessSelections(m.doc, NULLDISP)
    for e in list(data.Edges or []):
        data.SetIsFlipped(e, not data.GetIsFlipped(e))
    if not f.ModifyDefinition(data, m.doc, NULLDISP):
        raise Refused("Chamfer: Flip direction was not accepted")
    s = setback()
    if abs(s - d1) > abs(s - d2):
        raise Refused("Chamfer: the setback on the d1 face is %.10g, flipped or not" % s)


def op_shell(m, st):
    bodies = m.bodies_for(st["body"])
    faces = [m.face_at(bodies, pk) for pk in st["open"]]
    t = F(st["t"])

    def call():
        m.select(faces if faces else [m.body(st["body"])], 1)
        m.doc.InsertFeatureShell(t * M, False)
        return None
    m.feature(call, "Shell")


def op_offset_face(m, st):
    face = m.face_at(m.bodies_for(st["body"]), st["face"])
    d = F(st["d"])

    def call():
        m.select([face], 1)
        return m.fm.InsertMoveFace3(swMoveFaceTypeOffset, d < 0, 0.0, abs(d) * M, None, None, swEndCondBlind, 0.0)
    m.feature(call, "Move Face")


def op_move_face(m, st):
    bodies = m.bodies_for(st["body"])
    faces = [m.face_at(bodies, pk) for pk in st["faces"]]
    by = P(st["by"])
    length = math.sqrt(dot(by, by))

    def call():
        m.select(faces, 1)
        return m.fm.InsertMoveFace3(swMoveFaceTypeTranslate, False, 0.0, length * M, darr([c * M for c in by]),
                                    None, swEndCondBlind, 0.0)
    m.feature(call, "Move Face")


def op_delete_face(m, st):
    bodies = m.bodies_for(st["body"])
    faces = [m.face_at(bodies, pk) for pk in st["faces"]]

    def call():
        m.select(faces)
        m.doc.InsertDeleteFace2(1)        # Delete and Patch
        return None
    m.feature(call, "Delete Face")


def op_draft(m, st):
    bodies = m.bodies_for(st["body"])
    faces = [m.face_at(bodies, pk) for pk in st["faces"]]
    nt = st["neutral"]
    p, n = P(nt["point"]), unit(P(nt["normal"]))
    neutral = m.plane_through(p, n)
    flip = dot(m.plane_normal(neutral), n) < 0      # the pull direction is the neutral plane's normal
    angle = math.atan(F(st["slope"]))

    def call():
        m.select([neutral], 1)
        m.select(faces, 2, append=True)
        return m.fm.InsertMultiFaceDraft(angle, flip, False, 0, False, False)
    m.feature(call, "Draft")


def op_pattern_linear(m, st):
    seed = m.feats.get(st["feature"])
    if seed is None:
        raise Unsupported("a pattern of a step that is not one feature")
    d = unit(P(st["dir"]))
    k = aligned(d)
    if k is None:
        raise Unsupported("a linear pattern along an oblique direction")
    ref = m.planes[k]                       # the direction: the normal of the principal plane
    flip = dot(m.plane_normal(ref), d) < 0
    count, pitch = int(st["count"]), F(st["pitch"])

    def call():
        m.select([ref], MARK_DIR)
        m.select([seed], MARK_SEED, append=True)
        return m.fm.FeatureLinearPattern5(count, pitch * M, 1, 0.0, flip, False, "NULL", "NULL", False, False,
                                          False, False, False, False, False, False, False, False, 0.0, 0.0,
                                          False, False)
    m.feature(call, "Linear Pattern")


def op_pattern_circular(m, st):
    seed = m.feats.get(st["feature"])
    if seed is None:
        raise Unsupported("a pattern of a step that is not one feature")
    ax = m.axis(P(st["axis"]["point"]), P(st["axis"]["dir"]))
    count = int(st["count"])

    def call():
        m.select([ax], MARK_DIR)
        m.select([seed], MARK_SEED, append=True)
        return m.fm.FeatureCircularPattern5(count, 2 * math.pi, False, "NULL", False, True, False, False, False,
                                            False, 1, 0.0, "NULL", False)
    m.feature(call, "Circular Pattern")


def op_mirror(m, st):
    pl = m.plane_through(P(st["plane"]["point"]), P(st["plane"]["normal"]))
    body = m.body(st["body"])
    join = bool(st["join"])
    before = m.names()

    def call():
        m.select([pl], MARK_MIRROR_PLANE)
        m.select([body], MARK_MIRROR_BODY, append=True)
        return m.fm.InsertMirrorFeature2(True, False, join, False, 0)
    m.feature(call, "Mirror")
    if join:
        m.keep_name(before - {m.sw_name(st["body"])}, st["body"])
    else:
        m.name_new(before, st["body"] + "_mirror")


def op_split(m, st):
    pl = m.plane_through(P(st["plane"]["point"]), P(st["plane"]["normal"]))

    def call():
        m.select([pl])
        bodies = list(g(m.fm, "PreSplitBody2") or [])
        m.doc.ClearSelection2(True)
        if not bodies:
            return None
        n = len(bodies)
        return m.fm.PostSplitBody2(oarr(bodies), False, VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, [None] * n),
                                   VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_BSTR, [""] * n), "")
    m.feature(call, "Split")


def draw_profile(sk, pl, prof):
    fr = frame(pl)
    kind = prof["kind"]
    if kind == "polygon":
        sk.polygon([on(fr, p) for p in prof["points"]])
        return on(fr, prof["points"][0])
    c, r = on(fr, prof["center"]), F(prof["r"])
    if kind == "circle":
        sk.circle(c, r)
        return add(c, fr[1], r)
    if kind == "halfdisc":                       # the half on the +u side of its diameter along v
        a, b = add(c, fr[2], -r), add(c, fr[2], r)
        sk.arc(a, b, add(c, fr[1], r))
        sk.line(b, a)
        return a
    raise Unsupported("a %s profile" % kind)


def op_extrude(m, st):
    pl = st["plane"]
    fr = frame(pl)
    sk = Sketch(m, m.plane_through(fr[0], fr[3]))
    draw_profile(sk, pl, st["profile"])
    taper = F(st["taper"]) if st.get("taper") is not None else None
    m.extrude(sk.close(), sk.normal, fr[3], F(st["d1"]), F(st["d2"]), taper, st)


def op_revolve(m, st):
    pl = st["plane"]
    fr = frame(pl)
    sk = Sketch(m, m.plane_through(fr[0], fr[3]))
    draw_profile(sk, pl, st["profile"])
    p, d = P(st["axis"]["point"]), unit(P(st["axis"]["dir"]))
    sk.line(p, add(p, d), construction=True)      # the right-hand rule turns about the centerline's start-to-end
    m.revolve(sk.close(), math.radians(F(st["angle"])), st)


def path_sketch(m, path):
    """The sweep path as a sketch: (the sketch feature, its first segment, the start point, its tangent)."""
    fr = frame(path["plane"])
    sk = Sketch(m, m.plane_through(fr[0], fr[3]))
    at = P(path["start"])
    first = tangent = None
    for seg in path["segments"]:
        to = P(seg["to"])
        if seg["kind"] == "line":
            s = sk.line(on(fr, at), on(fr, to))
            t = [to[0] - at[0], to[1] - at[1]]
        else:
            c = P(seg["center"])
            right = seg["turn"] == "right"
            r = math.hypot(at[0] - c[0], at[1] - c[1])
            a0 = math.atan2(at[1] - c[1], at[0] - c[0])
            a1 = math.atan2(to[1] - c[1], to[0] - c[0])
            if right and a1 >= a0:
                a1 -= 2 * math.pi
            if not right and a1 <= a0:
                a1 += 2 * math.pi
            if abs(to[0] - at[0]) + abs(to[1] - at[1]) < 1e-12 * max(r, 1e-300):
                raise Unsupported("a sweep path that is a whole circle")
            am = (a0 + a1) / 2
            s = sk.arc(on(fr, at), on(fr, to), on(fr, [c[0] + r * math.cos(am), c[1] + r * math.sin(am)]))
            t = [at[1] - c[1], c[0] - at[0]] if right else [c[1] - at[1], at[0] - c[0]]
        if first is None:
            first, tangent = s, t
        at = to
    ln = math.hypot(*tangent)
    t3 = unit([fr[1][i] * tangent[0] / ln + fr[2][i] * tangent[1] / ln for i in range(3)])
    start = on(fr, path["start"])
    return sk.close(), first, start, t3, fr[3]


def op_sweep(m, st):
    path, sec = st["path"], st["section"]
    pathf, first, start, t, n = path_sketch(m, path)
    k = aligned(t)
    if k is not None:
        pl = m.plane(k, start[k])
    else:
        def call():
            m.select([first], 0)
            m.select([g(first, "GetStartPoint2")], 1, append=True)
            return m.fm.InsertRefPlane(swRefPlanePerpendicular, 0.0, swRefPlaneCoincident, 0.0, 0, 0.0)
        pl = m.feature(call, "Plane")
    sk = Sketch(m, pl)
    kind = sec["kind"]
    if kind == "disc":
        sk.circle(start, F(sec["r"]))
    elif kind == "ring":
        sk.circle(start, F(sec["r"]))
        sk.circle(start, F(sec["r"]) - F(sec["t"]))
    elif kind == "rect":
        across = cross(n, t)                        # in the path's plane, left of the path
        w, h = F(sec["w"]) / 2, F(sec["h"]) / 2
        sk.polygon([add(add(start, across, a), n, b) for a, b in ((-w, -h), (w, -h), (w, h), (-w, h))])
    else:
        raise Unsupported("a %s section" % kind)
    prof = sk.close()
    mode = st["mode"]
    if mode != "new":
        raise Unsupported("a sweep that joins or cuts")
    before = m.names()

    def call():
        m.select([prof], MARK_PROFILE)
        m.select([pathf], MARK_PATH, append=True)
        return m.fm.InsertProtrusionSwept4(False, True, 0, False, False, 0, 0, False, 0.0, 0.0, 0, 0, False, False,
                                           True, 0.0, True, False, 0.0, 0)
    f = m.feature(call, "Swept Boss/Base")
    m.finish(f, before, st)


def op_loft(m, st):
    secs = st["sections"]
    made = []
    for i, s in enumerate(secs):
        if "apex" in s:
            p = P(s["apex"]["point"])
            near = secs[i - 1] if i else secs[i + 1]
            n = unit(P(near["plane"]["normal"])) if "plane" in near else [0.0, 0.0, 1.0]
            sk = Sketch(m, m.plane_through(p, n))
            pt = sk.point(p)
            made.append((sk.close(), p, pt))
        else:
            fr = frame(s["plane"])
            sk = Sketch(m, m.plane_through(fr[0], fr[3]))
            q = draw_profile(sk, s["plane"], s["profile"])
            made.append((sk.close(), q, None))
    if st["mode"] != "new":
        raise Unsupported("a loft that joins or cuts")
    before = m.names()

    def call():
        m.doc.ClearSelection2(True)
        for i, (skf, q, pt) in enumerate(made):
            if pt is not None:
                # an apex is selected as the sketch point itself: a pick by position finds nothing in a window
                # that is not drawn
                m.select([pt], MARK_PROFILE, append=True)
            elif not m.ext.SelectByID2(skf.Name, "SKETCH", q[0] * M, q[1] * M, q[2] * M, i > 0, MARK_PROFILE,
                                       NULLDISP, 0):
                raise Refused("Loft: the profile %d could not be picked at %s" % (i + 1, fmt(q)))
        return m.fm.InsertProtrusionBlend2(False, False, False, 1.0, 0, 0, 1.0, 1.0, False, False, False, 0.0,
                                           0.0, 0, False, False, True, 0)
    f = m.feature(call, "Lofted Boss/Base")
    m.finish(f, before, st)


def op_hole(m, st):
    """Hole Wizard: the face is picked by a ray fired along the hole's direction onto the point, which is where
    SOLIDWORKS places the hole. The sizes are custom: the standard size only names a row of the table."""
    p, d = P(st["at"]["point"]), unit(P(st["dir"]))
    dia = F(st["d"])
    blind = st["depth"] is not None
    depth = F(st["depth"]) if blind else 0.0
    drill = math.pi / 2 if st.get("tip") == "cone" else math.pi       # a 90 degree point, or a flat bottom
    kind = st["kind"]
    vals = [0.0] * 12
    if kind == "simple":
        args = (swWzdHole, swStandardAnsiMetric, swAnsiMetricDrillSizes, "Ø10.0")
        vals[1] = drill
    elif kind == "counterbore":
        args = (swWzdCounterBore, swStandardAnsiMetric, swAnsiMetricSocketHeadCapScrew, "M5")
        vals[0], vals[1], vals[4] = F(st["cb_d"]) * M, F(st["cb_depth"]) * M, drill
    elif kind == "countersink":
        args = (swWzdCounterSink, swStandardAnsiMetric, swAnsiMetricFlatHead82, "M5")
        vals[0], vals[1], vals[4] = F(st["cs_d"]) * M, math.pi / 2, drill
    else:
        raise Unsupported("a %s hole" % kind)
    bodies = m.bodies_for(st["body"])
    size = max(1e-6, max(math.dist(b0, b1) for b0, b1 in [body_box(b) for b in bodies]))
    eps = size * 1e-3
    s0 = add(p, d, -eps)

    def call():
        m.doc.ClearSelection2(True)
        if not m.ext.SelectByRay(s0[0] * M, s0[1] * M, s0[2] * M, d[0], d[1], d[2], eps * M / 10, swSelFACES,
                                 False, 0, 0):
            raise Refused("Hole Wizard: no face at %s along %s" % (fmt(p), fmt(d)))
        return m.fm.HoleWizard5(args[0], args[1], args[2], args[3], swEndCondBlind if blind else swEndCondThroughAll,
                                dia * M, depth * M, 0.0, *vals, "", False, False, False, False, False, False)
    f = m.feature(call, "Hole Wizard")
    # the position: where the face was picked; checked, and set if SOLIDWORKS put it elsewhere
    data = g(f, "GetDefinition")
    pts = list(g(data, "GetSketchPoints") or [])
    if len(pts) != 1:
        raise Refused("Hole Wizard: %d hole positions" % len(pts))
    sk = g(pts[0], "GetSketch")
    want = m.ses.apply(sk.ModelToSketchTransform, [c * M for c in p])
    have = [pts[0].X, pts[0].Y, pts[0].Z]
    if math.dist(want, have) > 1e-12:
        pts[0].SetCoords(want[0], want[1], want[2])
        m.doc.EditRebuild3()
        code, warning = m.error_code(f)
        if code and not warning:
            raise Refused("Hole Wizard: %s" % m.ses.enum_name("swFeatureError_e", code))


def body_box(b):
    v = list(g(b, "GetBodyBox"))
    return [c / M for c in v[:3]], [c / M for c in v[3:6]]


def op_scale(m, st):
    f = P(st["factors"])
    about = P(st["about"]["point"])
    uniform = f[0] == f[1] == f[2]
    if any(about):
        # a coordinate system whose origin is the start of a 3D-sketch line at the point: InsertCoordinateSystem
        # takes its origin with mark 1, and with no origin selected puts it at the part's origin
        pt = m.line3d(about, add(about, [1.0, 0.0, 0.0]))

        def make_cs():
            m.select([g(pt, "GetStartPoint2")], 1)
            return m.fm.InsertCoordinateSystem(False, False, False)
        cs = m.feature(make_cs, "Coordinate System")
        at = [c / M for c in list(g(m.ext.GetCoordinateSystemTransformByName(cs.Name), "ArrayData"))[9:12]]
        if math.dist(at, about) > 1e-9 * max(1.0, max(abs(c) for c in about)):
            raise RuntimeError("the coordinate system for the scale is at %s, not at %s" % (fmt(at), fmt(about)))
        typ, refs = swScaleAboutCoordinateSystem, [cs]
    else:
        typ, refs = swScaleAboutOrigin, []
    bodies = [m.body(n) for n in st["bodies"]]

    def call():
        m.doc.ClearSelection2(True)
        if refs:
            m.select(refs, 0, append=True)
        if len(bodies) != len(m.solids()):
            m.select(bodies, 1, append=True)
        return m.fm.InsertScale(typ, uniform, f[0], f[1], f[2])
    sf = m.feature(call, "Scale")
    if refs:
        used = g(g(sf, "GetDefinition"), "CoordinateSystem")
        if used is None or str(used.Name) != str(cs.Name):
            raise RuntimeError("the scale is not about the coordinate system made for it")


def op_vertex_chamfer(m, st):
    v = m.vertex_at(m.bodies_for(st["body"]), st["vertex"])
    d = P(st["d"])
    # SOLIDWORKS takes the three distances in the order of the vertex's edges (IVertex.GetEdges; checked on a box
    # corner), and the recipe gives them by axis: each edge's axis says which goes where
    order = []
    for e in list(g(v, "GetEdges") or []):
        a, b = [list(g(x, "GetPoint"))[:3] for x in (g(e, "GetStartVertex"), g(e, "GetEndVertex"))]
        k = max(range(3), key=lambda i: abs(a[i] - b[i]))
        order.append(k)
    if sorted(order) != [0, 1, 2]:
        raise Unsupported("a vertex chamfer of a corner that is not three axis edges")
    dist = [d[k] for k in order]

    def call():
        m.select([v])
        return m.fm.InsertFeatureChamfer(0, swChamferVertex, 0.0, 0.0, 0.0, dist[0] * M, dist[1] * M, dist[2] * M)
    m.feature(call, "Chamfer")


def op_move(m, st):
    R = [[F(x) for x in row] for row in st["rotation"]]
    t = P(st["translation"])
    sols = m.solids()
    if not sols:
        return
    if any(abs(R[i][j] - (1.0 if i == j else 0.0)) > 0 for i in range(3) for j in range(3)):
        # R = Rx(ax) Ry(ay) Rz(az). Move/Copy Body turns about Z first, then Y, then X (fixed axes), and takes
        # those angles in its RotAngleX, RotAngleY and RotAngleZ arguments in that order.
        ay = math.atan2(R[0][2], math.hypot(R[0][0], R[0][1]))
        az = math.atan2(-R[0][1], R[0][0])
        ax = math.atan2(-R[1][2], R[2][2])

        def rot():
            m.select(m.solids(), 1)
            return m.fm.InsertMoveCopyBody2(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, az, ay, ax, False, 1)
        m.feature(rot, "Move/Copy Body")
    if any(t):
        def move():
            m.select(m.solids(), 1)
            return m.fm.InsertMoveCopyBody2(t[0] * M, t[1] * M, t[2] * M, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, False, 1)
        m.feature(move, "Move/Copy Body")


def op_roundtrip(m, st):
    if st["format"] != "step":
        raise Unsupported("a %s file" % st["format"])
    path = os.path.join(m.ses.tmp, "roundtrip.step")
    if os.path.exists(path):
        os.remove(path)
    ok, (err, warn) = outcall(m.ext, "SaveAs3", [path, 0, swSaveAsOptions_Silent | swSaveAsOptions_Copy, NULLDISP,
                                                 NULLDISP], [pythoncom.VT_I4, pythoncom.VT_I4])
    if not ok or err or not os.path.exists(path):
        raise Refused("Save As STEP: %s" % m.ses.enum_name("swFileSaveError_e", err))
    m.close()
    imp = safe(lambda: m.sw.GetImportFileData(path))
    doc, (err,) = outcall(m.sw, "LoadFile4", [path, "r", imp if imp is not None else NULLDISP], [pythoncom.VT_I4])
    if doc is None:
        raise Refused("Open STEP: %s" % m.ses.enum_name("swFileLoadError_e", err))
    m.attach(doc)
    m.feats = {}


def op_measure(m, st, asked):
    sols = m.solids()
    shared = []                     # the volume the two bodies share, once it is worked out

    def common_volume():
        if not shared:
            a, b = sols
            r, (err,) = outcall(g(a, "Copy"), "Operations2", [SWBODYINTERSECT, g(b, "Copy")], [pythoncom.VT_I4])
            common = list(r or [])
            if err and err != swBodyOperationNoIntersect and not common:
                raise Refused("Intersect: %s" % m.ses.enum_name("swBodyOperationError_e", err))
            shared.append(m.mass(common).Volume / M ** 3 if common else 0.0)
        return shared[0]
    for what in st["what"]:
        if what == "inertia":
            hits = [b for b in sols if str(b.Name) == m.sw_name(st.get("body"))]
            if not hits and len(sols) == 1:
                hits = sols
            if len(hits) != 1:
                raise Refused("Mass Properties: no body %s among %d bodies" % (st.get("body"), len(sols)))
            mp = m.mass(hits)
            k = mp.Volume / mp.Mass / M ** 5            # kg m^2 at SOLIDWORKS' density -> mm^5 at density 1
            i = list(mp.GetMomentOfInertia(0))           # about the centre of mass, along the model axes
            asked.update(ixx=i[0] * k, iyy=i[4] * k, izz=i[8] * k, pxy=i[1] * k, pyz=i[5] * k, pzx=i[6] * k)
        elif what in ("interference", "clearance"):
            if len(sols) != 2:
                raise Refused("%s between %d bodies" % (what, len(sols)))
            if what == "interference":
                asked[what] = common_volume()
            elif common_volume() > 0:
                # bodies that overlap are 0 apart; ClosestDistance measures between their faces, and those need not
                # meet (a ball inside a void it overfills)
                asked[what] = 0.0
            else:
                d, _ = outcall(m.doc, "ClosestDistance", sols, [pythoncom.VT_VARIANT, pythoncom.VT_VARIANT])
                if d is None or d < 0:
                    raise Refused("Measure: no distance between the bodies")
                asked[what] = d / M
        else:
            raise Unsupported("a measure of %r" % what)


OPS = {"box": op_box, "cylinder": op_cylinder, "cone": op_cone, "sphere": op_sphere, "torus": op_torus,
       "fillet": op_fillet, "chamfer": op_chamfer, "shell": op_shell, "offset_face": op_offset_face,
       "move_face": op_move_face, "delete_face": op_delete_face, "draft": op_draft,
       "pattern_linear": op_pattern_linear, "pattern_circular": op_pattern_circular, "mirror": op_mirror,
       "split": op_split, "extrude": op_extrude, "revolve": op_revolve, "sweep": op_sweep, "loft": op_loft,
       "hole": op_hole, "scale": op_scale, "vertex_chamfer": op_vertex_chamfer, "move": op_move,
       "roundtrip": op_roundtrip}


def build(m, steps, stages):
    asked, vols = {}, []
    for st in steps:
        op = st["op"]
        if op == "measure":
            op_measure(m, st, asked)
        elif op in OPS:
            OPS[op](m, st)
        else:
            raise Unsupported("no SOLIDWORKS command for %r" % op)
        if stages:
            vols.append(m.total_volume())
    return asked, vols


def observe(m):
    sols = m.solids()
    obs = {"status": "built", "bodies": len(sols)}
    if not sols:
        obs["volume"] = 0.0
        return obs
    mp = m.mass(sols)
    obs["volume"] = mp.Volume / M ** 3
    obs["area"] = mp.SurfaceArea / M ** 2
    obs["centroid"] = [c / M for c in list(mp.CenterOfMass)[:3]]
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    for b in sols:
        for k in range(3):
            for s in (-1.0, 1.0):
                v = [0.0, 0.0, 0.0]
                v[k] = s
                ok, q = outcall(b, "GetExtremePoint", v, [pythoncom.VT_R8] * 3)
                if not ok:
                    lo = None
                    break
                lo[k], hi[k] = min(lo[k], q[k] / M), max(hi[k], q[k] / M)
            if lo is None:
                break
        if lo is None:
            break
    if lo is not None:
        obs["bbox"] = {"min": lo, "max": hi}
    obs["valid"] = all((g(g(b, "Check3"), "Count") or 0) == 0 for b in sols)
    return obs


def item(ses, job):
    m = None
    step = "making the item's part"
    try:
        m = Model(ses)
        step = "building the item"
        asked, vols = build(m, job["build"], job.get("stages"))
        step = "measuring the result"
        obs = observe(m)
        if job.get("stages"):
            obs["stage_volumes"] = vols
        if asked:
            obs["measures"] = asked
    except Unsupported as e:
        obs = {"status": "unsupported", "message": str(e)}
    except Refused as e:
        obs = {"status": "refused", "message": str(e)}
    except pywintypes.com_error as e:
        obs = {"status": "crash", "message": "COM error %s: %s" % (e.hresult, e.excepinfo[2] if e.excepinfo and
                                                                   e.excepinfo[2] else e.strerror)}
        if e.hresult in DEAD or gone(ses):
            obs["sw_dead"] = True
    except Exception:
        if gone(ses):
            obs = {"status": "crash", "message": "SOLIDWORKS quit while %s" % step, "sw_dead": True}
        else:
            obs = {"status": "crash", "message": "adapter error: " + traceback.format_exc()[-600:]}
    finally:
        if m is not None:
            try:
                m.close()
            except Exception:
                pass
    # anything left open by this item (a document the STEP import opened, say) is closed too
    for title in list(ses.mine):
        safe(lambda: ses.sw.CloseDoc(title))
        ses.note(title, False)
    obs["id"] = job["id"]               # messages are made fit to publish by the runner
    return obs


def list_docs():
    """For the runner, from a process of its own: the titles of the documents open in the running SOLIDWORKS."""
    try:
        o = pythoncom.GetActiveObject("SldWorks.Application")
        sw = win32com.client.dynamic.Dispatch(o.QueryInterface(pythoncom.IID_IDispatch))
        print(json.dumps([str(g(d, "GetTitle")) for d in list(g(sw, "GetDocuments") or [])]))
    except pythoncom.com_error:
        print(json.dumps(None))


def main():
    if sys.argv[1:] == ["--docs"]:
        return list_docs()
    out = sys.stdout
    sys.stdout = sys.stderr                  # nothing but answers on the real standard output
    ses = None
    for line in sys.stdin:
        if not line.strip():
            continue
        job = json.loads(line)
        cmd = job.get("cmd", "item")
        try:
            if cmd == "hello":
                ses = Session(bool(job.get("start")), job.get("progid") or "SldWorks.Application", job.get("own_file"))
                left = job.get("adopt") or {}
                if left.get("pid") == ses.pid:       # left open in this SOLIDWORKS by a worker that died: closed
                    for title in left.get("titles") or []:
                        if title in ses.docs():
                            safe(lambda: ses.sw.CloseDoc(title))
                major = int(str(g(ses.sw, "RevisionNumber")).split(".")[0])
                ans = {"ok": True, "version": ses.version(), "pid": ses.pid, "docs": ses.docs(),
                       "progid": "SldWorks.Application.%d" % major}
            elif cmd == "docs":
                ans = {"ok": True, "docs": ses.docs(), "mine": sorted(ses.mine)}
            elif cmd == "setup":
                sw = ses.sw
                # CommandInProgress answers True whenever a program asks: it goes back to False, its state when no
                # program drives SOLIDWORKS
                ans = {"ok": True, "saved": {"FrameState": int(g(sw, "FrameState")), "CommandInProgress": False}}
                sw.FrameState = swWindowMinimized
                sw.CommandInProgress = True
            elif cmd == "restore":
                saved = job["saved"]
                ses.sw.CommandInProgress = bool(saved["CommandInProgress"])
                ses.sw.FrameState = int(saved["FrameState"])
                ans = {"ok": True}
            elif cmd == "exit_sw":
                if [d for d in ses.docs() if d not in ses.mine]:
                    ans = {"ok": False, "error": "SOLIDWORKS holds documents this adapter did not open"}
                else:
                    for d in ses.docs():
                        safe(lambda: ses.sw.CloseDoc(d))
                    ses.sw.ExitApp()
                    ans = {"ok": True}
            elif cmd == "quit":
                break
            else:
                others = [d for d in ses.docs() if d not in ses.mine]
                if others:
                    ans = {"stop": "SOLIDWORKS holds %d documents this adapter did not open" % len(others)}
                else:
                    ans = item(ses, job)
        except pywintypes.com_error as e:
            ans = {"ok": False, "error": "COM error %s" % e.hresult, "sw_dead": e.hresult in DEAD or gone(ses)}
        except Exception as e:
            ans = {"ok": False, "error": "%s: %s" % (type(e).__name__, e), "sw_dead": gone(ses)}
        out.write(json.dumps(ans) + "\n")
        out.flush()
    if ses is not None:
        shutil.rmtree(ses.tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
