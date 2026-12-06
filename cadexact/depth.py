"""How deep each family is built.

The corpus has a budget of 10,000 items, and it is not spent evenly. A family where
programs fail gets more of it, along the axes where they fail: the rungs of its ladder,
the three sizes, and the placements.

  depth 0   the first case in four placements; every other case once, the placements
            taken in turn; ladder rungs away from the tolerance at size 1 only
  depth 1   every case in all four placements
  depth 2   and every ladder rung at every size
  depth 3   and eight more rungs, and two more placements (six in all)

A family's depth is a judgement about the mathematics: how singular the configuration is
(a self-crossing or pinching intersection curve, a tangency along a curve, a face or wall
that vanishes, two features that meet). Depth never changes an expected value or a class,
and a family's depth is not raised because one program fails it.

Depth is also a judgement about what a repeat is worth. More placements and sizes of one
boolean between two primitives ask the same question again; a round, a chamfer, a
hollowing or a draft applied to faces that an earlier feature made asks a new one. Since
0.5.0 the largest intersection, seam and contact families are therefore built one level
shallower than before (every case is still there, in fewer placements and sizes), and the
items that frees go to the chain.* families. Two families stay at depth 3, the two curves
that pass through a self-crossing: isect.viviani and isect.cyl_offset.
"""

DEPTH = {
    # intersections whose curve changes shape at the swept value
    "isect.cyl_ratio": 2,
    "isect.cyl_offset": 3,
    "isect.cyl_angle": 2,
    "isect.viviani": 3,
    "isect.cone_ball": 1,
    "isect.torus_plane": 2,
    "bool.steinmetz": 2,
    "bool.steinmetz3": 2,
    "bool.lens": 2,
    # cuts through seams and poles
    "seam.pole_notch": 2,
    "seam.torus_meridian": 2,
    "seam.slot_cyl": 1,
    # two surfaces tangent along a whole circle, or a section curve that crosses itself
    "isect.villarceau": 1,
    "isect.sphere_torus": 0,
    "isect.torus_cyl": 0,
    "isect.cone_inball": 0,
    "isect.ball_bore": 0,
    "isect.cone_cyl": 0,
    # blends, offsets and drafts at the limit where a face or a wall vanishes
    "blend.fillet_all": 2,
    "blend.fillet_edges": 2,
    "blend.fillet_rim": 1,
    "blend.chamfer_edge": 1,
    "blend.chamfer_rim": 1,
    "offset.shell_box": 2,
    "offset.shell_sphere": 2,
    "offset.shell_cylinder": 1,
    "offset.face": 1,
    "draft.box": 2,
    # two features that meet
    "combo.fillet_shell": 2,
    "combo.hole_shell": 2,
    "combo.draft_hole": 2,
    "combo.fillet_hole": 2,
    "combo.cross_holes": 1,
    # features applied one after another, each to faces the one before made
    "chain.cup": 2,
    "chain.chamfer_cap": 2,
    "chain.cone_cap": 2,
    "chain.boss": 2,
    "chain.tray": 2,
    "chain.crown": 2,
    "chain.draft_tub": 2,
    "chain.pocket": 2,
    "chain.flange": 2,
    "chain.cone_boss": 2,
    "chain.mirror_tray": 2,
    # coincidence and tangency between bodies
    "contact.wall": 1,
    "contact.boss": 2,
    "contact.flush": 2,
    "contact.edge": 2,
    "contact.void": 1,
    "contact.coaxial": 1,
    "contact.ball": 1,
    "contact.torus_stack": 0,
    "contact.cyl_parallel": 0,
    "contact.apex": 1,
    "contact.ball_in_ball": 0,
    "bool.napkin": 1,
    "bool.cap": 1,
    "bool.torus_half": 1,
    "pattern.linear": 1,
    "pattern.circular": 1,
    "pattern.mirror": 1,
    "pattern.split": 1,
    "pattern.ring_touch": 2,
    # a sketch moved until its swept surface closes on itself or on its axis
    "sketch.taper": 1,
    "sketch.revolve_axis": 1,
    "sketch.sweep_bend": 1,
    # faces carried over to a more general surface, deleted, or moved
    "edit.scale": 1,
    "edit.delete_face": 1,
    "edit.move_face": 1,
    # a tensor: every placement asks for six different numbers
    "mass.inertia": 1,
    # two bodies whose shortest distance is reached on a whole curve or a whole surface
    "asm.socket": 1,
    "asm.links": 1,
}
