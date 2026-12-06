# Results

Each file here is what one program did on the corpus: raw observations, no verdicts.
Judge them with today's corpus:

```
python -m cadexact.judge results/solidcraft-0.57.0.jsonl results/freecad-1.1.4.jsonl
python -m cadexact.history results/solidcraft-*.jsonl
```

The numbers below are those commands' output on corpus 0.5.0 (9,992 items, 9,853 scored).

| | SolidCraft 0.57.0 | FreeCAD 1.1.4 |
|---|---|---|
| scored items the adapter could express | 9,853 | 9,696 |
| pass | 8,686 (88.2%) | 7,609 (78.5%) |
| **defects** | 175 | 1,425 |
| a wrong body | 5 | 647 |
| a body the program's own check rejects, or that it cannot measure | 63 | 560 |
| the right body with a wrong number reported for it | 103 | 215 |
| no answer in 120 s | 4 | 3 |
| **capability gaps**: a valid request refused, or nothing built | 992 | 662 |
| skipped: no command for the step | 0 | 157 |
| area agrees, on exact results | 4,698 of 4,702 | 4,681 of 4,681 |
| centre of mass agrees | 1,277 of 1,281 | 1,301 of 1,336 |
| bounding box agrees | 2,530 of 2,536 | 2,200 of 2,556 |
| exported mesh volume agrees | 4,396 of 4,396 (0.55.0) | 539 of 539 |
| exported mesh is closed | 4,148 of 4,222 (0.55.0) | 426 of 438 |
| volume digits reproduced, median | 15 | 15 |

This is not a ranking. The two adapters do not exercise the same things (see the notes),
and both were written by the corpus's author. Times are not given: the runs shared one
machine, and a time measured that way says little.

The mesh rows for SolidCraft are from the 0.55.0 run, on the items kept from corpus
0.4.0. No run exported meshes for the feature chains.

A refusal is a pass where the mathematics allows it and a gap where it does not. Of
SolidCraft's 1,983 refusals, 960 are passes (852 of features thinner than the tolerance,
36 of contacts along a line or at a point, 40 of results that are empty, 32 of requests
with no solid answer), 987 are gaps, and 36 are on unscored convention items.

## Eleven SolidCraft releases

Every results file is judged with today's corpus, so a row changes only when the program
does.

| version | asked | pass | | defects | wrong | invalid-body | mismeasured | hang | crash | gaps | skipped |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.57.0 | 9,853 | 8,686 | 88.2% | 175 | 5 | 63 | 103 | 4 | 0 | 992 | 0 |
| 0.56.0 | 9,853 | 8,685 | 88.1% | 175 | 5 | 63 | 103 | 4 | 0 | 993 | 0 |
| 0.55.0 | 9,853 | 8,682 | 88.1% | 177 | 5 | 65 | 103 | 4 | 0 | 994 | 0 |
| 0.54.1 | 9,853 | 8,689 | 88.2% | 168 | 35 | 18 | 111 | 4 | 0 | 996 | 0 |
| 0.54.0 | 9,853 | 8,689 | 88.2% | 168 | 35 | 18 | 111 | 4 | 0 | 996 | 0 |
| 0.53.0 | 9,836 | 8,604 | 87.5% | 151 | 34 | 3 | 111 | 3 | 0 | 1,081 | 17 |
| 0.52.0 | 9,836 | 8,483 | 86.2% | 158 | 43 | 2 | 109 | 4 | 0 | 1,195 | 17 |
| 0.51.2 | 9,764 | 8,408 | 86.1% | 152 | 41 | 2 | 103 | 6 | 0 | 1,204 | 89 |
| 0.51.1 | 9,764 | 8,373 | 85.8% | 150 | 41 | 2 | 103 | 4 | 0 | 1,241 | 89 |
| 0.51.0 | 9,764 | 8,373 | 85.8% | 150 | 41 | 2 | 103 | 4 | 0 | 1,241 | 89 |
| 0.50.0 | 9,768 | 8,071 | 82.6% | 192 | 65 | 1 | 101 | 25 | 0 | 1,505 | 85 |

"Asked" leaves out the items a version has no command for (skipped). Passes by subsystem:

| subsystem | 0.50.0 | 0.51.0 | 0.51.1 | 0.51.2 | 0.52.0 | 0.53.0 | 0.54.0 | 0.54.1 | 0.55.0 | 0.56.0 | 0.57.0 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| assembly | 227/296 | 239/296 | 239/296 | 240/296 | 242/296 | 239/296 | 242/296 | 242/296 | 242/296 | 242/296 | 242/296 |
| blend | 356/404 | 364/404 | 364/404 | 364/404 | 364/404 | 363/404 | 361/404 | 361/404 | 372/404 | 373/404 | 373/404 |
| boolean | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 |
| chain | 2259/2868 | 2388/2868 | 2388/2868 | 2388/2868 | 2388/2868 | 2416/2868 | 2475/2868 | 2475/2868 | 2475/2868 | 2475/2868 | 2475/2868 |
| contact | 829/915 | 843/915 | 843/915 | 851/915 | 845/915 | 854/915 | 844/915 | 844/915 | 842/915 | 842/915 | 844/915 |
| draft | 40/76 | 51/76 | 51/76 | 51/76 | 51/76 | 51/76 | 51/76 | 51/76 | 51/76 | 51/76 | 51/76 |
| edit | 154/161 | 154/157 | 154/157 | 154/157 | 214/229 | 214/229 | 228/246 | 228/246 | 228/246 | 228/246 | 228/246 |
| exchange | 80/91 | 84/91 | 84/91 | 85/91 | 85/91 | 83/91 | 83/91 | 83/91 | 82/91 | 84/91 | 84/91 |
| feature | 53/60 | 56/60 | 56/60 | 56/60 | 56/60 | 56/60 | 56/60 | 56/60 | 56/60 | 56/60 | 54/60 |
| interaction | 1033/1204 | 1084/1204 | 1084/1204 | 1084/1204 | 1096/1204 | 1104/1204 | 1121/1204 | 1121/1204 | 1121/1204 | 1122/1204 | 1123/1204 |
| intersection | 1656/1979 | 1705/1979 | 1705/1979 | 1720/1979 | 1723/1979 | 1802/1979 | 1802/1979 | 1802/1979 | 1787/1979 | 1786/1979 | 1786/1979 |
| mass | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 |
| offset | 208/256 | 212/256 | 212/256 | 212/256 | 212/256 | 212/256 | 212/256 | 212/256 | 212/256 | 212/256 | 212/256 |
| pattern | 280/320 | 291/320 | 291/320 | 300/320 | 300/320 | 300/320 | 301/320 | 301/320 | 301/320 | 301/320 | 301/320 |
| primitive | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 |
| seam | 368/428 | 372/428 | 372/428 | 372/428 | 376/428 | 376/428 | 376/428 | 376/428 | 376/428 | 376/428 | 376/428 |
| sketch | 401/507 | 403/507 | 403/507 | 404/507 | 404/507 | 407/507 | 410/507 | 410/507 | 410/507 | 410/507 | 410/507 |
| validation | 13/13 | 13/13 | 13/13 | 13/13 | 13/13 | 13/13 | 13/13 | 13/13 | 13/13 | 13/13 | 13/13 |

Items that changed sides from one release to the next:

| from | to | stop passing | start passing |
|---|---|---|---|
| 0.50.0 | 0.51.0 | 83 | 388 |
| 0.51.0 | 0.51.1 | 0 | 0 |
| 0.51.1 | 0.51.2 | 1 | 36 |
| 0.51.2 | 0.52.0 | 7 | 22 |
| 0.52.0 | 0.53.0 | 26 | 147 |
| 0.53.0 | 0.54.0 | 18 | 89 |
| 0.54.0 | 0.54.1 | 0 | 0 |
| 0.54.1 | 0.55.0 | 36 | 29 |
| 0.55.0 | 0.56.0 | 2 | 5 |
| 0.56.0 | 0.57.0 | 5 | 6 |

`python -m cadexact.history` lists them by family, with what each item did before and
after. Between 0.54.1 and 0.55.0 the wrong bodies fall from 35 to 5 and the bodies the
program's own check rejects rise from 18 to 65. Between 0.56.0 and 0.57.0 five items
that were built are refused: a draft and a hole together (2), a counterbore as deep as
its through hole (2) and two cubes that overlap along a bar 0.00002 wide (1).

Every item that got no answer in 120 s was run again, two processes at a time, and the
second observation replaced the first. The first pass ran with more processes on a
machine that was also building, and many of its timeouts were the load: 0.50.0 went from
51 to 26, 0.56.0 from 13 to 4. 0.57.0 was run three at a time; its 4 timeouts timed out
again. The hang column counts the scored items that were left.

## What the runs say about the corpus

- **No disputes.** There is no scored item on which SolidCraft 0.57.0 and FreeCAD 1.1.4
  give the same volume and the corpus calls it wrong.
- **Area and centre of mass.** These closed forms are derived by hand and not otherwise
  cross-checked (DESIGN.md §11). SolidCraft reproduces the area on all but 4 of 4,702
  exact results and the centre of mass on all but 4 of 1,281; FreeCAD reproduces the area
  on all 4,681. That is evidence, not proof.
- **Earlier runs corrected the corpus five times**, each for a reason that holds whatever
  any program does: the `far` placement no longer scales with the part; "small feature"
  cases are not built where they shrink to one tolerance while classed `regular`; a round
  larger than its face and a block with a negative height are `convention`, not
  `invalid`; area is not compared inside tolerance, where it is discontinuous; in eight
  families the ladder's gap is an absolute length, as DESIGN.md §6 says, not one scaled
  with the part.
- **This run added one.** A taper whose walls meet below the asked height closes to a
  pyramid, which is a solid; whether it answers the request is a judgement. A disc swept
  along a path that bends tighter than its radius passes over a set of points that is a
  solid, with no closed-form volume here. Both were classed `invalid`, which is for
  requests with no solid at all. The 4 items are now `convention` and are not scored.
  No expected value was changed.

## What they say about the programs

Families are named as in `corpus/manifest.json`.

**SolidCraft 0.57.0**

- **Moments of inertia: 13 of 88.** The program computes them from its tessellation. On
  most bodies each moment is off by about 1 part in 10,000, more than the band allows; in
  the far placements the numbers are of size 1e9 and some moments are negative.
- **Two bodies: 242 of 296.** The distance between two bodies that touch along a line (a
  cylinder on a plate, two parallel cylinders) comes back as about 0.002 for a part of
  size 20, measured on the meshes, where it is 0 or the gap (23). A ball 1 too large for
  its socket is reported 1 clear of it, not overlapping (3). One each of `asm.balls` and
  `asm.ball_plate` reports a wrong number. The interference check leaves 26 pairs
  unchecked.
- **Bodies it builds and cannot measure, or that fail its own check (63)**:
  `chain.cup` (9); profiles turned about an axis they nearly touch (9); a cone's apex
  just inside a block (8); thin lenses (6); `chain.crown` (5); Viviani cuts (4);
  `chain.tray` (4); `bool.steinmetz` (3); `chain.cone_cap` (3); and 12 in nine other
  families.
- **Wrong bodies (5)**: two parallel cylinders that overlap (3), one coaxial cut, and one
  body through a STEP round trip.
- **No answer in 120 s (4)**: `chain.crown` (3) and a sphere against a torus (1).
- **Capability gaps (992)**, the largest groups: `chain.chamfer_cap` (101); a tapered
  extrusion (66); two cylinders of nearly equal radius crossing (65); `chain.draft_tub`
  (60); `chain.crown` (47); `chain.tray` (42); a notch at a sphere's pole (32); Viviani's
  curve (31); shells of a box (28); holes in a shell (28); every edge rounded (27);
  `chain.cone_boss` (25); drafts of a box (25); a draft and a hole together (24).
- Every non-manifold contact (205), every empty result (66), every request with no solid
  answer (32), every primitive (69) and all but 27 of 2,376 sub-tolerance items pass.

**FreeCAD 1.1.4**

- **A reported volume that is not the body's (215).** Where two cylinders of nearly equal
  radius cross, the volume the program reports is off while its own mesh of the same body
  has the expected volume (164); the same on crossed holes (27).
- **Wrong bodies (647)**: Villarceau cuts (140), offset cylinders (137), Viviani cuts
  (126), crossed holes (90), bodies stretched by unequal factors (52), and smaller groups
  on slots, pole notches and torus meridians. On bodies with a sphere or a torus the
  program's mesh at the chord the check needs often does not finish in the time limit, so
  "wrong" there means the reported volume, with the body unconfirmed.
- **Invalid bodies (560)**: `chain.tray` (94), `chain.chamfer_cap` (74),
  `chain.draft_tub` (72), a draft and a hole together (69), Viviani's curve (64), notches
  at a sphere's pole (32), a torus cut along a meridian (24), a round and a shell
  together (24).
- **No answer in 120 s (3)**: `chain.cone_boss`.
- **Capability gaps (662)**, the largest groups: `chain.mirror_tray` (96), `chain.crown`
  (84), `chain.cone_cap` (72), `chain.tray` (72), `chain.cup` (60), a tapered extrusion
  (52), `chain.pocket` (48), `chain.boss` (40), holes in a shell (36).
- **Two bodies: 280 of 296**: a ball that overlaps its socket by a hair is reported as
  sharing the whole ball (14); linked rings that touch are reported as sharing a volume
  (2).
- Booleans, features, primitives and validation are clean, and so are all but 2 of 320
  patterns and all but 2 of 915 contacts.
- Bounding boxes disagree on 356 exact bodies: the box it reports is not tight.

## Notes on the adapters

- `adapters/solidcraft.py` drives the command-line tool, one process per item, and also
  records stage volumes and an OBJ mesh at a chord of 1e-4 of the body's size. A round
  trip is `run --out part.step`, then `eval part.step`. Inertia is read from
  `assembly.mass_properties` and converted to density 1 and to the corpus's sign for the
  products; interference and clearance from `inspect.interference` and
  `inspect.clearance`. A pair the program leaves unchecked is reported as refused, with
  its reason. A command a version does not have is recorded as unsupported, and the item
  is skipped for that version.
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
  of the body's size, with 90 s allowed.
- Each file joins two runs of one program: the items kept from corpus 0.4.0, and the
  feature chains added in 0.5.0. All were run on Windows 11 with a limit of 120 s per
  item, several processes at a time, on a machine that other work shared.
