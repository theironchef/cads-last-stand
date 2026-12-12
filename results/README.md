# Results

Each file here is what one program did on the corpus: raw observations, no verdicts.
Judge them with today's corpus:

```
python -m cadexact.judge results/solidcraft-0.62.0.jsonl results/freecad-1.1.4.jsonl results/mitcad-0.85.0.jsonl results/fusion-2707.1.23.jsonl
python -m cadexact.history results/solidcraft-*.jsonl
python -m cadexact.history results/mitcad-*.jsonl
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

### The four programs on the same items

Only these figures compare like with like: the four programs, on the 9,696 scored items
that all four adapters can express.

| | SolidCraft 0.62.0 | FreeCAD 1.1.4 | MitCad 0.85.0 | Fusion 2707.1.23 |
|---|---|---|---|---|
| must-build items asked | 7,077 | 7,077 | 7,077 | 7,077 |
| **built exactly** | 6,423 (90.8%) | 5,374 (75.9%) | 6,640 (93.8%) | 6,496 (91.8%) |
| the same, every family weighing the same | 91.4% | 87.8% | 96.0% | 95.5% |
| **gaps**: valid request refused, or nothing usable built | 603 (8.5%) | 645 (9.1%) | 298 (4.2%) | 37 (0.5%) |
| defects among them | 51 (0.7%) | 1,058 (14.9%) | 139 (2.0%) | 544 (7.7%) |
| must-refuse items refused | 31 of 31 | 19 of 31 | 29 of 31 | 30 of 31 |
| **defects**, over all scored items asked | 64 of 9,696 (0.66%) | 1,425 of 9,696 (14.70%) | 194 of 9,696 (2.00%) | 714 of 9,696 (7.36%) |

"Every family weighing the same" is the mean of each family's exact rate. The corpus
holds many variants of some families and few of others, so the item-weighted figure
follows that mix; FreeCAD's two figures differ by twelve points because 1,194 of its
1,703 misses sit in the two largest subsystems, the feature chains and the intersections,
and Fusion's by four because 419 of its 581 sit in four intersection families.

Where more than one answer is right, on the same items:

| class | program | asked | built exactly | sliver merged away | split into bodies | returned nothing | refused | not an accepted answer | defects |
|---|---|---|---|---|---|---|---|---|---|
| `subtol` | SolidCraft 0.62.0 | 2,332 | 1,527 | 115 | 0 | 0 | 677 | 0 | 13 |
| `subtol` | FreeCAD 1.1.4 | 2,332 | 1,707 | 1 | 0 | 0 | 273 | 17 | 334 |
| `subtol` | MitCad 0.85.0 | 2,332 | 2,094 | 30 | 0 | 0 | 155 | 0 | 53 |
| `subtol` | Fusion 2707.1.23 | 2,332 | 1,975 | 84 | 0 | 0 | 110 | 8 | 155 |
| `nonmanifold` | SolidCraft 0.62.0 | 193 | 70 | 0 | 99 | 0 | 24 | 0 | 0 |
| `nonmanifold` | FreeCAD 1.1.4 | 193 | 68 | 0 | 104 | 0 | 0 | 0 | 21 |
| `nonmanifold` | MitCad 0.85.0 | 193 | 86 | 0 | 104 | 0 | 3 | 0 | 0 |
| `nonmanifold` | Fusion 2707.1.23 | 193 | 179 | 0 | 0 | 0 | 0 | 0 | 14 |
| `empty` | SolidCraft 0.62.0 | 63 | 0 | 0 | 0 | 26 | 37 | 0 | 0 |
| `empty` | FreeCAD 1.1.4 | 63 | 0 | 0 | 0 | 63 | 0 | 0 | 0 |
| `empty` | MitCad 0.85.0 | 63 | 0 | 0 | 0 | 26 | 37 | 0 | 0 |
| `empty` | Fusion 2707.1.23 | 63 | 0 | 0 | 0 | 63 | 0 | 0 | 0 |

### Each program on everything its adapter can express

| | SolidCraft 0.62.0 | FreeCAD 1.1.4 | MitCad 0.85.0 | Fusion 2707.1.23 |
|---|---|---|---|---|
| must-build items asked | 7,174 | 7,077 | 7,161 | 7,129 |
| **built exactly** | 6,505 (90.7%) | 5,374 (75.9%) | 6,724 (93.9%) | 6,548 (91.9%) |
| the same, every family weighing the same | 91.0% | 87.8% | 96.1% | 95.5% |
| **gaps**: valid request refused, or nothing usable built | 618 (8.6%) | 645 (9.1%) | 298 (4.2%) | 37 (0.5%) |
| defects among them | 51 (0.7%) | 1,058 (14.9%) | 139 (1.9%) | 544 (7.6%) |
| must-refuse items refused | 32 of 32 | 19 of 31 | 30 of 32 | 31 of 32 |
| **defects**, over all scored items asked | 64 of 9,853 (0.65%) | 1,425 of 9,696 (14.70%) | 194 of 9,836 (1.97%) | 714 of 9,764 (7.31%) |

| | SolidCraft 0.62.0 | FreeCAD 1.1.4 | MitCad 0.85.0 | Fusion 2707.1.23 |
|---|---|---|---|---|
| a wrong body | 1 | 647 | 176 | 668 |
| a body the program's own check rejects, or that it cannot measure | 33 | 560 | 6 | 1 |
| the right body with a wrong number reported for it | 27 | 215 | 12 | 41 |
| no answer in 120 s | 3 | 3 | 0 | 4 |
| skipped: no command for the step | 0 | 157 | 17 | 89 |
| area agrees, on exact results | 5,098 of 5,102 | 4,681 of 4,681 | 5,238 of 5,242 | 5,275 of 5,290 |
| centre of mass agrees | 1,537 of 1,541 | 1,301 of 1,336 | 1,658 of 1,660 | 1,452 of 1,509 |
| bounding box agrees | 2,758 of 2,764 | 2,200 of 2,556 | 3,071 of 3,073 | 3,106 of 3,124 |
| exported mesh volume agrees | 4,396 of 4,396 (0.55.0) | 539 of 539 | - | - |
| exported mesh is closed | 4,148 of 4,222 (0.55.0) | 426 of 438 | - | - |
| volume digits reproduced, median | 15 | 15 | 15 | 13 |

This is not a ranking. The four adapters do not exercise the same things (see the
notes), and all four were written by the corpus's author. FreeCAD and MitCad are both
built on Open CASCADE, so a defect of that kernel can show in both; Fusion's kernel is
Autodesk's own, whose errors begin `ASM_`. Times are not given: the runs shared one
machine, and a time measured that way says little.

The mesh rows for SolidCraft are from the 0.55.0 run, on the items kept from corpus
0.4.0. Neither of those runs exported meshes for the feature chains. The MitCad adapter
exports none: its wrong bodies are judged by the volume MitCad reports. Fusion's meshes
were made only for the items first judged wrong, so no exact result has one.

Of SolidCraft's 1,477 refusals, 617 are gaps (valid must-build requests), 32 are the
right answer to a request with no solid, 792 are accepted choices where more than one
answer is right (716 of features thinner than the tolerance, 36 of contacts along a line
or at a point, 40 of results that are empty), and 36 are on unscored convention items.
Of MitCad 0.85.0's 636, 297 are gaps, 30 are the right answer to a request with no solid,
198 are accepted choices (155 thinner than the tolerance, 3 contacts along a line or at a
point, 40 empty results), and 111 are on unscored convention items. Of Fusion
2707.1.23's 224, 37 are gaps, 31 are the right answer to a request with no solid, 125 are
accepted choices (122 thinner than the tolerance, 3 empty results), and 31 are on
unscored convention items.

## Seventeen SolidCraft releases

Every results file is judged with today's corpus, so a row changes only when the program
does.

| version | must build | exact | | by family | gaps | | defects there | must refuse | defects, all asked | | wrong | invalid-body | mismeasured | hang | crash | skipped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.62.0 | 7,174 | 6,505 | 90.7% | 91.0% | 618 | 8.6% | 51 | 32 of 32 | 64 | 0.65% | 1 | 33 | 27 | 3 | 0 | 0 |
| 0.61.0 | 7,174 | 6,408 | 89.3% | 90.3% | 706 | 9.8% | 60 | 32 of 32 | 76 | 0.77% | 4 | 42 | 27 | 3 | 0 | 0 |
| 0.60.0 | 7,174 | 6,266 | 87.3% | 88.9% | 850 | 11.8% | 58 | 32 of 32 | 76 | 0.77% | 1 | 44 | 27 | 4 | 0 | 0 |
| 0.59.0 | 7,174 | 6,263 | 87.3% | 88.9% | 855 | 11.9% | 56 | 32 of 32 | 74 | 0.75% | 1 | 42 | 27 | 4 | 0 | 0 |
| 0.58.3 | 7,174 | 6,193 | 86.3% | 88.5% | 925 | 12.9% | 56 | 32 of 32 | 74 | 0.75% | 1 | 42 | 27 | 4 | 0 | 0 |
| 0.58.0 | 7,174 | 6,194 | 86.3% | 88.5% | 923 | 12.9% | 57 | 32 of 32 | 75 | 0.76% | 2 | 42 | 27 | 4 | 0 | 0 |
| 0.57.0 | 7,174 | 6,034 | 84.1% | 85.8% | 1,000 | 13.9% | 140 | 32 of 32 | 160 | 1.62% | 5 | 48 | 103 | 4 | 0 | 0 |
| 0.56.0 | 7,174 | 6,033 | 84.1% | 85.8% | 1,001 | 14.0% | 140 | 32 of 32 | 160 | 1.62% | 5 | 48 | 103 | 4 | 0 | 0 |
| 0.55.0 | 7,174 | 6,030 | 84.1% | 85.8% | 1,002 | 14.0% | 142 | 32 of 32 | 164 | 1.66% | 5 | 52 | 103 | 4 | 0 | 0 |
| 0.54.1 | 7,174 | 6,035 | 84.1% | 85.8% | 1,004 | 14.0% | 135 | 32 of 32 | 153 | 1.55% | 35 | 3 | 111 | 4 | 0 | 0 |
| 0.54.0 | 7,174 | 6,035 | 84.1% | 85.8% | 1,004 | 14.0% | 135 | 32 of 32 | 153 | 1.55% | 35 | 3 | 111 | 4 | 0 | 0 |
| 0.53.0 | 7,161 | 5,949 | 83.1% | 85.3% | 1,077 | 15.0% | 135 | 32 of 32 | 151 | 1.54% | 34 | 3 | 111 | 3 | 0 | 17 |
| 0.52.0 | 7,161 | 5,830 | 81.4% | 84.6% | 1,195 | 16.7% | 136 | 32 of 32 | 158 | 1.61% | 43 | 2 | 109 | 4 | 0 | 17 |
| 0.51.2 | 7,129 | 5,789 | 81.2% | 84.5% | 1,204 | 16.9% | 136 | 32 of 32 | 152 | 1.56% | 41 | 2 | 103 | 6 | 0 | 89 |
| 0.51.1 | 7,129 | 5,753 | 80.7% | 83.6% | 1,241 | 17.4% | 135 | 32 of 32 | 150 | 1.54% | 41 | 2 | 103 | 4 | 0 | 89 |
| 0.51.0 | 7,129 | 5,753 | 80.7% | 83.6% | 1,241 | 17.4% | 135 | 32 of 32 | 150 | 1.54% | 41 | 2 | 103 | 4 | 0 | 89 |
| 0.50.0 | 7,130 | 5,455 | 76.5% | 79.1% | 1,505 | 21.1% | 170 | 32 of 32 | 192 | 1.97% | 65 | 1 | 101 | 25 | 0 | 85 |

Skipped items are the ones a version has no command for, so the rows are not over quite
the same items. Must-build items built exactly, by subsystem:

| subsystem | 0.50.0 | 0.51.0 | 0.51.1 | 0.51.2 | 0.52.0 | 0.53.0 | 0.54.0 | 0.54.1 | 0.55.0 | 0.56.0 | 0.57.0 | 0.58.0 | 0.58.3 | 0.59.0 | 0.60.0 | 0.61.0 | 0.62.0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| assembly | 141/200 | 153/200 | 153/200 | 154/200 | 156/200 | 153/200 | 156/200 | 156/200 | 156/200 | 156/200 | 156/200 | 164/200 | 164/200 | 164/200 | 164/200 | 164/200 | 168/200 |
| blend | 271/316 | 276/316 | 276/316 | 276/316 | 276/316 | 277/316 | 277/316 | 277/316 | 287/316 | 287/316 | 287/316 | 287/316 | 287/316 | 287/316 | 287/316 | 299/316 | 299/316 |
| boolean | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 | 32/33 |
| chain | 1611/2220 | 1740/2220 | 1740/2220 | 1740/2220 | 1740/2220 | 1768/2220 | 1830/2220 | 1830/2220 | 1830/2220 | 1830/2220 | 1830/2220 | 1855/2220 | 1853/2220 | 1852/2220 | 1855/2220 | 1896/2220 | 1956/2220 |
| contact | 417/502 | 431/502 | 431/502 | 439/502 | 440/502 | 443/502 | 433/502 | 433/502 | 431/502 | 431/502 | 433/502 | 438/502 | 438/502 | 438/502 | 438/502 | 438/502 | 438/502 |
| draft | 28/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 39/64 | 50/64 |
| edit | 150/157 | 153/156 | 153/156 | 153/156 | 173/188 | 173/188 | 183/201 | 183/201 | 183/201 | 183/201 | 183/201 | 183/201 | 183/201 | 183/201 | 183/201 | 186/201 | 186/201 |
| exchange | 80/91 | 84/91 | 84/91 | 85/91 | 85/91 | 83/91 | 83/91 | 83/91 | 82/91 | 84/91 | 84/91 | 84/91 | 85/91 | 85/91 | 85/91 | 88/91 | 88/91 |
| feature | 41/48 | 44/48 | 44/48 | 44/48 | 44/48 | 44/48 | 44/48 | 44/48 | 44/48 | 44/48 | 42/48 | 42/48 | 42/48 | 42/48 | 42/48 | 42/48 | 42/48 |
| interaction | 629/800 | 680/800 | 680/800 | 680/800 | 692/800 | 700/800 | 717/800 | 717/800 | 717/800 | 718/800 | 719/800 | 720/800 | 720/800 | 720/800 | 720/800 | 727/800 | 730/800 |
| intersection | 1049/1369 | 1097/1369 | 1097/1369 | 1113/1369 | 1115/1369 | 1196/1369 | 1196/1369 | 1196/1369 | 1184/1369 | 1184/1369 | 1184/1369 | 1189/1369 | 1189/1369 | 1260/1369 | 1260/1369 | 1293/1369 | 1308/1369 |
| mass | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 13/88 | 88/88 | 88/88 | 88/88 | 88/88 | 88/88 | 88/88 |
| offset | 144/192 | 148/192 | 148/192 | 148/192 | 148/192 | 148/192 | 148/192 | 148/192 | 148/192 | 148/192 | 148/192 | 178/192 | 178/192 | 178/192 | 178/192 | 178/192 | 178/192 |
| pattern | 148/188 | 159/188 | 159/188 | 168/188 | 168/188 | 168/188 | 169/188 | 169/188 | 169/188 | 169/188 | 169/188 | 176/188 | 176/188 | 176/188 | 176/188 | 176/188 | 176/188 |
| primitive | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 |
| seam | 368/428 | 372/428 | 372/428 | 372/428 | 376/428 | 376/428 | 376/428 | 376/428 | 376/428 | 376/428 | 376/428 | 380/428 | 380/428 | 380/428 | 380/428 | 380/428 | 382/428 |
| sketch | 264/365 | 263/365 | 263/365 | 264/365 | 264/365 | 267/365 | 270/365 | 270/365 | 270/365 | 270/365 | 270/365 | 270/365 | 270/365 | 270/365 | 270/365 | 313/365 | 315/365 |
| validation |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |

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
| 0.53.0 | 0.54.0 | 9,836 | 89 | 13 | 4 | 6 |
| 0.54.0 | 0.54.1 | 9,853 | 0 | 0 | 0 | 0 |
| 0.54.1 | 0.55.0 | 9,853 | 28 | 33 | 1 | 12 |
| 0.55.0 | 0.56.0 | 9,853 | 3 | 0 | 4 | 0 |
| 0.56.0 | 0.57.0 | 9,853 | 6 | 5 | 0 | 0 |
| 0.57.0 | 0.58.0 | 9,853 | 160 | 0 | 86 | 1 |
| 0.58.0 | 0.58.3 | 9,853 | 1 | 2 | 1 | 0 |
| 0.58.3 | 0.59.0 | 9,853 | 72 | 2 | 0 | 0 |
| 0.59.0 | 0.60.0 | 9,853 | 3 | 0 | 0 | 2 |
| 0.60.0 | 0.61.0 | 9,853 | 142 | 0 | 3 | 3 |
| 0.61.0 | 0.62.0 | 9,853 | 97 | 0 | 12 | 0 |

`python -m cadexact.history` lists them by family, with what each item did before and
after. Between 0.54.1 and 0.55.0 the wrong bodies fall from 35 to 5 and the bodies the
program's own check rejects rise from 3 to 52. Between 0.56.0 and 0.57.0 five items
that were built are refused: a draft and a hole together (2), a counterbore as deep as
its through hole (2) and two cubes that overlap along a bar 0.00002 wide (1). Between
0.57.0 and 0.58.0 the moments of inertia come right (75 items), and so do shells of a box
(15) and shells of a sphere (11); one shell of a sphere that was refused is now built as
a body the program cannot measure. Between 0.58.0 and 0.58.3 two `chain.tray` items that
0.58.0 built exactly are refused again, as they were by 0.57.0, and a stretched torus read
back from a STEP file comes right; its volume had been wrong since 0.55.0. Between 0.58.3
and 0.59.0 two cylinders of nearly equal radius crossing (53) and offset cylinders (18)
come right, and two `chain.chamfer_cap` items that were built exactly are refused.
Between 0.59.0 and 0.60.0 the two `chain.tray` items that 0.58.0 built exactly and 0.58.3
refused come right again, and so does one `chain.mirror_tray` item; the same
`chain.mirror_tray` shape turned, refused before, is now built as a body the program
cannot measure (2). Four Villarceau cuts thinner than the tolerance that came back with
no body, which the corpus does not accept, are refused, which it does. Between 0.60.0 and
0.61.0, 142 must-build items that were refused are built exactly and none is lost:
tapered extrusions whose walls meet exactly at the top (36), `chain.chamfer_cap` built
far from the origin (21), two cylinders of radius 5000 crossing at an angle (16), blocks
with every edge rounded, far from the origin (12), and 57 in fifteen other families. The
sphere against a torus that got no answer in 120 s is refused, in 35 s, and two rim
rounds of 9.99999 on a radius of 10 (`subtol`), built before as bodies the program
cannot measure, are built exactly. Three blocks first hollowed and then rounded on every
outer edge, far from the origin, were refused and are now built without their cavity
(`combo.fillet_shell`, 3 wrong bodies). Between 0.61.0 and 0.62.0, 97 must-build items are
built exactly that were not, and none is lost: cylinders chamfered at the top rim and then
hollowed (`chain.chamfer_cap`, 60), Viviani cuts (15), blocks drafted until the top face
closes to a point (11), a ball 0.00002 larger than the spherical void it sits in, whose
interference check left the pair unchecked (4), the three `combo.fillet_shell` blocks that
0.61.0 built without their cavity, and four bodies, turned and far from the origin, that
the program built and could not measure: a disc swept round a bend 0.00002 wider than its
radius (2), a notch at a sphere's pole (1) and a torus cut by a plane 0.00002 from its
axis (1). Of the 12 defects fixed, nine are among those; the other three are thinner than
the tolerance (`subtol`): two Viviani cuts the program could not measure are built
exactly, and a cone's apex 0.00001 inside a block, which it could not measure either, is
refused. No defect is new.
Where more than one answer is right, 60 items that were refused are built exactly
(`chain.chamfer_cap` 40, Viviani cuts 19, the ball in its void 1) and three of those apex
joins that were built exactly are refused.

Every item that got no answer in 120 s was run again, two processes at a time, and the
second observation replaced the first. The first pass ran with more processes on a
machine that was also building, and many of its timeouts were the load: 0.50.0 went from
51 to 26, 0.56.0 from 13 to 4. 0.57.0, 0.58.0, 0.58.3, 0.59.0 and 0.60.0 were run three
at a time; their 4 timeouts, the same 4 items in each, timed out again. 0.61.0 was run
three at a time until 6,645 items were done and then, when the machine ran short of
memory, two at a time; its 3 timeouts, three of those four, timed out again. 0.62.0 was
run three at a time throughout; its 3 timeouts, the same three items, timed out again.
The hang column counts the scored items that were left.

## Ten MitCad releases

Each file is judged with today's corpus, newest first. Releases before 0.81.0 have no
`check_geometry` query, and there `valid` says only that every body is a solid (see the
notes on the adapters). From 0.76.0 to 0.85.0 the must-build items built exactly rise
from 6,520 (91.0%) to 6,724 (93.9%), the gaps fall from 493 to 298 and the defects from
213 to 194. Defects rise once, by 6 at 0.81.0, only because that release adds the check;
18 must-build items built exactly by one release are not by the next, 5 of them for
the same reason, and each is listed below, with 3 `subtol` items that a later release
refuses, which the corpus allows.

| version | must build | exact | | by family | gaps | | defects there | must refuse | defects, all asked | | wrong | invalid-body | mismeasured | hang | crash | skipped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.85.0 | 7,161 | 6,724 | 93.9% | 96.1% | 298 | 4.2% | 139 | 30 of 32 | 194 | 1.97% | 176 | 6 | 12 | 0 | 0 | 17 |
| 0.84.0 | 7,161 | 6,724 | 93.9% | 96.1% | 298 | 4.2% | 139 | 30 of 32 | 195 | 1.98% | 177 | 6 | 12 | 0 | 0 | 17 |
| 0.83.0 | 7,161 | 6,724 | 93.9% | 96.1% | 298 | 4.2% | 139 | 30 of 32 | 195 | 1.98% | 177 | 6 | 12 | 0 | 0 | 17 |
| 0.82.0 | 7,161 | 6,692 | 93.5% | 95.9% | 324 | 4.5% | 145 | 30 of 32 | 207 | 2.10% | 189 | 6 | 12 | 0 | 0 | 17 |
| 0.81.0 | 7,161 | 6,692 | 93.5% | 95.9% | 324 | 4.5% | 145 | 30 of 32 | 207 | 2.10% | 189 | 6 | 12 | 0 | 0 | 17 |
| 0.80.0 | 7,161 | 6,697 | 93.5% | 95.9% | 324 | 4.5% | 140 | 30 of 32 | 201 | 2.04% | 189 | 0 | 12 | 0 | 0 | 17 |
| 0.79.0 | 7,161 | 6,593 | 92.1% | 95.0% | 424 | 5.9% | 144 | 30 of 32 | 209 | 2.12% | 197 | 0 | 12 | 0 | 0 | 17 |
| 0.78.0 | 7,161 | 6,524 | 91.1% | 94.5% | 493 | 6.9% | 144 | 30 of 32 | 209 | 2.12% | 197 | 0 | 12 | 0 | 0 | 17 |
| 0.77.0 | 7,161 | 6,520 | 91.0% | 94.5% | 493 | 6.9% | 148 | 30 of 32 | 213 | 2.17% | 197 | 4 | 12 | 0 | 0 | 17 |
| 0.76.0 | 7,161 | 6,520 | 91.0% | 94.5% | 493 | 6.9% | 148 | 30 of 32 | 213 | 2.17% | 197 | 4 | 12 | 0 | 0 | 17 |

Must-build items built exactly, by subsystem:

| subsystem | 0.76.0 | 0.77.0 | 0.78.0 | 0.79.0 | 0.80.0 | 0.81.0 | 0.82.0 | 0.83.0 | 0.84.0 | 0.85.0 |
|---|---|---|---|---|---|---|---|---|---|---|
| assembly | 194/200 | 194/200 | 194/200 | 194/200 | 194/200 | 194/200 | 194/200 | 194/200 | 194/200 | 194/200 |
| blend | 316/316 | 316/316 | 316/316 | 316/316 | 316/316 | 316/316 | 316/316 | 316/316 | 316/316 | 316/316 |
| boolean | 33/33 | 33/33 | 33/33 | 33/33 | 33/33 | 33/33 | 33/33 | 33/33 | 33/33 | 33/33 |
| chain | 2072/2220 | 2072/2220 | 2076/2220 | 2076/2220 | 2124/2220 | 2124/2220 | 2124/2220 | 2124/2220 | 2124/2220 | 2124/2220 |
| contact | 499/502 | 499/502 | 499/502 | 499/502 | 501/502 | 501/502 | 501/502 | 501/502 | 501/502 | 501/502 |
| draft | 40/64 | 40/64 | 40/64 | 40/64 | 40/64 | 40/64 | 40/64 | 40/64 | 40/64 | 40/64 |
| edit | 188/188 | 188/188 | 188/188 | 188/188 | 188/188 | 188/188 | 188/188 | 188/188 | 188/188 | 188/188 |
| exchange | 90/91 | 90/91 | 90/91 | 90/91 | 90/91 | 90/91 | 90/91 | 90/91 | 90/91 | 90/91 |
| feature | 45/48 | 45/48 | 45/48 | 45/48 | 45/48 | 45/48 | 45/48 | 45/48 | 45/48 | 45/48 |
| interaction | 715/800 | 715/800 | 715/800 | 715/800 | 760/800 | 760/800 | 760/800 | 792/800 | 792/800 | 792/800 |
| intersection | 1095/1369 | 1095/1369 | 1095/1369 | 1113/1369 | 1123/1369 | 1118/1369 | 1118/1369 | 1124/1369 | 1124/1369 | 1124/1369 |
| mass | 88/88 | 88/88 | 88/88 | 88/88 | 88/88 | 88/88 | 88/88 | 88/88 | 88/88 | 88/88 |
| offset | 192/192 | 192/192 | 192/192 | 192/192 | 191/192 | 191/192 | 191/192 | 191/192 | 191/192 | 191/192 |
| pattern | 185/188 | 185/188 | 185/188 | 185/188 | 185/188 | 185/188 | 185/188 | 185/188 | 185/188 | 185/188 |
| primitive | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 |
| seam | 341/428 | 341/428 | 341/428 | 392/428 | 392/428 | 392/428 | 392/428 | 384/428 | 384/428 | 384/428 |
| sketch | 358/365 | 358/365 | 358/365 | 358/365 | 358/365 | 358/365 | 358/365 | 360/365 | 360/365 | 360/365 |
| validation |  |  |  |  |  |  |  |  |  |  |

Paired changes from one release to the next, on the items both were asked, counted as in
the SolidCraft table above:

| from | to | items both were asked | exact gained | exact lost | defects fixed | new defects |
|---|---|---|---|---|---|---|
| 0.76.0 | 0.77.0 | 9,836 | 0 | 0 | 0 | 0 |
| 0.77.0 | 0.78.0 | 9,836 | 4 | 0 | 4 | 0 |
| 0.78.0 | 0.79.0 | 9,836 | 69 | 0 | 0 | 0 |
| 0.79.0 | 0.80.0 | 9,836 | 109 | 5 | 8 | 0 |
| 0.80.0 | 0.81.0 | 9,836 | 0 | 5 | 0 | 6 |
| 0.81.0 | 0.82.0 | 9,836 | 0 | 0 | 0 | 0 |
| 0.82.0 | 0.83.0 | 9,836 | 40 | 8 | 12 | 0 |
| 0.83.0 | 0.84.0 | 9,836 | 0 | 0 | 0 | 0 |
| 0.84.0 | 0.85.0 | 9,836 | 0 | 0 | 1 | 0 |

- 0.76.0 to 0.77.0: no verdict changes.
- 0.77.0 to 0.78.0: 4 defects fixed and built exactly, all `chain.crown` (3899b6260f,
  7c812f8d7b, d12026c6a6, d621f848e0): 0.77.0 builds them and its own `properties`
  query then fails on them ("GeomAdaptor_Surface::EvalD1: evaluation failed"), which the
  adapter records as a body that is not valid. Nothing lost.
- 0.78.0 to 0.79.0: 69 must-build items built exactly that 0.78.0 refused, saying that the
  tool "does not cut into any participant body" where it does: `seam.torus_meridian`
  (24), `seam.slot_cyl` (18), `isect.viviani` (17), `seam.pole_notch` (9) and
  `isect.villarceau` (1). Nothing lost, no change in defects.
- 0.79.0 to 0.80.0: 109 must-build items built exactly that were not: `chain.draft_tub`
  (48) and `combo.draft_hole` (45), whose draft 0.79.0 refused ("the draft produced an
  invalid shape"), `bool.cap` (12), and one each of `contact.cyl_parallel`,
  `contact.torus_stack`, `isect.sphere_torus` and `isect.torus_cyl`; 8 defects fixed, now
  refused: `sketch.taper` (5), where the taper shrinks the circle to a point at the top
  or to a radius of 0.00001 or less there, and `isect.sphere_torus` (3, `nonmanifold`).
  5 items built exactly are now refused:
  `isect.torus_plane` 5b01e066f7, 8a2f25c550, 9ab4e1de23 and fbc43afcb0 ("the box does
  not cut into any participant body") and `offset.shell_cylinder` 3922bdebfb ("the shell
  produced an invalid shape"), and one `subtol` item built exactly is now refused, which
  the corpus allows: `contact.apex` 725bc34ab4.
- 0.80.0 to 0.81.0: 5 items built exactly are lost and 6 defects are new, all from the
  check that 0.81.0 adds, not from a change in what MitCad builds: the same 6 bodies,
  the same in every measure, which 0.80.0 had no query to check and 0.81.0's check
  rejects (an unorientable face): `isect.cyl_offset` 037edd73c3, 3bdea5322d, 809857e362,
  b3e48ed6ea, fd549d5ac2 and `isect.cone_ball` 61df48993a (`subtol`).
- 0.81.0 to 0.82.0: no verdict changes.
- 0.82.0 to 0.83.0: 40 must-build items built exactly that were not: `combo.hole_shell`
  (32), whose shell 0.82.0 refused ("the offset faces do not close up"),
  `isect.cyl_offset` (6) and `sketch.sweep_bend` (2), whose path returns to its start
  and which 0.82.0 refused ("path: c3 closes on itself"); 12 defects fixed, all
  `isect.cyl_offset`. 8 items built exactly are now refused, all `seam.pole_notch`, with
  a new message that the cut "produced an invalid shape" where the tool meets a curved
  face on its seam: 1a6e4598dd, 2ac649a386, 524fb63111, 7c734fe0b1, ba1fc0a87e,
  c1b2499bb8, c6d024d1e2, cdc3bbbba7.
- 0.83.0 to 0.84.0: nothing that is counted changes; two `subtol` items built exactly
  are now refused, which the corpus allows: `combo.hole_shell` d23d049db9 and
  `isect.viviani` c33dc19821.
- 0.84.0 to 0.85.0: one defect fixed, `pattern.ring_touch.9f2c467749` (`subtol`), where
  0.84.0 leaves 3 of the 6 overlapping holes uncut. Each release gives its own answer
  again when the item is run again.

Each MitCad release was run three items at a time; no item took more than 16 s. 0.85.0
was run twice, before and after the adapter's picks were corrected (see "A margin wider
than the gap" below), and on the 9,920 items the correction did not touch the two
observations are the same in every field but the time.

## What the runs say about the corpus

- **Disputes.** There is no scored item on which SolidCraft 0.62.0 or Fusion 2707.1.23
  and another program give the same volume and the corpus calls it wrong. FreeCAD 1.1.4
  and MitCad 0.85.0, both built on Open CASCADE, agree with each other against the corpus
  on 13 items. On 12 the volume is right and both report the same wrong interference: a
  ball that overlaps its socket by 0.00002 shares the whole ball with it (10), and two
  linked rings that touch along a curve share a whole ring (2). On the thirteenth, a
  cylinder cut by a coaxial one 0.00001 wider, both keep the half that should go as a
  second body. The expected values were derived again by hand and stand: the ball and the
  block share a shell 0.00002 thick, the rings' centre circles come no closer than 30, the
  sum of the tube radii, and the wider cylinder covers the half it cuts. Fusion 2707.1.23
  gives the expected answer on all 13.
- **Area and centre of mass.** These closed forms are derived by hand and not otherwise
  cross-checked (DESIGN.md §11). SolidCraft reproduces the area on all but 4 of 5,102
  exact results and the centre of mass on all but 4 of 1,541; FreeCAD reproduces the area
  on all 4,681; MitCad the area on all but 4 of 5,242 and the centre of mass on all but 2
  of 1,660; Fusion the area on all but 15 of 5,290 and the centre of mass on all but 57 of
  1,509, most of those 57 small bodies whose centre Fusion gives as the origin (see
  below). That is evidence, not proof.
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
- **A margin wider than the gap.** A pick's margin is meant as a lower bound on the
  distance from the point to every other entity of its kind. In every `chain.pocket`
  item the round of the pocket's floor picks its two long edges with a margin of 0.15 or
  0.18 (at size 1) where the hole's rim is 0.03 to 0.13 away. A program that picks the
  nearest edge is not misled. The MitCad adapter at first took every edge within a
  quarter of the margin, so it rounded the rim as well, and 72 items failed; it was
  changed to take the nearest before the runs published here. The margins are unchanged.

## What they say about the programs

Families are named as in `corpus/manifest.json`.

**SolidCraft 0.62.0**

- **Moments of inertia: 88 of 88**, where 0.57.0 had 13. Every moment and product of
  inertia is inside its band, in the far placements too, and no moment is negative.
- **Two bodies: 254 of 296.** The distance between two bodies that touch along a line (a
  cylinder on a plate, two parallel cylinders) comes back as about 0.002 for a part of
  size 20, measured on the meshes, where it is 0 or the gap (22). A ball 1 too large for
  its socket is reported 1 clear of it, not overlapping (3). One each of `asm.balls` and
  `asm.ball_plate` reports a wrong number. The interference check leaves 15 pairs
  unchecked.
- **Bodies it builds and cannot measure, or that fail its own check (33)**: profiles
  turned about an axis they nearly touch (9); a cone's apex just inside a block (7);
  `chain.tray` (4); `chain.mirror_tray` (4); and 9 in seven other families.
- **A wrong body (1)**: one coaxial cut.
- **No answer in 120 s (3)**: `chain.crown`.
- **Capability gaps (618)**, the largest groups: `chain.draft_tub` (60); `chain.crown`
  (37); `chain.tray` (32); a tapered extrusion (30); a notch at a sphere's pole (28); holes
  in a shell (28); `chain.cone_boss` (25); a draft and a hole together (23);
  `chain.chamfer_cap` (22); `chain.pocket` (21); a cone's apex just inside a block (21).
- Every non-manifold contact (205), every empty result (66), every request with no solid
  answer (32), every primitive (69) and all but 13 of 2,376 sub-tolerance items pass.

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

**MitCad 0.85.0**

- **Every defect was built again by hand** before these results were published: 36
  items, two or three from each of the 17 groups below, written out as MitCad features
  from the recipe with none of the adapter's code, gave the adapter's volume, body count,
  check and interference to the last digit. Where a control could tell the program from
  the adapter it was run too, and each points at the program; they are given below.
- **Wrong bodies (176)**, judged by the volume MitCad reports, with no mesh to confirm
  the body: two cylinders of nearly equal radius crossing (71) and Viviani cuts (65),
  off by between 1 part in 10^8 and 7 in 10^4, more than the band allows (turning both
  cylinders about their axes, which changes only where their seams lie, moves one such
  intersection from 2 parts in 10^8 above the band to 1.4 parts in 10^8 below it); offset
  cylinders (18), where the cut drops the bridge, 0.00002 or 0.0001 thick, that holds
  the two halves together and leaves two bodies; a cylinder joined over a cone that lies
  inside it (6), where MitCad warns that the shape "touches the bodies at most along an
  edge or at a point", keeps the cone and makes the cylinder a second body (a box joined
  over a smaller box inside it does the same); a disc cut by a ring of holes that
  overlap (5), kept as one body, or with holes missing; every edge of a cube rounded
  almost to a ball (4); a hole through a shell's floor that leaves the shell's volume in
  two bodies (3); a cylinder cut by a coaxial one, which leaves the cut-off half as a
  second body (1); a cone cut by a cylinder almost its width (1); and a round too large
  for the part (2), built where the request has no solid. The coaxial cut, the shell's
  hole and the subtol rings of holes are exact when the same features are built at the
  origin; the cone's sliver is the right body measured wrong: built at the origin it
  measures 5.02655e-5 (4.7 parts in 10^7 low), and after the rigid move that ends the
  recipe 25 times that, with its area unchanged.
- **Bodies its own check rejects (6)**: offset cylinders (5) and a cone's apex just
  inside a ball (1), each with a face the check calls unorientable. Each passes the check
  where it is built and fails it after the rigid move that ends the recipe.
- **A wrong number for the right body (12)**: the interference of a ball that overlaps
  its socket by a hair is the whole ball (10), and MitCad's own intersection of the two
  gives the whole ball as well; that of linked rings that touch along a curve is a whole
  ring (2), where at size 30 and at the origin it is 0 as it should be. FreeCAD reports
  both the same way. Moments of inertia: 88 of 88. Two bodies: 284 of 296.
- **Capability gaps (298)**, the largest groups: a box that touches the top of a torus or
  misses it by up to 0.01 (64), refused on purpose (MitCad refuses a cut, join or
  intersection that reaches no body; the corpus asks for the torus unchanged); Viviani
  cuts (48); `chain.tray` (48) and `chain.mirror_tray` (24), whose shells fail where a
  round's radius is the wall's thickness or up to 0.3% more; notches at a sphere's pole
  (41); drafts of a box whose walls meet at the top (24); `chain.chamfer_cap` (12);
  `chain.crown` (12). One gap, in every release, depends on where the adapter draws a
  sketch: `sketch.loft_top.469ec2f616` lofts to a square 0.00002 wide that the recipe
  puts 15,000 from its plane's origin, and in a sketch with that origin MitCad finds no
  region, so the adapter refuses it. Built by hand with the sketch's origin on the
  square, MitCad finds the region, and the loft has the expected volume
  (6,000,000,004,000) and area.
- No answer took more than 16 s, and nothing crashed. Every must-build primitive, blend,
  boolean, edit and mass item is built exactly, and every non-manifold contact is
  answered in a way the corpus accepts.

**Fusion 2707.1.23**

- **Every item first judged wrong was run again with a mesh**: Fusion's own triangulation
  of the body, asked for a surface tolerance of 1e-5 of the part's size. Where the mesh
  has the expected volume and the reported volume is off, the body is right and the
  number wrong; elsewhere the verdict is the reported volume's.
- **The right body with a wrong number (41).** After the rigid move that ends the recipe,
  a box with a ball-shaped void 0.00001 inside its wall measures 64,000, the box without
  its void, in every volume Fusion gives (the body's own, and its physical properties at
  each accuracy it offers), while its area counts the void; before the move it measures
  59,811.2098, as it should. Moved the same way, a ball joined to a box it overlaps by
  0.00001 measures as the box alone, and a cylinder whose rim is rounded 0.00001 short of
  its radius as less than half of itself. A triangle turned about an axis 0.00001 away
  (8) is given a volume of 0 and the area of its base alone. Two cylinders of nearly
  equal radius crossing (23) are off by 0.09% to 0.67%, and 7 more items in five families.
- **Wrong bodies (668)**: Viviani cuts (147), two cylinders of nearly equal radius
  crossing (145), offset cylinders (104) and Villarceau cuts (98), off by a median of 1
  part in 10^5. Made finer and finer, Fusion's mesh of four such bodies settled 2.4 to 3.1
  parts in 10^4 below the expected volume rather than on it, so there the mesh confirms
  neither the body nor the number. A torus cut along a meridian (36). Parts 20 to 80
  metres across (66: `chain.boss` 32, `chain.flange` 8, `chain.cup` 8, `chain.cone_boss`
  4, `bool.torus_half` 4, `sketch.sweep_bend` 4 and 6 more), off by 5 parts in 10^9 to 8
  in 10^7 where the band allows 3 to 13 in 10^9, their area within 1 part in 10^9.
  Profiles turned about an axis they nearly touch (14). Spheres scaled by unequal factors
  (9), off by 1 part in 10^5 to 3 in 10^3, with the area right to 10 digits. Cuts, joins
  and intersections in which two faces pass within 0.00001 of each other, which Fusion
  leaves undone or makes larger than the solid it cuts (26): a ball cut by a smaller ball
  that reaches 0.00001 through its skin (9), a cone intersected with a ball or a cylinder
  that passes 0.00001 from its base rim (8), a sphere notched to 0.00001 from its axis
  (3), a torus intersected with a ball 0.00001 short of its outer radius (3), two stacked
  tori joined where they overlap by 0.00001 (2), and a countersink 0.00001 wider in
  radius than its hole (1). The rest (23): the STEP round trip (5), crossed holes (4), a
  row of holes 0.00001 apart with a hole missing (4), balls bored or intersected by a
  cylinder just narrower than they are (3), a revolve through 0.00001 degrees built as a
  full turn (2), and 5 more in the feature chains.
- **No answer in 120 s (4)**: a cone intersected with a ball whose surface passes
  0.00001 outside its base rim (`isect.cone_ball`, `subtol`), each run twice. Two more of
  them took 76 and 80 s; no other item took more than 8 s.
- **Capability gaps (37)**: tapered extrusions whose top is 0.00002 or 0.0001 wide, or
  whose walls meet exactly at the top (15: "Cannot complete extrusion"); every edge of a
  cube rounded at half its width, which leaves a ball (12: "The fillet/chamfer could not
  be created at the requested size"); a revolve through 0.001 or 0.0001 degrees (4:
  "Collinear points"); a countersink as wide as its hole (3); shells in `chain.cone_cap`
  (2) and one `chain.cone_boss`.
- **A request with no solid (31 of 32 refused)**: a box of height 0 comes back as a body
  that is not closed, the one body Fusion's own check rejects.
- **Centre of mass.** Fusion gives the centre of many small bodies, of about 0.002 mm^3
  or less, as the origin, at every accuracy it offers: a cube 0.1 wide has its centre at
  (0, 0, 0), a cube 0.3 wide where it is. Of the 57 exact results whose centre disagrees,
  34 are such bodies and 7 are splits whose pieces include a slice 0.00002 thick; in 16
  the centre is off by 4 parts in 10^7 to 3 in 10^4 of the part's size.
- **Bounding boxes (18)**: tapered extrusions, whose box reaches past the top face (10);
  profiles turned about an axis they nearly touch, boxed about the axis alone (3);
  notched spheres (2); 3 `subtol` cuts given the box of the uncut body. **Area (15)**:
  crossing cylinders and holes (10), off by 3 to 40 parts in 10^6; two Viviani cuts and
  two shells; and two tori stacked 0.00002 into each other, whose intersection is given
  half its area.
- **The API's torus.** A torus made with the API's primitive is made about the world
  origin whatever centre it is given; the adapter makes it there and moves it into place
  (see the notes). Made instead as Fusion's Revolve of a circle, the 831 scored items with
  a torus come out the same (built exactly, a gap or a defect) except 3 `subtol`
  Villarceau cuts, exact as revolves and wrong with the API's torus (two of them uncut).
- Every must-build assembly (200), boolean, contact (502), draft, mass, offset, pattern
  and primitive item is built exactly; two bodies: 296 of 296, moments of inertia 88 of
  88. Nothing crashed. Every non-manifold contact but 14 Viviani cuts is kept as one body,
  which the corpus accepts, and every empty result is answered in a way it accepts.

## Notes on the adapters

- `adapters/solidcraft.py` drives the command-line tool, one process per item, and also
  records stage volumes and an OBJ mesh at a chord of 1e-4 of the body's size. A round
  trip is `run --out part.step`, then `eval part.step`. Inertia is read from
  `assembly.mass_properties` and converted to density 1 and to the corpus's sign for the
  products; interference and clearance from `inspect.interference` and
  `inspect.clearance`. A pair the program leaves unchecked is reported as refused, with
  its reason. A command a version does not have is recorded as unsupported, and the item
  is skipped for that version. A body the tool builds and then reports it cannot measure
  ("1 body(s) could not be measured") is recorded as built and not valid; any other error
  is a refusal, whatever its words. The adapter once took every error that said "could
  not be measured" for that report, so a shell refused with "its length across the side
  could not be measured to the kernel's stop" was recorded as a body it cannot measure:
  15 items (`chain.cup`, `chain.cone_cap`, `chain.crown`) in each release from 0.54.0. The
  files now record them as refused, with the messages they had; one item of each family,
  run again on each release's tool, exits with that error and nothing else. Two 0.55.0
  items recorded as refused, whose message is the report itself, are now built and not
  valid, which is what the adapter records when they are run again.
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
- `adapters/mitcad.py` drives MitCad's MCP server (`mitcad-cli mcp`, no window), one
  process for each item, with the program's own JSON features and queries: one feature
  per step, and a sketch before each sketched one, as a person would add them. An edge
  or a face is picked by measuring, with the `measure` query, from each candidate to a
  cube 0.0002 wide put at the recipe's point and taken away again; the nearest within a
  quarter of the pick's margin is taken (for an edge, with any piece of it split at the
  point), and a point that finds none is refused in the adapter's words ("no edge at
  the picked point"; no item came to that). A sketch is drawn in the recipe's plane
  with the plane's origin, and one in which MitCad finds no region is refused in the
  adapter's words ("the sketch of the profile has 0 regions": 7 `sketch.loft_top`
  items in every release, 6 of them `subtol`). Some steps are composed, and those rows
  test the commands named here:
  - `sweep` of a disc or a ring: MitCad's Pipe along a sketch of the path; of a
    rectangle: its Sweep of a rectangle sketched square to the path at its start;
  - `hole`: its Hole, placed on a plane through the point, square to the direction;
  - `roundtrip`: `model_export` to STEP, the model closed, `mitcad-cli import
    --structure base --save` in another process, and the design it saves opened and
    measured;
  - inertia: the `properties` query's tensor at density 1, converted with the body's
    volume over its mass and to the corpus's sign for the products; interference: the
    `interference` query; clearance: `minimum_distance`.

  `valid` is MitCad's `check_geometry` query (the geometry kernel's checker) together
  with every body being a solid; releases before 0.81.0 have no such query, and there
  `valid` says only that every body is a solid. A body MitCad builds and then cannot
  measure is recorded as built and not valid. `bodies` counts the solid bodies as MitCad
  lists and divides them. Each MitCad process may use 8 GB, and MitCad stops a command
  that would pass 85% of it with an error, recorded as a refusal. The time limit is
  120 s for the build, and 120 s again for the file round trip and for the measures.
  MitCad refuses on purpose a cut, join or intersection that reaches no body (`the box
  does not cut into any participant body`); where the corpus asks for the body
  unchanged, that is a gap. MitCad's only corner chamfer is for sheet metal, and it has
  no feature that cuts a solid's corner off by a plane, so `vertex_chamfer` is skipped
  (17 items).
- `adapters/fusion.py` drives Autodesk Fusion through its MCP server, which Fusion runs
  inside the program on 127.0.0.1 when it is turned on in Fusion's preferences: one Fusion
  process, one item at a time, each in a new document set to direct modelling (no
  timeline) and closed without saving; nothing is saved to Autodesk's cloud.
  `adapters/fusion_worker.py` is loaded into Fusion's own Python and builds each recipe
  with Fusion's API; it is given the id and the recipe and nothing else. Every length and
  angle is passed to a feature as text with its unit ("0.05 mm", "2.86 deg"): given as a
  bare number, Fusion rounds it to the precision it displays. Primitives are the API's
  primitive bodies (its temporary B-rep manager: box, cylinder or cone, sphere, torus)
  added to the design, since Fusion's own Box, Cylinder, Sphere and Torus features cannot
  be made from its API. The API's torus is made about the world origin whatever centre it
  is given (its surface, box and centre of mass are all there), so the adapter makes it at
  the origin and moves it into place with the same manager's transform; until that was
  found, the full run made every torus as a Revolve of a circle, and that run is the
  comparison given above. Join, cut and intersect are Combine. Extrude, revolve, sweep and
  loft are Fusion's features on a sketch drawn on a construction plane in the recipe's
  plane, with the feature's own join, cut or intersect on the target body; fillet,
  chamfer, shell, draft, offset face (Press Pull of faces), delete face, hole, mirror,
  split, scale and move are Fusion's features of those names, with tangent chains off.
  An edge or a face is picked with Fusion's search for entities near the recipe's point
  and Measure's minimum distance from each to it: the nearest within a quarter of the
  pick's margin (for an edge, with any piece of it split at the point). A chamfer with
  two distances is built unflipped and, if its edge on the `d1_face` is not `d1` from the
  picked edge, built again flipped from the body as it was. A sketch in which Fusion
  finds other than one region is refused in the adapter's words ("the sketch of the
  profile has 0 regions": 7 `sketch.loft_top` items, all `subtol`). Some steps are
  composed, and those rows test the commands named here:
  - `pattern_*`: Fusion's Rectangular or Circular Pattern of a copy of the patterned
    step's tool body, then Combine of the copies with the target;
  - `roundtrip`: STEP export of the design, the document closed, and the file imported
    into a new document;
  - inertia: the physical properties at very high accuracy, which give the moments about
    the world origin for the body's material, with the products as tensor entries; moved
    to the centre of mass with Fusion's own mass and centre, converted to density 1 with
    the body's volume over its mass, and to the corpus's sign for the products;
    interference: the volumes of the bodies Fusion's Interference finds, coincident faces
    left out; clearance: Measure's minimum distance.

  `valid` says every body is a solid (`isSolid`, closed): Fusion's API has no other check
  of a body. `bodies` counts the lumps of the solid bodies; Fusion puts pieces that do not
  touch in bodies of their own, so it is also Fusion's body count. Volume, area, centre of
  mass and box are Fusion's physical properties at very high accuracy and its tight box. A
  feature Fusion cannot make raises an error from the API call, recorded as refused with
  Fusion's words, including its "InternalValidationError" (22 items: a mirror joined to
  a body it does not touch, 16, and primitives with a zero or negative size, 6); only its
  "UnexpectedError", an exception inside Fusion, is a crash. Fusion's Move takes faces in
  its API, but it fails ("featVec.size() > 0") in a parametric design and ends the Fusion
  process in direct modelling, on a plain box face too, so `move_face` is skipped (72
  items); it has no feature that cuts a solid's corner off by a plane, so `vertex_chamfer`
  is skipped (17). Fusion's MCP server wraps the script's output in a new writer on every
  call and never takes it off; after some 400 calls the output is lost without an error,
  so each call first shortens that chain, and the worker writes each observation to a
  file that the adapter reads.
- Fusion's meshes (`--mesh`) are its mesh calculator's, asked for a surface tolerance of
  1e-5 of the part's size, which is the chord recorded, and measured with
  `cadexact.mesh`; they were made only for the items first judged wrong. On a cylinder of
  radius 0.05 or 50 the calculator keeps to the tolerance asked for. On five of six
  wrong bodies tried whose edges include curves where two surfaces cross, the mesh's
  volume settled between 8 parts in 10^6 and 3 in 10^4 away from the expected one as the
  tolerance shrank to 1e-7 of the size, so on such bodies it settles little.
- Each file up to SolidCraft 0.56.0, and FreeCAD's, joins two runs of one program: the
  items kept from corpus 0.4.0, and the feature chains added in 0.5.0. SolidCraft 0.57.0
  and later, every MitCad release and Fusion were run on the whole corpus at once. All
  were run on Windows 11 with a limit of 120 s per item, on a machine that other work
  shared: SolidCraft, FreeCAD and MitCad several processes at a time, Fusion one item at
  a time in one Fusion process, started again every 1,000 items and after any item that
  got no answer. Fusion's 861 items with a torus were then run again with the torus
  placed as above, the items judged wrong again with a mesh, and the 4 that got no
  answer once more, with no answer again. Its version is the one its API reports.
