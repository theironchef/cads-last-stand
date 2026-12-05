# Design

This corpus asks one question of a CAD program: *given a request whose answer is known
exactly, did you build that answer?* Everything below follows from wanting the word
"known" to be literally true, for any program, on any machine, every time.

## 1. What went wrong before

Three earlier efforts shaped this one.

**A 10,000-item random stress corpus**, run on two programs (SolidWorks and SolidCraft):

| observation | consequence here |
|---|---|
| 8,930 of 10,000 items had no closed-form volume, so "correct" meant only "the right number of bodies" | every scored item has an exact expected volume |
| of 6,239 items that both programs passed with a volume, 702 differed between the two by more than 1e-4, some by a factor of two; the corpus could not say which was right | an item with no known answer is not an item |
| 4,720 items allowed a refusal, so a program could pass nearly half the corpus by declining | a refusal passes only where the mathematics says no solid exists or the feature is below tolerance |
| failures clustered at gaps of −τ, +τ and +2τ (5 to 16%) and were near zero at "exact" and at ±1e-6 | gaps are swept in ladders through zero, dense around τ |
| the two programs failed in different places (self-touching bodies 14% vs 4%; features at a seam 4% vs 10%; variable fillets 6% vs 29%) | results are broken down by subsystem, not summed to one number |
| items were random, so two failures were rarely comparable | families: one shape, one parameter moved at a time |
| a result recorded a verdict; when a rule changed, old results were stale | results record observations; verdicts are recomputed |

**Ten hand-derived "acid tests"**, run on three programs: analytic expected values made
cross-program comparison meaningful for the first time, but ten points cannot locate a
cliff, a hand derivation can be wrong with nothing to catch it, and each test needed
program-specific files.

**A long run of bug reports and fixes** against one kernel: almost every defect lived at a
boundary: tangency, coincidence, a face shrinking to nothing, a feature the size of the
tolerance, a seam or a pole, a body far from the origin.

## 2. An item is three descriptions of one thing

```
build      what a program is asked to do      a neutral recipe: box, cut a cylinder, fillet this edge
reference  what the answer is, as a point set  unions, intersections and differences of simple solids
expected   what the answer measures            exact closed forms: volume, area, centre of mass, box
```

They are written separately and checked against each other:

- `expected` against `reference`: numerically and with proven brackets (`cadexact.verify`);
- `expected`'s digits against its closed form: in Lean, for every value of the form
  c0 + c1 π + c2 π² (`lean/`);
- `build` against `reference`: by a CAD program. That is the test.

A program is never compared with another program, and never with a number that some
program produced.

## 3. No floating point in the expected values

Expected values are expressions over the rationals, π, square roots and arctangents
(`cadexact/exact.py`), evaluated by interval arithmetic on integers with outward rounding.
Each published bound is a decimal string that is proven to lie on its side of the true
value. The generator has no clock, no random numbers and no floats: run anywhere, it
writes the same bytes, and CI checks that (`cadexact.gen --check`).

Values come in three tiers:

- **Tier A**: c0 + c1 π + c2 π² with rational coefficients. Three fifths of volumes. Each has a
  Lean theorem.
- **Tier B**: values with a square root, an arctangent or an arcsine (lens-shaped overlaps,
  three crossing cylinders, slots in round faces). Certified by the interval arithmetic only.
- **Tier P**: values with no elementary closed form (two crossing cylinders of unequal
  radius are an elliptic integral). The expected value is `between(lo, hi)`: two exact
  numbers and a proof that the true value lies between them. The proof is by hand, in
  docs/DERIVATIONS.md; a volume enclosure is never more than 20 tolerance bands wide and
  usually under a thousandth of one. Tier P exists so that a singular case can have neighbours: the
  equal-radius crossing has a closed form, and radius + 0.00001 does not.

## 4. Tolerance is part of the question

A CAD kernel works to a resolution. Pretending otherwise produces tests that punish
correct behaviour. The corpus fixes:

- **τ = 1e-5 mm**, the reference modelling tolerance: two points closer than τ may be
  treated as one;
- **a size box of 1000 m** about the origin: every item fits inside it.

From τ follows the **band** on volume. If every face of a body lies within τ of where it
should be, the volume is off by at most τ × area, to first order. So

```
band = τ × area + 1e-9 × volume
```

The second term allows for arithmetic. A reported volume inside the band is `exact`; no
tuning, no per-program allowance. Volume is forgiving in this sense: it moves smoothly
with the boundary. Area does not (a hole that overlaps its neighbour by 1e-5 mm and one
that just touches it differ by a slot's worth of wall), which is why area is a secondary
measure and is not compared at all inside tolerance.

## 5. What should be rejected, what may be, and what must not be

Each item has a class. The class is decided by mathematics, never by what programs do.

| class | meaning | accepted verdicts |
|---|---|---|
| `regular` | a solid, every feature well above τ | `exact` |
| `degenerate` | a solid whose topology is special: a tangent contact, a face shrunk to a line, a cube rounded into a sphere | `exact` |
| `subtol` | a gap, overlap or feature of size ≤ τ | `exact`, `snapped`, `refused` |
| `nonmanifold` | the regularised result is not a manifold solid (two cubes sharing an edge) | `exact`, `split`, `refused` |
| `empty` | the result is nothing (a cut that removes everything) | `empty`, `refused` |
| `invalid` | the request has no solid answer (radius 0, a shell thicker than the body) | `refused` |
| `convention` | programs legitimately differ (a draft past the apex) | recorded, not scored |

And every observation gets a verdict:

| verdict | |
|---|---|
| `exact` | right body count, volume in the band |
| `snapped` | the body left when a sub-tolerance feature is merged away; nothing at all, when the whole result is nowhere thicker than τ |
| `split` | the right volume in more bodies (a non-manifold contact resolved by separating) |
| `empty` | no body |
| `refused` | a deliberate error, nothing built |
| `wrong` | a body that is none of the above |
| `invalid-body` | the program's own check rejects what it built |
| `crash`, `hang` | |
| `skipped` | the adapter cannot express the item |

Three rules carry most of the weight:

1. **`wrong`, `invalid-body`, `crash` and `hang` are never accepted, in any class.** A
   program may decline. It may not hand over a bad body and call it good.
2. **Declining an `invalid` request is the only pass.** "Success, nothing changed" is
   `wrong`: the caller believes the fillet exists.
3. **Declining a `regular` or `degenerate` request fails, but is reported apart from
   defects.** The report separates *capability gaps* (refusals of valid requests) from
   *defects* (rule 1). They call for different work and must not be averaged.

`degenerate` is deliberately strict. A full round, a tangent boss, a pyramid's apex are
ordinary engineering shapes, the answer is a perfectly good solid, and they are where
kernels break.

## 6. Ladders, sizes and placements

- **Ladders.** A family names one length that changes the topology at zero: a wall
  thickness, an overlap, the distance of a radius from its limit. The corpus builds it at
  ±1e-2, ±1e-4, ±2e-5, ±1e-5, ±1e-6 and 0. The gap is absolute; it is not scaled with
  the part, because τ is not.
- **Sizes.** Each family's main cases, and the ladder steps at and next to τ, are built at
  scales 0.01, 1 and 1000 (parts from 0.1 mm to 100 m); the other ladder steps at scale 1
  only. Outside the ladders the smallest feature a `regular` item asks for is 100 τ.
  Inside them `regular` starts at 2 τ: one step above the tolerance is exactly where a
  program has to commit.
- **Placements.** `origin`; `far` (shifted 100 to 200 m, where absolute and relative
  tolerances part ways); `turned` (a rotation with exact decimal entries, so no face is
  axis-aligned); `turned+far`. One placement per item in rotation, and each family's
  first case in all four: an **orbit**, whose members must agree with each other. That is
  a check that needs no expected value at all.
- **Depth.** The corpus has a budget of 10,000 items and does not spend it evenly
  (`cadexact/depth.py`). A family at depth 1 builds every case in all four placements; at
  depth 2 also every ladder step at every size; at depth 3 also eight more steps (±1e-3,
  ±5e-5, ±5e-6, ±3e-6) and two more placements, `skew` and `skew+far`, a rotation that
  leaves no axis in a coordinate plane. Depth follows the mathematics: a family is deep
  when its swept number passes through a self-crossing or pinching intersection curve, a
  tangency along a whole curve, a vanishing face or wall, or two features meeting. Three
  fifths of the corpus is in families at depth 2 or 3. Depth never changes an expected
  value or a class.

## 7. Can the measurement see the fault?

A volume check is blind to a feature smaller than its band. Each item therefore lists
**traps**, the volumes of the likeliest wrong answers (the step did nothing; an earlier
stage), and its **discrimination**: the distance from the right volume to the nearest
trap, in bands. Below 4 the item is flagged `weak`, and the report says so instead of
counting a pass that proves nothing. Weak items still earn their place: a crash, an
invalid body or a wrong body count is visible at any size.

Beyond the final volume, an adapter may report:

- **stage volumes** after every step, which turn "wrong" into "wrong from step 2";
- **area, centre of mass, bounding box**: secondary, never deciding a verdict;
- **an exported mesh**, which `cadexact/mesh.py` measures with exact rational arithmetic.
  It is a second channel: the kernel's mass properties and its tessellator rarely share a
  bug, so disagreement between them is a finding whichever is right.

## 8. Adapters observe; the judge decides

`adapters/README.md` is the whole contract. An adapter translates the recipe, runs it,
and records what happened. It never reads an expected value and never issues a verdict.
`cadexact.judge` computes verdicts from the corpus of the day, so old results are re-judged
when a class or a band is corrected, and an adapter cannot be tuned to the answers.

Selection is by a point exactly on the edge or face, with a stated margin to every other
candidate. No names, no indices, no "the third edge": those are the program's business.

## 9. When the corpus is the suspect

Given two or more results files, the judge lists **corpus disputes**: items where
programs agree with each other to nine digits and the corpus calls them wrong. Either
they share a defect or the expected value is mistaken. Each one is re-derived by hand
before anything else is concluded. An expected value is changed only when its derivation
is shown to be wrong, never to match a program.

## 10. What each family stresses

| subsystem | families | the part of a kernel under load |
|---|---|---|
| primitive | box, cylinder, sphere, cone, torus | surface construction, seams and poles, mass properties, extreme proportions |
| boolean | hole, blind, boss | face-face intersection in general position; imprint and merge |
| intersection | steinmetz, steinmetz3, napkin, torus_half, cap, lens | surface-surface intersection: singular curves, curves through tangent points, a curve shrinking to a point |
| intersection | isect.cyl_angle, cyl_ratio, cyl_offset, viviani, cone_ball, torus_plane | the same pairs swept through the singular case by one number: crossing angle down to 4.3°, radius ratio through 1, axis offset to 0, a tangent point moved in and out, a cone's apex inside a sphere, a plane tangent to a torus along a circle |
| intersection | isect.sphere_torus, torus_cyl, cone_inball, ball_bore, cone_cyl | coaxial surfaces of revolution tangent along a whole circle: the intersection is one circle counted twice, then two a hair apart; rings that vanish; a body cut in two all the way round |
| intersection | isect.villarceau | a torus cut by a plane that touches it at two points: the section is two circles that cross, between two separate ovals and two nested curves |
| seam | slot_cyl, pole_notch, torus_meridian | cuts placed at and next to a round face's seam and a sphere's poles, at 0°, 90°, 180° and 270° |
| contact | wall, boss, flush, edge, void, coaxial, ball | coincidence and tangency detection, zero-thickness walls, non-manifold results, voids |
| contact | torus_stack, cyl_parallel, apex, ball_in_ball | contact along a circle and along a line; a cone's apex on a face; tangency from inside |
| blend | fillet_edges, fillet_all, fillet_rim, chamfer_edge, chamfer_rim | rolling-ball blends, vertex blends, faces consumed by a blend, limits |
| offset | shell_box, shell_sphere, shell_cylinder, face | offsetting, self-intersection as the offset reaches the medial surface |
| draft | box | face replacement, a face collapsing to a line or point |
| pattern | linear, circular, mirror, split, ring_touch | feature replay, instances that touch or merge, scaling with count; instances that merge into a closed ring and cut the body in two |
| interaction | combo.fillet_shell | two features in both orders: an offset of a blended skin, a blend beside a cavity |
| interaction | combo.hole_shell, draft_hole, fillet_hole | a hole and a hollowing, a draft or a round, in both orders, moved until they touch and then overlap; where the order matters the other order's volume is a trap |
| interaction | combo.cross_holes | two holes at right angles: radius ratio through 1, axes missing by a hair, walls touching at a point and then opening a window |
| validation | refuse.input | input checking: the program must say no |

The corpus should grow by new axes, not by repeats. Within a family every item differs
from its neighbour in one thing; a new family for the same surface pair is worth having
when it moves a different number through the singular case (angle, radius ratio, offset,
seam position), because each of those is a different branch of an intersection routine.
Pairs of features are where order effects live, and many pairs keep a closed form (an
inward offset of a rounded block is a rounded block; a hole through a drafted block is a
cylinder less a part of a wedge). The interaction families are the place to add more.

Not yet covered, with the exact answer each would use: sketched profiles and extrusions (areas
by Green's theorem: rational for polygons and Bézier curves); revolves and sweeps
(Pappus); helices and threads; variable-radius blends (no closed form in general: orbit
and symmetry relations only); moments of inertia (closed forms exist for every family
here); file round-trips (measure, export, import, measure again: an orbit); history
rebuilds (change a parameter and return: an orbit); assemblies.

## 11. What is verified, and what is not

| claim | checked by | strength |
|---|---|---|
| the generator is deterministic | `cadexact.gen --check` in CI | exact |
| each published bound is on the right side of its closed form | interval arithmetic on integers | exact, trusting `exact.py` |
| the same, for Tier A | Lean 4 with Mathlib, one theorem per value | machine-checked, trusting nothing in this repository |
| each Tier P enclosure contains the true value | a hand proof (docs/DERIVATIONS.md), integer quadrature (`quad.py`), and a 30-digit numerical integration run once when the family was written | by hand; not machine-checked |
| the rules for join, cut, contact, move, turn, scale; the volumes of a ball and a block | Lean 4 with Mathlib | machine-checked |
| each volume closed form is the volume of its reference solid | proven subdivision brackets (wide) and numerical integration (0.4%) | numerical: catches a wrong formula, not a wrong 6th digit |
| the same, formally | not done | open |
| area and centre-of-mass closed forms | hand derivation only | unverified here; secondary measures |
| the recipe denotes the reference solid | reading; then every program that builds it | by agreement |

The gap is the fifth row: Lean checks the arithmetic and the laws, not that
"16 r³ / 3" is the volume of two crossing cylinders. Closing it means formalising each
family's integral. The ball and the block are done as examples of what that looks like.

## 12. Reading a report

```
by subsystem      pass / scored, and how many were defects
by class          the same, by what the mathematics says
secondary         area, centre of mass, box, mesh: agreement on exact results
volume digits     how many digits of the expected volume were reproduced
failures          one line each, with the program's own message
```

A pass rate is the least useful line. Read the defects first (`wrong`, `invalid-body`,
`crash`, `hang`), then the refusals of `regular` and `degenerate` items, then the
secondary disagreements.
