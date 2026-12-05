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

## Intersections swept through a singular case

Each of these takes one surface pair and moves one number through the value at which the
intersection curve changes shape: it crosses itself, pinches, or shrinks to a point.

- **isect.cyl_angle** (two cylinders of radius r whose axes cross at an angle θ): a plane
  parallel to both axes at height z cuts each cylinder in a strip 2√(r² − z²) wide. Two
  strips of width w crossing at θ share a parallelogram of area w² / sin θ, so
  V = ∫ 4 (r² − z²) / sin θ dz over [−r, r] = 16 r³ / (3 sin θ). Every face of the common
  part lies on a cylinder whose axis passes through the origin, so the outward normal at a
  point p satisfies p·n = r, and the divergence theorem gives 3V = r A: A = 16 r² / sin θ.
  The sines and cosines are exact decimals: the real and imaginary parts of (3 + 4i)ⁿ / 5ⁿ.
- **isect.cyl_ratio** (radii a ≥ b, axes at right angles): the slice at height z is a
  rectangle 2√(a² − z²) by 2√(b² − z²), so V = 8 ∫ √((a² − z²)(b² − z²)) dz over [0, b].
  For a ≠ b this is an elliptic integral with no elementary closed form; it is given
  between proven bounds (see "Proven bounds" below). The integrand is concave: with
  u = √(a² − z²) and v = √(b² − z²),
  (uv)″ = (2 z² u² v² − a² v⁴ − b² u⁴) / (u³ v³), and a² v⁴ + b² u⁴ ≥ 2ab u² v² ≥ 2 z² u² v²
  because z ≤ b ≤ a.
  **Area.** The part of the wide cylinder inside the narrow one has area
  W = 8a ∫ √((b² − y²) / (a² − y²)) dy over [0, b]; the integrand is the square root of
  1 − (a² − b²) / (a² − y²), which is concave and positive, so it is concave too. On the
  wide cylinder p·n = a and on the narrow one p·n = b, so 3V = aW + bN and the narrow part
  is N = (3V − aW) / b. The shared surface is W + N; a cut removes from the first cylinder
  the part of it inside the second and adds the part of the second inside it.
- **isect.cyl_offset** (equal radii r, axes at right angles and d apart): measuring w from
  the plane midway between the axes, the slice is 2√(r² − (w + d/2)²) by
  2√(r² − (w − d/2)²), so V = 8 ∫ √((r² − (w + d/2)²)(r² − (w − d/2)²)) dw over
  [0, r − d/2]. Concave: with p = w + d/2, q = w − d/2 and u, v the two roots,
  (uv)″ = (2pq u² v² − r² (u⁴ + v⁴)) / (u³ v³); for q < 0 every term is negative, and for
  q ≥ 0, r² (u⁴ + v⁴) ≥ 2 r² u² v² ≥ 2pq u² v².
- **isect.viviani** (a sphere of radius a and a cylinder of radius a/2 through its axis,
  tangent to it inside at one point): over the disc of the cylinder the sphere's height is
  2√(a² − x² − y²); in polar coordinates about the sphere's centre the disc is
  ρ ≤ a cos φ, and V0 = (2π/3 − 8/9) a³. The two windows the cylinder cuts in the sphere
  have area (2π − 4) a² together, and the cylinder's wall inside the sphere 4 a²: the
  shared part has surface 2π a², and the bored sphere (2π + 8) a².
  **Moved by g.** Write f(x, y) for the sphere's height (zero outside it), ρ = a/2 and
  h = √(ρ² − y²). Moving the cylinder outward by g > 0 adds, for each y, the sliver
  ρ + h ≤ x ≤ ρ + h + g and removes the sliver ρ − h ≤ x ≤ ρ − h + g. On the circle,
  f(ρ ± h, y) = 2√(2ρ (ρ ∓ h)), and ∫ (f(ρ − h, y) − f(ρ + h, y)) dy over [−ρ, ρ] = (4/3) a².
  So to first order V changes by −(4/3) a² g. For x ≥ 0, f falls as x grows. Along the
  near sliver a² − x² − y² ≥ 2ρ², so f changes by at most (10/7) times the distance moved;
  along the far sliver, √P − √(P − δ) ≤ √δ gives a change of at most 2√(2ag + g²). Hence
  for g > 0

      V0 − (4/3) a² g − 2 a g √(2ag + g²)  ≤  V  ≤  V0 − (4/3) a² g + (20/7) g² (a + g),

  and for an inward move by t = −g > 0

      V0 + (4/3) a² t − (10/7) a t² − 2 a t √(2at)  ≤  V  ≤  V0 + (4/3) a² t + (10/7) a t².

- **isect.cone_ball** (a cone of half-angle α, apex at the centre of a sphere of radius R):
  while R is at most the cone's height h the shared part is a spherical sector,
  V = (2π/3) R³ (1 − cos α), with area π R² sin α (cone) + 2π R² (1 − cos α) (sphere). For
  h < R < slant length the base plane removes a cap of the sphere of height R − h:
  V = sector − π (R − h)² (2R + h) / 3. Beyond the slant length the cone is inside the sphere.
  The cones used have rational slant lengths (30, 40, 50).
- **isect.torus_plane** (a torus trimmed by a plane g below its crest): the tube's circle
  loses a segment of height g, whose centre of area stays R from the axis by symmetry, so by
  Pappus V = 2π² R r² − 2π R · segment(r, r − g). The lost arc and the new chord revolve
  into area 4π R r acos((r − g)/r) removed and 4π R √(2rg − g²) added.

## Seams and poles

A program stores a round face with a seam, where its angle wraps, and a sphere with two
poles. Where they lie is the program's choice, so each cut here is made at 0°, 90°, 180°
and 270°, and swept through that direction. All of them are ordinary requests.

- **seam.slot_cyl**: in plan the slot removes the part of the disc with x ≥ 0 between
  y = g and y = g + w, of area strip(R, g + w) − strip(R, g), where
  strip(R, y) = (y √(R² − y²) + R² asin(y/R)) / 2 is ∫ √(R² − Y²) dY from 0 to y. The slot
  runs over half the height. Its surface: the round face loses an arc, and gains two walls,
  a back wall of width w and two flat ends of the plan area.
- **seam.pole_notch**: the notch is half of the cap cut by the plane at distance g from
  the axis (the plane through the axis halves it), so V = 4/3 π R³ − cap(R, R − g) / 2.
- **seam.torus_meridian** (a torus cut by a plane parallel to its axis and c from it,
  c < R − r): writing ρ for distance from the axis, the section's area is
  4 ∫ √(r² − (ρ − R)²) · ρ / √(ρ² − c²) dρ over [R − r, R + r]. The last factor is 1 at
  c = 0, where the section is two discs of area 2π r², and at most 1 / √(1 − c²/(R − r)²)
  ≤ 1 / (1 − c²/(R − r)²). The slab between the planes at 0 and g is the integral of the
  section over c, so 2π r² g ≤ slab ≤ 2π r² g / (1 − g²/(R − r)²), and the kept part is
  half the torus plus or minus the slab.

## Proven bounds

Some neighbours of a singular case have no elementary closed form. Their expected value
is `between(lo, hi)`: two exact numbers with a proof that the true value lies between
them (Tier P in DESIGN.md §3). Two kinds of argument are used:

1. **Quadrature of a concave function** (`cadexact/quad.py`). A concave function lies above
   its chords and below its tangents, so on any grid the trapezoid rule is at most the
   integral and the midpoint rule at least. Both sums are computed in integers, with each
   square root rounded down in the first and up in the second, on 20,000 cells; they agree
   to about one part in 10⁸. The concavity of each integrand is shown above.
2. **A first-order term with a bounded remainder**: the moved cylinder in a sphere, and the
   torus slab.

A program passes when its volume is inside [lo − band, hi + band]. A volume enclosure is
never more than 20 tolerance bands wide (a unit test holds this). Of the 108, four are
wider than one band (the sphere and cylinder moved by 0.01 either way: 5 and 12 bands);
the median is a ten-thousandth of a band. Area enclosures, a secondary measure, reach 9
bands on the largest size.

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
