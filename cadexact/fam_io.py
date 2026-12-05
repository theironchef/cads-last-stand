"""Bodies written to a file and read back.

A file exchange has an exact answer too: the body that comes back is the body that went
in. Each item here takes a body another family builds, with that family's own expected
values, and adds one step: every body is written to one STEP file, the model is thrown
away, and the file is read back. The bodies chosen are the ones a file format finds hard:
seams and poles, an apex, faces that meet along a tangency, intersection curves with no
simple form, a void, two bodies, and surfaces a stretch turned into something more general.

This module must be imported after the families it draws on.
"""
from fractions import Fraction as Q

from .exact import parse
from .fam_base import FAMILIES, family, SC3
from .item import Core

ROUNDTRIP = {"op": "roundtrip", "format": "step"}

# (family, the first of its cases with these parameter values)
PICKS = [
    ("prim.torus", "R=30,r=8"),
    ("sketch.revolve_axis", "shape=tri,g=0"),            # a cone turned from a triangle, with its apex
    ("sketch.revolve_axis", "shape=half,g=0"),           # a ball turned from a half disc
    ("bool.steinmetz", "mode=intersect"),
    ("bool.steinmetz3", ""),
    ("bool.napkin", "R=5,r=3"),
    ("bool.lens", "mode=intersect,g=-10"),
    ("bool.cap", "R=10,h=10"),
    ("bool.torus_half", "R=30,r=8"),
    ("isect.viviani", "mode=intersect,g=0"),             # the edge crosses itself
    ("isect.villarceau", "g=-0.01"),
    ("isect.cone_ball", "R=20"),
    ("isect.torus_plane", "g=-0.01"),
    ("isect.sphere_torus", "at=inner,mode=join,g=6"),
    ("isect.torus_cyl", "at=outer,mode=cut,g=6"),
    ("isect.cone_cyl", "mode=cut,g=6"),
    ("isect.cyl_ratio", "mode=cut,dr=-0.01"),
    ("isect.cyl_angle", "mode=intersect,cos=0.6"),
    ("seam.pole_notch", "dir=+x,g=-0.01"),
    ("seam.torus_meridian", "dir=+x,g=-0.01"),
    ("seam.slot_cyl", "dir=+x,g=-0.01"),
    ("blend.fillet_all", "rho=3"),
    ("blend.fillet_rim", "rho=2"),
    ("combo.fillet_shell", "order=fillet_shell"),
    ("combo.draft_hole", "order=hole_draft"),
    ("offset.shell_sphere", "t=1"),                      # a void
    ("isect.ball_bore", "mode=void,g=-2"),               # two bodies
    ("pattern.split", "eps=12.5"),                       # two bodies that share a face
    ("pattern.circular", "n=4"),
    ("sketch.sweep", "kind=s"),
    ("sketch.loft", "kind=oblique"),
    ("sketch.loft", "kind=pyramid"),
    ("sketch.revolve", "shape=tube,angle=90"),
    ("edit.scale", "shape=ball,sz=1.25,cut=no"),         # a spheroid
    ("edit.scale", "shape=torus,sz=2,cut=no"),
    ("draft.box", "s=0.05"),
    ("feature.hole", "kind=countersink"),
    ("combo.cross_holes", "sweep=ratio,g=0"),
]


def _source(of, where):
    fam = next(f for f in FAMILIES if f["name"] == of)
    want = dict(kv.split("=") for kv in where.split(",")) if where else {}
    for case in fam["cases"]:
        if all(str(case.get(k)) == v for k, v in want.items()):
            return fam, case
    raise KeyError("%s has no case with %s" % (of, where))


def _cases():
    out = []
    for of, where in PICKS:
        _, case = _source(of, where)
        c = {"of": of, "where": where, "u": "1"}
        if case.get("_scales", SC3) != SC3:
            c["_scales"] = ["1"]
        out.append(c)
    return out


def _number(v):
    if isinstance(v, str):
        try:
            return parse(v)
        except (ValueError, ZeroDivisionError):
            return v
    return v


@family("io.step", "exchange", ["u"], _cases(),
        "A body another family builds, written to a STEP file and read back. The expected "
        "values are that family's: the body that comes back is the body that went in.")
def io_step(of, where, u):
    fam, case = _source(of, where)
    kw = {}
    for k, v in case.items():
        if k.startswith("_"):
            continue
        v = _number(v)
        kw[k] = v * u if (k in fam["lengths"] and isinstance(v, Q)) else v
    src = fam["make"](**kw)
    if src.klass not in ("regular", "degenerate") or src.volume is None:
        raise RuntimeError("%s %s is not a body with one right answer" % (of, where))
    return Core("io.step", "exchange", dict(of=of, where=where, u=u), src.brief, src.build + [dict(ROUNDTRIP)],
                src.klass, ref=src.ref, volume=src.volume, area=src.area, centroid=src.centroid, bbox=src.bbox,
                bodies=src.bodies, stages=(src.stages + [src.stages[-1]]) if src.stages else None,
                traps=src.traps, deltas=src.deltas, numeric=src.numeric, root=src.root, area_hi=src.area_hi)
