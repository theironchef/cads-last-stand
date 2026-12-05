# Derivations

Where each closed form comes from. The code in `cadexact/fam_*.py` is the definition; this
page is the argument a reader can check by hand. Three rules are used throughout, and
`lean/CadExact/Laws.lean` proves them:

- **join**: V(A ∪ B) = V(A) + V(B) − V(A ∩ B)
- **cut**: V(A \ B) = V(A) − V(A ∩ B)
- **contact**: if A and B meet only in a face, an edge or a point, V(A ∪ B) = V(A) + V(B)

together with: moving or turning a solid keeps its volume, and scaling it by s multiplies
the volume by s³.

Every formula below is also compared with its reference solid by `python -m cadexact.verify`
(a numerical integration and a proven bracket). Areas and centres of mass are derived
here by hand and are **not** covered by that comparison; see "What is not cross-checked"
at the end.

## Building blocks

| solid | volume | area |
|---|---|---|
| block a × b × c | abc | 2(ab + bc + ca) |
| cylinder r, h | π r² h | 2π r (r + h) |
| sphere R | 4/3 π R³ | 4π R² |
| frustum r0, r1, h | π h (r0² + r0 r1 + r1²) / 3 | π (r0² + r1²) + π (r0 + r1) √(h² + (r0 − r1)²) |
| torus R, r | 2π² R r² (Pappus: disc area π r² times path 2π R) | 4π² R r |
| spherical cap, height h of sphere R | π h² (3R − h) / 3 | 2π R h (curved part) |
| circular segment, chord at distance d from the centre of radius r | r² acos(d/r) − d √(r² − d²) | |
| lens of two circles of radius r, centres p apart | 2 r² acos(p / 2r) − (p/2) √(4r² − p²) | |

## Booleans

- **bool.hole, bool.blind, bool.boss**: a cylinder wholly inside (or on) a block; cut
  subtracts π r² × depth, join adds π r² h by the contact rule.
- **bool.steinmetz** (two cylinders of radius r at right angles): a horizontal slice at
  height z of the common part is a square of side 2√(r² − z²), so
  V = ∫ 4 (r² − z²) dz over [−r, r] = 16 r³ / 3. The surface is four cylinder patches;
  unrolled, each is bounded by a sine arch: A = 16 r². Join and cut follow from the rules.
- **bool.steinmetz3** (three cylinders): the common part is 8 (2 − √2) r³ (the classical result).
- **bool.napkin** (a sphere R bored by a cylinder r through the centre): with half-height
  k = √(R² − r²), the washer at height z has area π ((R² − z²) − r²) = π (k² − z²), so
  V = 4/3 π k³. R and r do not appear on their own: the corpus picks pairs with the same k
  and expects equal volumes.
- **bool.torus_half**: by symmetry, half of 2π² R r².
- **bool.cap**: the sphere less the cap formula.
- **bool.lens** (spheres R1, R2, centres d apart, |R1 − R2| < d < R1 + R2): two caps that
  share the circle where the spheres meet,
  V = π (R1 + R2 − d)² (d² + 2d (R1 + R2) − 3 (R1 − R2)²) / (12 d).

## Contact

In each of these the gap g (or e) runs through zero. The expected volume is continuous
in the gap. Whether the result is a solid is not, and that is the point.

- **contact.wall**: a hole whose side is g from a wall. For g ≥ 0 the removed volume is
  the whole cylinder; for g < 0 it is the cylinder less the circular segment that lies
  outside the block, times the thickness. At g = 0 the remaining wall has zero thickness
  along one line: the regularised result is still a solid (class `degenerate`).
- **contact.boss**: the boss's base stays on the face for every g ≥ 0, so the volume is
  constant; at g = 0 its base circle is tangent to the face's edge.
- **contact.flush**: a box pocket; e only changes how far the tool passes the side face.
- **contact.edge**: two cubes; for e > 0 the overlap is a square bar e × e × side. At
  e = 0 they share one edge. The union's point set exists, but no neighbourhood of a point
  on that edge is a half-space or a ball: it is not a manifold solid (class
  `nonmanifold`). Two bodies of the right total volume, or a refusal, are both accepted.
- **contact.void**: a sphere cut from inside a cube. g > 0 leaves a sealed void (one body
  with two shells); g < 0 opens it through the face, and the removed volume is the sphere
  less a cap of height |g|.
- **contact.coaxial**: coincident cylindrical faces; the formulas are differences of
  cylinder volumes.
- **contact.ball**: a sphere resting on a face; for g < 0 the sunk cap is not counted twice.

## Blends

- **blend.fillet_edges**: rounding a convex right-angled edge with radius ρ removes a
  prism whose cross-section is a square of side ρ less a quarter disc: (1 − π/4) ρ² per
  unit length. With k edges of length c: V = abc − k (1 − π/4) ρ² c.
- **blend.fillet_all**: the rounded block is the Minkowski sum of the block shrunk by ρ on
  every side and a ball of radius ρ. With A = a − 2ρ, B = b − 2ρ, C = c − 2ρ (Steiner):
  V = ABC + 2ρ (AB + BC + CA) + π ρ² (A + B + C) + 4/3 π ρ³,
  S = 2 (AB + BC + CA) + 2π ρ (A + B + C) + 4π ρ².
  At ρ = half the shortest side, two faces vanish; for a cube the result is a sphere.
- **blend.fillet_rim**: the removed ring is the solid of revolution of the square-less-
  quarter-disc region. Integrating 2π x over that region:
  removed = 2π [ ρ² (r − ρ/2) − π ρ² (r − ρ) / 4 − ρ³ / 3 ].
  This is where the π² terms in the corpus come from.
- **blend.chamfer_edge**: removes a triangular prism d1 d2 c / 2. The centre of mass
  follows from the prism's own centroid, a third of the way in from the edge; swapping d1
  and d2 keeps the volume and moves the centre of mass, which is why the corpus checks it.
- **blend.chamfer_rim**: removed = π d² (r − d/3) (a triangle revolved, by Pappus).

## Offsets and draft

- **offset.shell_box**: outer block less the inner block (a − 2t)(b − 2t)(c − 2t), or
  (a − 2t)(b − 2t)(c − t) with the top open. When t reaches half the shortest side the
  cavity closes; beyond that there is no shell (class `invalid`).
- **offset.shell_sphere**, **offset.shell_cylinder**: differences of the primitives.
- **offset.face**: the block's height becomes c + d.
- **draft.box**: each side leans in by s per unit height, so the section at height z is
  (a − 2sz)(b − 2sz). Integrating from 0 to c:
  V = c [ ab − sc (a + b) + 4/3 s² c² ].
  When 2sc equals the shorter side the top face is a line (or a point for a square base).

## Patterns

- **pattern.linear**: n holes of radius r with gap e between neighbours (pitch 2r + e).
  For e ≥ 0 the removed volume is n cylinders. For e < 0 neighbours overlap in a 2D lens:
  removed area = n π r² − (n − 1) lens(r, 2r + e).
- **pattern.circular**: n separate holes: π R² c − n π r² c.
- **pattern.mirror**: two blocks, less their overlap when g < 0.
- **pattern.split**: two bodies whose volumes add to the block's.

## Interaction

- **combo.fillet_shell**: the rounded block of side a, b, c and radius ρ is the set of
  points within ρ of the block shrunk by ρ. Its inward offset by t is the set of points
  within ρ − t of the same shrunk block: again a rounded block, of sides a − 2t, b − 2t,
  c − 2t and radius ρ − t. So rounding and then hollowing gives
  V = RB(a, b, c; ρ) − RB(a − 2t, b − 2t, c − 2t; ρ − t) for t < ρ, and a plain block for
  the cavity when t ≥ ρ. Hollowing first leaves the cavity a plain block whatever ρ is:
  V = RB(a, b, c; ρ) − (a − 2t)(b − 2t)(c − 2t). That order is admitted only when the
  corner round clears the cavity's corner, (ρ − t) √3 < ρ.

## What is not cross-checked

`cadexact.verify` compares **volume** closed forms with the reference solids. It does not
compute surface area or centre of mass of a reference solid. So an error in an area or
centroid formula on this page would not be caught by this repository's own checks. Two
things limit the damage:

1. area and centre of mass never decide a verdict: they are reported as secondary measures;
2. a wrong formula shows up as every program disagreeing with the corpus in the same way,
   which `cadexact.judge` with two or more results files lists as a corpus dispute.

Two unrelated kernels have been run (results/README.md). They reproduce the area on every
exact result and the centre of mass on all but one, and there is no corpus dispute. That
is evidence for the formulas, not proof.
