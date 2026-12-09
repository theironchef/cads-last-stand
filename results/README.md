# Results

Each file here is what one program did on the corpus: raw observations, no verdicts.
Judge them with today's corpus:

```
python -m cadexact.judge results/solidcraft-0.59.0.jsonl results/freecad-1.1.4.jsonl
python -m cadexact.history results/solidcraft-*.jsonl
```

The numbers below are those commands' output on corpus 0.5.0 (9,992 items, 9,853 scored).

### What is reported, and why there is no pass rate

A program may decline a request that mathematics lets it decline. A single pass rate
counts those refusals as passes, so it rewards declining and it moves with where the
tolerance is put: of the 8,686 "passes" this page used to give SolidCraft 0.57.0, 960
were refusals. The items are reported in three groups instead (`cadexact/metrics.py`):

- **Must build** (`regular` and `degenerate`): a solid exists and the only right answer
  is that solid. Each item is **built exactly**, or is a **gap** (a valid request refused,
  or nothing usable built), or is a **defect**. The three add up to the group.
- **Must refuse** (`invalid`): no solid answer exists; refusing is the only right answer.
- **More than one right answer** (`subtol`, `nonmanifold`, `empty`): the program may
  build it, merge a sliver away, split the bodies or refuse. What it chose is shown and
  **not scored**. Only a defect counts against it.

A **defect** is a wrong body, a body the program's own check rejects, the right body with
a wrong number reported for it, a crash, or no answer in 120 s. No refusal can hide one.
Its rate is over every scored item the program was asked.

### The two programs on the same items

Only these figures compare like with like: both programs, on the 9,696 scored items that
both adapters can express.

| | SolidCraft 0.59.0 | FreeCAD 1.1.4 |
|---|---|---|
| must-build items asked | 7,077 | 7,077 |
| **built exactly** | 6,181 (87.3%) | 5,374 (75.9%) |
| the same, every family weighing the same | 89.2% | 87.8% |
| **gaps**: valid request refused, or nothing usable built | 828 (11.7%) | 645 (9.1%) |
| defects among them | 68 (1.0%) | 1,058 (14.9%) |
| must-refuse items refused | 31 of 31 | 19 of 31 |
| **defects**, over all scored items asked | 89 of 9,696 (0.92%) | 1,425 of 9,696 (14.70%) |

"Every family weighing the same" is the mean of each family's exact rate. The corpus
holds many variants of some families and few of others, so the item-weighted figure
follows that mix; FreeCAD's two figures differ by twelve points because 1,194 of its
1,703 misses sit in the two largest subsystems, the feature chains and the intersections.

Where more than one answer is right, on the same items:

| class | program | asked | built exactly | sliver merged away | split into bodies | returned nothing | refused | not an accepted answer | defects |
|---|---|---|---|---|---|---|---|---|---|
| `subtol` | SolidCraft 0.59.0 | 2,332 | 1,439 | 114 | 0 | 0 | 754 | 4 | 21 |
| `subtol` | FreeCAD 1.1.4 | 2,332 | 1,707 | 1 | 0 | 0 | 273 | 17 | 334 |
| `nonmanifold` | SolidCraft 0.59.0 | 193 | 70 | 0 | 99 | 0 | 24 | 0 | 0 |
| `nonmanifold` | FreeCAD 1.1.4 | 193 | 68 | 0 | 104 | 0 | 0 | 0 | 21 |
| `empty` | SolidCraft 0.59.0 | 63 | 0 | 0 | 0 | 26 | 37 | 0 | 0 |
| `empty` | FreeCAD 1.1.4 | 63 | 0 | 0 | 0 | 63 | 0 | 0 | 0 |

### Each program on everything its adapter can express

| | SolidCraft 0.59.0 | FreeCAD 1.1.4 |
|---|---|---|
| must-build items asked | 7,174 | 7,077 |
| **built exactly** | 6,263 (87.3%) | 5,374 (75.9%) |
| the same, every family weighing the same | 88.9% | 87.8% |
| **gaps**: valid request refused, or nothing usable built | 843 (11.8%) | 645 (9.1%) |
| defects among them | 68 (0.9%) | 1,058 (14.9%) |
| must-refuse items refused | 32 of 32 | 19 of 31 |
| **defects**, over all scored items asked | 89 of 9,853 (0.90%) | 1,425 of 9,696 (14.70%) |

| | SolidCraft 0.59.0 | FreeCAD 1.1.4 |
|---|---|---|
| a wrong body | 1 | 647 |
| a body the program's own check rejects, or that it cannot measure | 57 | 560 |
| the right body with a wrong number reported for it | 27 | 215 |
| no answer in 120 s | 4 | 3 |
| skipped: no command for the step | 0 | 157 |
| area agrees, on exact results | 4,890 of 4,894 | 4,681 of 4,681 |
| centre of mass agrees | 1,430 of 1,434 | 1,301 of 1,336 |
| bounding box agrees | 2,622 of 2,628 | 2,200 of 2,556 |
| exported mesh volume agrees | 4,396 of 4,396 (0.55.0) | 539 of 539 |
| exported mesh is closed | 4,148 of 4,222 (0.55.0) | 426 of 438 |
| volume digits reproduced, median | 15 | 15 |

This is not a ranking. The two adapters do not exercise the same things (see the notes),
and both were written by the corpus's author. Times are not given: the runs shared one
machine, and a time measured that way says little.

The mesh rows for SolidCraft are from the 0.55.0 run, on the items kept from corpus
0.4.0. No run exported meshes for the feature chains.

Of SolidCraft's 1,779 refusals, 842 are gaps (valid must-build requests), 32 are the
right answer to a request with no solid, 869 are accepted choices where more than one
answer is right (793 of features thinner than the tolerance, 36 of contacts along a line
or at a point, 40 of results that are empty), and 36 are on unscored convention items.

## Fourteen SolidCraft releases

Every results file is judged with today's corpus, so a row changes only when the program
does.

| version | must build | exact | | by family | gaps | | defects there | must refuse | defects, all asked | | wrong | invalid-body | mismeasured | hang | crash | skipped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.59.0 | 7,174 | 6,263 | 87.3% | 88.9% | 843 | 11.8% | 68 | 32 of 32 | 89 | 0.90% | 1 | 57 | 27 | 4 | 0 | 0 |
| 0.58.3 | 7,174 | 6,193 | 86.3% | 88.5% | 913 | 12.7% | 68 | 32 of 32 | 89 | 0.90% | 1 | 57 | 27 | 4 | 0 | 0 |
| 0.58.0 | 7,174 | 6,194 | 86.3% | 88.5% | 911 | 12.7% | 69 | 32 of 32 | 90 | 0.91% | 2 | 57 | 27 | 4 | 0 | 0 |
| 0.57.0 | 7,174 | 6,034 | 84.1% | 85.8% | 988 | 13.8% | 152 | 32 of 32 | 175 | 1.78% | 5 | 63 | 103 | 4 | 0 | 0 |
| 0.56.0 | 7,174 | 6,033 | 84.1% | 85.8% | 989 | 13.8% | 152 | 32 of 32 | 175 | 1.78% | 5 | 63 | 103 | 4 | 0 | 0 |
| 0.55.0 | 7,174 | 6,030 | 84.1% | 85.8% | 990 | 13.8% | 154 | 32 of 32 | 177 | 1.80% | 5 | 65 | 103 | 4 | 0 | 0 |
| 0.54.1 | 7,174 | 6,035 | 84.1% | 85.8% | 992 | 13.8% | 147 | 32 of 32 | 168 | 1.71% | 35 | 18 | 111 | 4 | 0 | 0 |
| 0.54.0 | 7,174 | 6,035 | 84.1% | 85.8% | 992 | 13.8% | 147 | 32 of 32 | 168 | 1.71% | 35 | 18 | 111 | 4 | 0 | 0 |
| 0.53.0 | 7,161 | 5,949 | 83.1% | 85.3% | 1,077 | 15.0% | 135 | 32 of 32 | 151 | 1.54% | 34 | 3 | 111 | 3 | 0 | 17 |
| 0.52.0 | 7,161 | 5,830 | 81.4% | 84.6% | 1,195 | 16.7% | 136 | 32 of 32 | 158 | 1.61% | 43 | 2 | 109 | 4 | 0 | 17 |
| 0.51.2 | 7,129 | 5,789 | 81.2% | 84.5% | 1,204 | 16.9% | 136 | 32 of 32 | 152 | 1.56% | 41 | 2 | 103 | 6 | 0 | 89 |
| 0.51.1 | 7,129 | 5,753 | 80.7% | 83.6% | 1,241 | 17.4% | 135 | 32 of 32 | 150 | 1.54% | 41 | 2 | 103 | 4 | 0 | 89 |
| 0.51.0 | 7,129 | 5,753 | 80.7% | 83.6% | 1,241 | 17.4% | 135 | 32 of 32 | 150 | 1.54% | 41 | 2 | 103 | 4 | 0 | 89 |
| 0.50.0 | 7,130 | 5,455 | 76.5% | 79.1% | 1,505 | 21.1% | 170 | 32 of 32 | 192 | 1.97% | 65 | 1 | 101 | 25 | 0 | 85 |

Skipped items are the ones a version has no command for, so the rows are not over quite
the same items. Must-build items built exactly, by subsystem:

| subsystem | 0.50.0 | 0.51.0 | 0.51.1 | 0.51.2 | 0.52.0 | 0.53.0 | 0.54.0 | 0.54.1 | 0.55.0 | 0.56.0 | 0.57.0 | 0.58.0 | 0.58.3 | 0.59.0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| assembly | 141/200 | 153/200 | 153/200 | 154/200 | 156/200 | 153/200 | 156/200 | 156/200 | 156/200 | 156/200 | 156/200 | 164/200 | 164/200 | 164/200 |
| blend | 271/316 | 276/316 | 276/316 | 276/316 | 276/316 | 277/316 | 277/316 | 277/316 | 287/316 | 287/316 | 287/316 | 287/316 | 287/316 | 287/316 |
| boolean | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 |
| chain | 1611/2220 | 1740/2220 | 1740/2220 | 1740/2220 | 1740/2220 | 1768/2220 | 1830/2220 | 1830/2220 | 1830/2220 | 1830/2220 | 1830/2220 | 1855/2220 | 1853/2220 | 1852/2220 |
| contact | 417/502 | 431/502 | 431/502 | 439/502 | 440/502 | 443/502 | 433/502 | 433/502 | 431/502 | 431/502 | 433/502 | 438/502 | 438/502 | 438/502 |
| draft | 28/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 |
| edit | 150/157 | 153/156 | 153/156 | 153/156 | 173/188 | 173/188 | 183/201 | 183/201 | 183/201 | 183/201 | 183/201 | 183/201 | 183/201 | 183/201 |
| exchange | 80/91 | 84/91 | 84/91 | 85/91 | 85/91 | 83/91 | 83/91 | 83/91 | 82/91 | 84/91 | 84/91 | 84/91 | 85/91 | 85/91 |
| feature | 41/48 | 44/48 | 44/48 | 44/48 | 44/48 | 44/48 | 44/48 | 44/48 | 44/48 | 44/48 | 42/48 | 42/48 | 42/48 | 42/48 |
| interaction | 629/800 | 680/800 | 680/800 | 680/800 | 692/800 | 700/800 | 717/800 | 717/800 | 717/800 | 718/800 | 719/800 | 720/800 | 720/800 | 720/800 |
| intersection | 1049/1369 | 1097/1369 | 1097/1369 | 1113/1369 | 1115/1369 | 1196/1369 | 1196/1369 | 1196/1369 | 1184/1369 | 1184/1369 | 1184/1369 | 1189/1369 | 1189/1369 | 1260/1369 |
| mass | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 88/88 | 88/88 | 88/88 |
| offset | 144/192 | 148/192 | 148/192 | 148/192 | 148/192 | 148/192 | 148/192 | 148/192 | 148/192 | 148/192 | 148/192 | 178/192 | 178/192 | 178/192 |
| pattern | 148/188 | 159/188 | 159/188 | 168/188 | 168/188 | 168/188 | 169/188 | 169/188 | 169/188 | 169/188 | 169/188 | 176/188 | 176/188 | 176/188 |
| primitive | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 |
| seam | 368/428 | 372/428 | 372/428 | 372/428 | 376/428 | 376/428 | 376/428 | 376/428 | 376/428 | 376/428 | 376/428 | 380/428 | 380/428 | 380/428 |
| sketch | 264/365 | 263/365 | 263/365 | 264/365 | 264/365 | 267/365 | 270/365 | 270/365 | 270/365 | 270/365 | 270/365 | 270/365 | 270/365 | 270/365 |
| validation |  |  |  |  |  |  |  |  |  |  |  |  |  |  |

Paired changes from one release to the next, on the items both were asked. Exact changes
are on must-build items, defects on all items; gained and lost are given apart because a
net change near zero can hide both:

| from | to | items both were asked | exact gained | exact lost | defects fixed | new defects |
|---|---|---|---|---|---|---|
| 0.50.0 | 0.51.0 | 9,764 | 381 | 83 | 50 | 8 |
| 0.51.0 | 0.51.1 | 9,764 | 0 | 0 | 0 | 0 |
| 0.51.1 | 0.51.2 | 9,764 | 36 | 0 | 0 | 2 |
| 0.51.2 | 0.52.0 | 9,764 | 21 | 0 | 2 | 8 |
| 0.52.0 | 0.53.0 | 9,836 | 139 | 20 | 11 | 4 |
| 0.53.0 | 0.54.0 | 9,836 | 89 | 13 | 4 | 21 |
| 0.54.0 | 0.54.1 | 9,853 | 0 | 0 | 0 | 0 |
| 0.54.1 | 0.55.0 | 9,853 | 28 | 33 | 2 | 11 |
| 0.55.0 | 0.56.0 | 9,853 | 3 | 0 | 4 | 2 |
| 0.56.0 | 0.57.0 | 9,853 | 6 | 5 | 0 | 0 |
| 0.57.0 | 0.58.0 | 9,853 | 160 | 0 | 86 | 1 |
| 0.58.0 | 0.58.3 | 9,853 | 1 | 2 | 1 | 0 |
| 0.58.3 | 0.59.0 | 9,853 | 72 | 2 | 0 | 0 |

`python -m cadexact.history` lists them by family, with what each item did before and
after. Between 0.54.1 and 0.55.0 the wrong bodies fall from 35 to 5 and the bodies the
program's own check rejects rise from 18 to 65. Between 0.56.0 and 0.57.0 five items
that were built are refused: a draft and a hole together (2), a counterbore as deep as
its through hole (2) and two cubes that overlap along a bar 0.00002 wide (1). Between
0.57.0 and 0.58.0 the moments of inertia come right (75 items), and so do shells of a box
(15) and shells of a sphere (11); one shell of a sphere that was refused is now built as
a body the program cannot measure. Between 0.58.0 and 0.58.3 two `chain.tray` items that
0.58.0 built exactly are refused again, as they were by 0.57.0, and a stretched torus read
back from a STEP file comes right; its volume had been wrong since 0.55.0. Between 0.58.3
and 0.59.0 two cylinders of nearly equal radius crossing (53) and offset cylinders (18)
come right, and two `chain.chamfer_cap` items that were built exactly are refused.

Every item that got no answer in 120 s was run again, two processes at a time, and the
second observation replaced the first. The first pass ran with more processes on a
machine that was also building, and many of its timeouts were the load: 0.50.0 went from
51 to 26, 0.56.0 from 13 to 4. 0.57.0, 0.58.0, 0.58.3 and 0.59.0 were run three at a
time; their 4 timeouts, the same 4 items in each, timed out again. The hang column counts
the scored items that were left.

## What the runs say about the corpus

- **No disputes.** There is no scored item on which SolidCraft 0.59.0 and FreeCAD 1.1.4
  give the same volume and the corpus calls it wrong.
- **Area and centre of mass.** These closed forms are derived by hand and not otherwise
  cross-checked (DESIGN.md §11). SolidCraft reproduces the area on all but 4 of 4,894
  exact results and the centre of mass on all but 4 of 1,434; FreeCAD reproduces the area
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

**SolidCraft 0.59.0**

- **Moments of inertia: 88 of 88**, where 0.57.0 had 13. Every moment and product of
  inertia is inside its band, in the far placements too, and no moment is negative.
- **Two bodies: 250 of 296.** The distance between two bodies that touch along a line (a
  cylinder on a plate, two parallel cylinders) comes back as about 0.002 for a part of
  size 20, measured on the meshes, where it is 0 or the gap (22). A ball 1 too large for
  its socket is reported 1 clear of it, not overlapping (3). One each of `asm.balls` and
  `asm.ball_plate` reports a wrong number. The interference check leaves 19 pairs
  unchecked.
- **Bodies it builds and cannot measure, or that fail its own check (57)**:
  `chain.cup` (9); profiles turned about an axis they nearly touch (9); a cone's apex
  just inside a block (8); `chain.crown` (5); Viviani cuts (4); `chain.tray` (4);
  `chain.cone_cap` (3); and 15 in eleven other families.
- **A wrong body (1)**: one coaxial cut.
- **No answer in 120 s (4)**: `chain.crown` (3) and a sphere against a torus (1).
- **Capability gaps (847)**, the largest groups: `chain.chamfer_cap` (103); a tapered
  extrusion (66); `chain.draft_tub` (60); `chain.tray` (40); `chain.crown` (38); Viviani's
  curve (31); a notch at a sphere's pole (28); holes in a shell (28); every edge rounded
  (27); drafts of a box (25); `chain.cone_boss` (25); a draft and a hole together (23).
- Every non-manifold contact (205), every empty result (66), every request with no solid
  answer (32), every primitive (69) and all but 25 of 2,376 sub-tolerance items pass.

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
- Each file up to SolidCraft 0.56.0, and FreeCAD's, joins two runs of one program: the
  items kept from corpus 0.4.0, and the feature chains added in 0.5.0. SolidCraft 0.57.0
  and later were run on the whole corpus at once. All were run on Windows 11 with a limit
  of 120 s per item, several processes at a time, on a machine that other work shared.
