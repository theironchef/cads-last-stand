# Results

Each file here is what one program did on the corpus: raw observations, no verdicts.
Judge them with today's corpus:

```
python -m cadexact.judge results/solidcraft-0.55.0.jsonl results/freecad-1.1.4.jsonl
```

The numbers below are that command's output on corpus 0.4.0 (9,967 items, 9,712 scored).

| | SolidCraft 0.55.0 | FreeCAD 1.1.4 |
|---|---|---|
| scored items the adapter could express | 9,712 | 9,555 |
| pass | 8,670 (89.3%) | 7,539 (78.9%) |
| **defects** | 165 | 1,819 |
| a wrong body | 14 | 902 |
| a body the program's own check rejects, or that it cannot measure | 44 | 389 |
| the right body with a wrong number reported for it | 103 | 528 |
| no answer in 120 s | 4 | 0 |
| **capability gaps**: a valid request refused, or nothing built | 877 | 197 |
| skipped: no command for the step | 0 | 157 |
| area agrees, on exact results | 5,041 of 5,045 | 4,892 of 4,904 |
| centre of mass agrees | 1,563 of 1,567 | 1,371 of 1,438 |
| bounding box agrees | 1,529 of 1,537 | 1,489 of 1,666 |
| exported mesh volume agrees | 6,241 of 6,241 | 539 of 539 |
| exported mesh is closed | 5,841 of 5,958 | 426 of 438 |
| volume digits reproduced, median | 15 | 14 |

This is not a ranking. The two adapters do not exercise the same things (see the notes),
and both were written by the corpus's author. Times are not given: the runs shared one
machine, and a time measured that way says little.

A refusal is a pass where the mathematics allows it and a gap where it does not. Of
SolidCraft's 1,787 refusals, 886 are passes (755 of features thinner than the tolerance,
59 of contacts along a line or at a point, 40 of results that are empty, 32 of requests
with no solid answer), 866 are gaps, and 35 are on unscored convention items.

## What the two runs say about the corpus

- **No disputes.** There is no scored item on which the two programs give the same
  volume and the corpus calls it wrong.
- **Area and centre of mass.** These closed forms are derived by hand and not otherwise
  cross-checked (DESIGN.md §11). SolidCraft reproduces the area on all but 4 of 5,045
  exact results and the centre of mass on all but 4 of 1,567. That is evidence, not
  proof.
- **Earlier runs corrected the corpus four times**, each for a reason that holds whatever
  any program does: the `far` placement no longer scales with the part; "small feature"
  cases are not built where they shrink to one tolerance while classed `regular`; a round
  larger than its face and a block with a negative height are `convention`, not
  `invalid`; area is not compared inside tolerance, where it is discontinuous. This run
  added one: in eight families the ladder's gap was scaled with the part, against
  DESIGN.md §6; it is now an absolute length everywhere. No expected value was changed.

## What they say about the programs

**SolidCraft 0.55.0**

- **Moments of inertia: 13 of 88.** The program computes them from its tessellation. On
  most bodies each moment is off by about 1 part in 10,000, more than the band allows; in
  the far placements the numbers are of size 1e9 and some moments are negative.
- **Two bodies: 242 of 296.** The distance between two bodies that touch along a line (a
  cylinder on a plate, two parallel cylinders) comes back as about 0.002 for a part of
  size 20, measured on the meshes, where it is 0 or the gap (23). A ball 1 too large for
  its socket is reported 1 clear of it, not overlapping (3). The interference check
  leaves 26 pairs unchecked, most of them the linked rings and the ball in its socket.
- **Bodies it builds and cannot measure, or that fail its own check (44)**: profiles
  turned about an axis they nearly touch (9); a cone's apex 1e-5 to 1e-4 into a block
  (8); lenses 2e-5 deep (5); Viviani cuts at one and two tolerances (4); crossing
  cylinders of radius 0.005 (3); a rim round 1e-5 short of full (3); and after a STEP
  round trip at the smallest size two bodies come back with a volume of −0.
- **Wrong bodies (14)**: two parallel cylinders that overlap, joined or intersected, give
  one cylinder's volume (8); a taper asked to cross itself builds (3), and so does a
  sweep tighter than its section (1), where there is no solid; a stretched torus changes
  volume through STEP (1); one coaxial cut comes back as two bodies.
- **No answer in 120 s (4)**: a sphere against the outside of a torus, 2e-5 apart, at the
  largest size.
- **Capability gaps (877)**, the largest groups: two cylinders of nearly equal radius
  crossing (169); a notch at a sphere's pole (84); a tapered extrusion closing to an apex,
  a ridge or a tip (66); a torus cut along a meridian (38); Viviani's curve (31); shells
  of a box and holes in a shell (56); every edge rounded (27); a cone against a ball
  (27); drafts to a ridge (25). In about 320 of them a boolean built a body, the program's
  own check refused it, and the program declined: a gap, not a defect.
- Every non-manifold contact (292), every empty result, every primitive and all but 24
  of 2,455 sub-tolerance items pass.
- 117 exported meshes of exact bodies are not closed, a quarter of them a hole touching a
  wall.

**FreeCAD 1.1.4**

- **A reported volume that is not the body's (528).** Where two cylinders of nearly equal
  radius cross, the volume the program reports is off by up to 0.05% while its own mesh
  of the same body has the expected volume (473); the same on crossed holes (31).
- **Wrong bodies (902).** 430 have a mesh whose volume is not the expected one either,
  so the body itself is wrong: crossed holes, offset cylinders, stretched bodies. 472
  could not be
  checked that way: on bodies with a sphere or a torus the program's mesh at the chord
  the check needs does not finish in the time limit, so "wrong" there means the reported
  volume, with the body unconfirmed.
- **Invalid bodies (389)**: notches at a sphere's pole, a draft and a hole together,
  Viviani's curve, a torus cut along a meridian, shells past their limit.
- **Stretching by unequal factors**: 52 of the stretched bodies have a wrong volume (a
  torus by 0.2%).
- **Two bodies**: a ball that overlaps its socket by a hair is reported as sharing the
  whole ball (14); linked rings that touch are reported as sharing a volume (2).
- Booleans, features and validation are clean, and so are all but 4 of 320 patterns and
  all but 28 of 1,314 contacts.
- Bounding boxes disagree on 177 exact bodies: the box it reports is not tight.

## Notes on the adapters

- `adapters/solidcraft.py` drives the command-line tool, one process per item, and also
  records stage volumes and an OBJ mesh at a chord of 1e-4 of the body's size. A round
  trip is `run --out part.step`, then `eval part.step`. Inertia is read from
  `assembly.mass_properties` and converted to density 1 and to the corpus's sign for the
  products; interference and clearance from `inspect.interference` and
  `inspect.clearance`. A pair the program leaves unchecked is reported as refused, with
  its reason.
- `adapters/freecad.py` runs `freecadcmd`, one process per item, on the Part module and
  PartDesign's Draft. Where the Part module has no command for a step the adapter
  composes it, and those rows test the commands named here, not a feature of their own:
  - `pattern_*`: the patterned feature's boolean repeated with moved copies of its tool;
  - `split`: two intersections with half-spaces;
  - `hole`: a cylinder cut, and a cone or a wider cylinder cut for the point, the
    countersink or the counterbore;
  - `sweep` of a ring section: the outer disc's sweep less the inner one's;
  - `scale` by unequal factors: `transformGeometry`; `delete_face`: `defeaturing`;
  - inertia from `MatrixOfInertia`, interference from the volume of `common`, clearance
    from `distToShape`.

  It has no command to move one face or to cut a corner by a plane, so `offset_face`,
  `move_face` and `vertex_chamfer` are skipped (157 items).
- FreeCAD's meshes were exported only for items first judged `wrong`, at a chord of 1e-5
  of the body's size, with 90 s allowed; 427 items on spheres and tori were not tried,
  and 45 did not finish.
- Both were run on Windows 11, 8 and 4 processes at a time, with a limit of 120 s per
  item. The FreeCAD and SolidCraft runs overlapped on one machine.
