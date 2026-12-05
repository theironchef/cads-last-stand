# Results

Each file here is what one program did on the corpus: raw observations, no verdicts.
Judge them with today's corpus:

```
python -m cadexact.judge results/solidcraft-0.55.0.jsonl results/freecad-1.1.4.jsonl
```

The numbers below are that command's output on corpus 0.1.0 (665 items, 650 scored).

| | SolidCraft 0.55.0 | FreeCAD 1.1.4 |
|---|---|---|
| scored items the adapter could express | 650 | 627 |
| pass | 612 | 591 |
| **defects**: a wrong body, a body the program's own check rejects, a crash or a hang | 3 | 21 |
| **capability gaps**: a valid request refused | 35 | 15 |
| skipped: no command for the step | 0 | 23 (`offset_face`) |
| area agrees, on exact results | 464 of 464 | 467 of 467 |
| centre of mass agrees | 251 of 251 | 252 of 253 |
| exported mesh volume agrees | 527 of 527 | not measured |
| exported mesh is closed | 447 of 452 | not measured |
| volume digits reproduced, median | 15 | 15 |
| time inside the program, all items | about 600 s (with stages and meshes) | about 24 s |

This is not a ranking. The two adapters do not exercise the same things (see the notes),
they were written by the corpus's author, and 665 items in 37 families is a first cut.

## What the two runs say about the corpus

- **No disputes.** There is no item on which the two programs agree with each other and
  not with the corpus.
- **Area and centre of mass.** These closed forms are derived by hand and not otherwise
  cross-checked (DESIGN.md §11). Two unrelated kernels reproduce them on every exact
  result but one. That is evidence, not proof.
- **The run corrected the corpus four times**, each for a reason that holds whatever any
  program does:
  1. the `far` placement was scaled with the part and reached 100 km; it is now fixed at
     100 to 200 m and every item is checked against the 1000 m size box;
  2. four "small feature" cases shrank to one tolerance at the smallest size while still
     classed `regular`; they are no longer built at that size;
  3. a round larger than its face, and a block with a negative height, were classed
     `invalid`. Both have a reasonable reading (the round runs off the face and is
     trimmed; the block extends downward), so they are now `convention`;
  4. area was compared inside tolerance, where it is discontinuous; it no longer is.

  No expected value was changed.

## What they say about the programs

**SolidCraft 0.55.0**

- Defects (3): bodies it builds and then cannot measure, all tiny and far from the
  origin: a boss of radius 0.0005 on a turned, far block; two crossing cylinders of radius
  0.005 at the far placement; a lens 2e-5 deep.
- Capability gaps (35), in groups: a shell or face offset that leaves a cavity or slab of
  0.02 mm or less is refused as "no room" (9); a draft to an apex or ridge, or to within
  2e-5 of one (6); all twelve edges rounded to the largest radius (4) and two more just
  short of it; round-then-hollow and hollow-then-round (4); a boss overhanging an edge by
  2e-5 (3); a pocket 2e-5 short of a face (3); a split 2e-5 from a face (2); two cubes
  overlapping by 2e-5 (1); a lens 2e-5 deep at the largest size (1).
- All 104 sub-tolerance items, all 21 non-manifold contacts, all 24 requests with no
  solid answer, and every exactly tangent or coincident contact pass. The contact gaps
  sit at twice the tolerance, not at it.

- Five exported meshes are not closed, all on bodies with a feature 2e-5 across.

**FreeCAD 1.1.4**

- Defects (21): a request past its limit is built anyway, as an invalid body or a
  plausible-looking one: a shell thicker than the body (9), a round larger than fits (1);
  round-then-hollow with walls at least as thick as the round returns an invalid body
  (6); all twelve edges rounded to the largest radius reports success and returns the
  block unrounded (1); drafts to a ridge (2); one thin cup; one shell at tolerance.
- Capability gaps (15): rounds and drafts at their limits.
- Contact (150 of 150), intersection (99 of 99), pattern and primitive are clean.
- Bounding boxes disagree on 17 curved bodies: the box it reports is not tight.

## Notes on the adapters

- `adapters/solidcraft.py` drives the command-line tool, one process per item, and also
  records stage volumes and an OBJ mesh at a chord of 1e-4 of the body's size.
- `adapters/freecad.py` runs `freecadcmd`, one process per item, on the Part module and
  PartDesign's Draft. The Part workbench has no pattern command, so the adapter repeats
  the patterned feature's boolean with moved copies of its tool: for FreeCAD the
  `pattern` rows test booleans, not a pattern feature. It has no command to move one
  face, so `offset_face` is skipped. Split is two intersections with half-spaces.
- Both were run on Windows 11 with 6 processes at a time and a limit of 120 s per step.
