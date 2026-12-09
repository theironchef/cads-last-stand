# cads-last-stand

**CAD's last stand.** A stress corpus for CAD programs in which every answer is known
exactly.

Each item asks a program to build a shape, and carries the shape's volume as a closed
form with certified decimal bounds. Nothing in the corpus was produced by a CAD program,
nothing depends on one, and the expected values contain no floating-point number.

```
9,992 items   98 families   18 subsystems   3 sizes   6 placements
9,859 with a known volume: 7,432 as c0 + c1·π + c2·π² (each with a Lean theorem), 1,353 with
roots, arctangents or arcsines, 1,074 between proven bounds (no closed form exists)
384 ask for more than a volume: six moments of inertia, or what two bodies share and how far apart they are
91 are written to a STEP file and read back before they are measured
tolerance 1e-5 mm   size box 1000 m   budget 10,000 items
```

## Why

Stress corpora usually compare a program with itself, with another program, or with a
body count. A 10,000-item corpus of that kind let two programs both "pass" 702 items on
which their volumes disagreed, some by a factor of two, and it could not say which was
right. This one can. [DESIGN.md](DESIGN.md) has the reasoning; the short version:

- **An item is three things**: a neutral build recipe, a reference solid, and exact
  expected values. They are checked against each other.
- **Tolerance is stated**, and the allowed error follows from it:
  `band = τ × area + 1e-9 × volume`.
- **The mathematics decides what may be refused.** A radius of zero must be refused. A
  feature below tolerance may be merged, built or refused. A full round, a tangent boss
  or a pyramid's apex must be built. A wrong body is never accepted.
- **One parameter moves at a time**, through zero, densely around the tolerance, at three
  sizes and up to six placements.
- **The hard cases get the items.** Three quarters of the corpus is in two kinds of
  family. In one a surface pair goes singular: a tangency along a whole circle, an
  intersection curve that crosses itself, a sliver that vanishes. In the other, the
  feature chains, rounds, chamfers, shells, drafts, holes, patterns and mirrors are
  stacked on one part in more than one order, and one of them is pushed to the point
  where it stops fitting: a wall as thick as the round inside it, a round that reaches
  the next feature.
- **Programs are observed, not graded by their adapter.** Verdicts are computed from raw
  observations and recomputed when the corpus is corrected.

## Use

Python 3.10 or later, standard library only.

```
python -m cadexact.gen --check                 # the corpus files are what the generator writes
python -m cadexact.verify                      # closed forms against reference solids
python -m unittest discover -s tests
python -m cadexact.judge results/FILE.jsonl    # judge one program's results
python -m cadexact.judge A.jsonl B.jsonl       # and list where programs agree against the corpus
```

To run a program, write an adapter: [adapters/README.md](adapters/README.md) is the whole
contract. `adapters/solidcraft.py`, `adapters/freecad.py` and `adapters/mitcad.py` are
working ones. SolidCraft and FreeCAD have unrelated kernels; MitCad, like FreeCAD, is
built on Open CASCADE.

## See an item

`viewer/index.html` draws any item from its reference solid alone: the unions, cuts and
intersections of simple solids are turned into a distance function and ray-traced in the
browser. No CAD program is involved, so what you see is the corpus's own answer.

```
python -m http.server          # in the repository folder
# then open http://localhost:8000/viewer/
```

Drag to turn, wheel to zoom, and use *Cut away* to look inside hollow parts.

## The site

`python -m cadexact.site` writes a static site into `_site/`, three parts under one
navigation: the **report** on the newest version of each program (and the programs side
by side on the items all of them were asked), the **history** of every version, and the
**shapes** viewer above with what each program did on the item
you are looking at. Every file in `results/` is judged again with today's corpus, so the
site shows what `python -m cadexact.judge` prints.

```
python -m cadexact.site
python -m http.server --directory _site
```

`.github/workflows/pages.yml` builds the same site on every push to `main` and publishes it
with GitHub Pages. To add a program or a version, commit `results/<program>-<version>.jsonl`;
`results/runs.json` holds display names and release dates.

## Layout

| | |
|---|---|
| `corpus/items.jsonl` | the corpus: one item per line |
| `corpus/manifest.json` | counts and the SHA-256 of the items file |
| `cadexact/exact.py` | exact real numbers and certified enclosures, integers only |
| `cadexact/solid.py` | reference solids and proven volume brackets |
| `cadexact/numeric.py` | numerical integration, the one module with floats, used only to cross-check |
| `cadexact/fam_*.py` | the families: recipe, reference solid and closed forms side by side |
| `cadexact/shapes.py` | turned bodies and rounded blocks with their exact volumes: what the feature chains are made of |
| `cadexact/depth.py` | how deep each family is built: where the 10,000-item budget goes |
| `cadexact/quad.py` | proven bounds on the integrals that have no closed form |
| `cadexact/gen.py` | the generator |
| `cadexact/verify.py` | closed forms against reference solids |
| `cadexact/judge.py` | verdicts and reports |
| `cadexact/mesh.py` | exact measurement of an exported mesh |
| `cadexact/leangen.py` | writes the Lean theorems |
| `lean/` | Lean 4 + Mathlib: enclosures of every Tier A value, and the laws |
| `adapters/` | the adapter contract and adapters |
| `viewer/` | a web page that draws each item from its reference solid |
| `cadexact/site.py`, `site/` | the static results site and its page |
| `results/` | raw observations, one file per program and version |
| `docs/DERIVATIONS.md` | where each closed form comes from |

## An item

```json
{
  "id": "bool.hole.…", "family": "bool.hole", "subsystem": "boolean",
  "class": "regular", "accept": ["exact"],
  "axes": {"scale": "1", "pose": "origin"},
  "brief": "A 60 x 40 x 25 block with a through hole of radius 5 …",
  "build": [{"op": "box", …}, {"op": "cylinder", "mode": "cut", …}],
  "reference": ["diff", ["box", …], ["pose", …, ["cyl", "5", "25"]]],
  "expected": {
    "bodies": 1,
    "volume": {"exact": "60000 - 625*pi", "lo": "58036.5045915063792259608",
               "hi": "58036.5045915063792259609", "tier": "A", "lean": "CadExact.Values.v_…"},
    "area": {…}, "centroid": […], "bbox": {…},
    "measures": {"ixx": {…}, …}
  },
  "band": {"volume": "…", "area": "…", "measures": {"ixx": "…", …}},
  "stages": […], "traps": {…}, "discrimination": "…", "weak": false
}
```

## What is verified

| | how |
|---|---|
| the corpus is reproducible byte for byte | CI regenerates and compares |
| every published bound encloses its closed form | integer interval arithmetic; for the 7,432 Tier A volumes and every other value of that form (5,239 theorems), Lean 4 with Mathlib |
| every proven enclosure (Tier P) contains the true value | by hand, in docs/DERIVATIONS.md; **not** machine-checked |
| the rules used in the derivations (join, cut, contact, move, turn, scale) | Lean 4 with Mathlib |
| each volume formula matches its reference solid | proven brackets and numerical integration to 0.4% |
| each moment of inertia matches its reference solid | numerical integration of the second moments, in every placement, to 1% of their sum |
| the volume two overlapping bodies share | checked as a solid of its own where it is thick enough to sample |
| area and centre-of-mass formulas | derived by hand; **not** cross-checked here. Most feature chains on blocks give only an upper bound on the area |
| that a formula is the reference solid's volume, formally | **not done**; the ball and the block show the shape of it |

See [DESIGN.md §11](DESIGN.md#11-what-is-verified-and-what-is-not) for the limits.

## Results

Raw observations live in `results/`. Three programs were run on all 9,992 items of corpus
0.5.0: SolidCraft in fourteen releases from 0.50.0 to 0.59.0, FreeCAD 1.1.4, and MitCad in
ten releases from 0.76.0 to 0.85.0:

| on the 9,696 scored items all three were asked | must-build items | built exactly | gaps | defects, all items |
|---|---|---|---|---|
| SolidCraft 0.59.0 | 7,077 | 6,181 (87.3%) | 828 (11.7%) | 89 of 9,696 (0.92%) |
| FreeCAD 1.1.4 | 7,077 | 5,374 (75.9%) | 645 (9.1%) | 1,425 of 9,696 (14.70%) |
| MitCad 0.85.0 | 7,077 | 6,640 (93.8%) | 298 (4.2%) | 194 of 9,696 (2.00%) |

There is no single pass rate. A program may decline a request that mathematics lets it
decline, so the report gives three things apart: how many of the items that **must
build** were built exactly, how many were **gaps** (a valid request refused), and how
many **defects** it handed over (a wrong body, a body its own check rejects, the right
body with a wrong number, or no answer). Items with more than one right answer are shown
by what the program chose and are not scored. SolidCraft agrees with no other program
against the corpus; FreeCAD and MitCad, both built on Open CASCADE, agree with each other
against it on 13 items, where the expected values were derived again and stand. This is
not a ranking: the adapters differ, and all three were written by the corpus's author.
[results/README.md](results/README.md) has the breakdown, each program's releases side by
side, what each program fails on, and what the runs changed in the corpus.

## Adding a family

A family is one function in `cadexact/fam_*.py` that returns the recipe, the reference solid
and the closed forms for one parameter set. Then:

```
python -m cadexact.gen        # regenerate the corpus
python -m cadexact.verify     # the closed form must agree with the reference solid
python -m cadexact.leangen    # regenerate the Lean theorems
```

A family is admitted only with a closed form. A shape whose volume is known only
numerically does not belong here.

## Licence

Apache-2.0.
