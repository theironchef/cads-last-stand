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
"""

DEPTH = {
    # intersections whose curve changes shape at the swept value
    "isect.cyl_ratio": 3,
    "isect.cyl_offset": 3,
    "isect.cyl_angle": 2,
    "isect.viviani": 3,
    "isect.cone_ball": 2,
    "isect.torus_plane": 2,
    "bool.steinmetz": 2,
    "bool.steinmetz3": 2,
    "bool.lens": 2,
    # cuts through seams and poles
    "seam.pole_notch": 3,
    "seam.torus_meridian": 3,
    "seam.slot_cyl": 1,
    # two surfaces tangent along a whole circle, or a section curve that crosses itself
    "isect.villarceau": 2,
    "isect.sphere_torus": 1,
    "isect.torus_cyl": 1,
    "isect.cone_inball": 1,
    "isect.ball_bore": 1,
    "isect.cone_cyl": 1,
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
    "combo.cross_holes": 2,
    # coincidence and tangency between bodies
    "contact.wall": 1,
    "contact.boss": 2,
    "contact.flush": 2,
    "contact.edge": 2,
    "contact.void": 1,
    "contact.coaxial": 1,
    "contact.ball": 1,
    "contact.torus_stack": 1,
    "contact.cyl_parallel": 1,
    "contact.apex": 1,
    "contact.ball_in_ball": 1,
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
