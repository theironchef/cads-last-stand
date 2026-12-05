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
- **contact.torus_stack** (two equal tori on one axis, 2r + g apart): in a half-plane
  through the axis the tubes are two discs of radius r whose centres are 2r + g apart, one
  above the other. For g < 0 they share a lens, which is symmetric about the line at
  distance R from the axis, so by Pappus the shared ring is 2π R · lens(r, 2r + g). Each
  torus has inside the other the arc within an angle α = acos((2r + g) / 2r) of its crest;
  that arc revolves into an area 4π R r α.
- **contact.cyl_parallel** (two equal upright cylinders, axes 2r + g apart): the shared
  part is a prism on the lens, lens(r, 2r + g) · h. The ends of the two cylinders are
  coplanar: a join keeps the shared lens once on each end, and a cut loses it.
- **contact.apex** (a cone's apex against the underside of a block): for g < 0 the shared
  part is the top t = −g of the cone, a similar cone of radius r0 t / h and volume
  π (r0 t / h)² t / 3. It is far smaller than the tolerance band of the joined body, so
  what the join tests is the body count: one body, not two.
- **contact.ball_in_ball** (a sphere of radius R2 inside one of radius R1, centres
  d = R1 − R2 − g apart): for g ≥ 0 the small one is inside. For g < 0 the two surfaces
  cross and the shared part is the lens of two spheres,
  π (R1 + R2 − d)² (d² + 2d (R1 + R2) − 3 (R1 − R2)²) / (12 d), the same formula as for
  two spheres side by side: it holds whenever |R1 − R2| < d < R1 + R2. The cap of the
  large sphere inside the small one has height (R2 − R1 + d)(R2 + R1 − d) / 2d, and the
  cap of the small one inside the large (R1 − R2 + d)(R1 + R2 − d) / 2d, which is more
  than a hemisphere here.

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
- **pattern.ring_touch** (six holes of radius r on a circle of radius 2r + e): with six
  holes the centres of neighbours are as far apart as the circle's radius, 2r + e. For
  e < 0 each of the six neighbouring pairs shares a lens; holes two apart are
  √3 (2r + e) apart and do not meet, so removed area = 6π r² − 6 lens(r, 2r + e). The
  merged holes form a closed ring, and the middle of the disc is a second body. This
  family has no reference solid: the hole centres are not rational.

## Interaction

- **combo.fillet_shell**: the rounded block of side a, b, c and radius ρ is the set of
  points within ρ of the block shrunk by ρ. Its inward offset by t is the set of points
  within ρ − t of the same shrunk block: again a rounded block, of sides a − 2t, b − 2t,
  c − 2t and radius ρ − t. So rounding and then hollowing gives
  V = RB(a, b, c; ρ) − RB(a − 2t, b − 2t, c − 2t; ρ − t) for t < ρ, and a plain block for
  the cavity when t ≥ ρ. Hollowing first leaves the cavity a plain block whatever ρ is:
  V = RB(a, b, c; ρ) − (a − 2t)(b − 2t)(c − 2t). That order is admitted only when the
  corner round clears the cavity's corner, (ρ − t) √3 < ρ.
- **combo.hole_shell** (a vertical through hole of radius r and a hollowing to walls t,
  open at the top). *Hole first*: the body being hollowed has the hole's wall as a face,
  so the hollowing keeps a wall around it: a tube of outer radius r + t stands in the
  cavity. V = block − hole − (cavity − tube), where the tube's part inside the cavity is
  (π (r + t)² − segment(r + t, d)) (c − t) and d is the distance from the hole's axis to
  the side wall's inner face. *Hollowing first*: the hole pierces only the floor, and
  the side wall where it reaches it: V = block − cavity − π r² t − segment(r, d)(c − t).
  The two orders give different solids, and each item lists the other order's volume as
  a trap.
- **combo.draft_hole** (a side face drafted inward by s per unit of height, and a vertical
  hole beside it): the draft removes a wedge s c² b / 2. While the hole clears the
  leaning face the two do not interact. For g < 0 the face crosses the hole near the top:
  at height z the face is s z further in, and it takes from the hole's disc the segment
  beyond a line at distance x from the axis, with x falling from r at the height where
  the face first meets the hole to r + g at the top. The wedge already removed that part
  of the hole, so it is added back: (1/s) ∫ segment(r, x) dx from r + g to r, and
  ∫ segment(r, x) dx = x r² acos(x/r) − r² √(r² − x²) + (r² − x²)^{3/2} / 3 + const.
  Both orders give the same solid.
- **combo.fillet_hole** (a vertical edge rounded to radius ρ, and a horizontal hole in the
  face beside it): the round removes (1 − π/4) ρ² c. For g < 0 the hole's disc crosses the
  line where the round begins; beyond that line the round has already removed material
  to a depth that rises from 0 to at most ρ − √(ρ² − g²). So the two features share at
  most segment(r, r + g) (ρ − √(ρ² − g²)), and the volume lies between the plain value
  and the plain value plus that: a proven enclosure, a fraction of the band wide.
- **combo.cross_holes** (two through holes at right angles in a block): V = block − hole 1
  − hole 2 + what the two holes share, which is the shared part of two cylinders as long
  as it lies inside the block. With the axes crossing that is 16 r³ / 3 for equal radii
  and the elliptic integral of isect.cyl_ratio otherwise; with equal radii and axes d
  apart it is the integral of isect.cyl_offset, which holds for every d below 2r. At
  d = 2r the holes touch at one point, and just below it they open a small window into
  each other. The area is given only for crossing axes (the hole walls less the shared
  surface, by the divergence identity under isect.cyl_ratio); otherwise an upper bound is
  used for the band.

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

## Tangent along a whole circle

Two surfaces of revolution on one axis meet in circles. When they are tangent the circles
come in a coincident pair: the intersection is one circle counted twice, and on either
side of that case it is nothing or two circles a hair apart. In a half-plane through the
axis each body is a plane figure, and every volume here is 2π times the first moment of
a figure about the axis (Pappus).

A fact used throughout: a segment cut from a disc of radius a by a chord with half-length
k has first moment (2/3) k³ about the line through the disc's centre parallel to the
chord. So its moment about the axis is (distance of the disc's centre from the axis)
× (its area) ± (2/3) k³ × (the cosine of the angle between the chord and the axis).

- **isect.sphere_torus** (a torus and a sphere of radius ρ with the same centre): in the
  half-plane the tube is a disc of radius r at distance R and the sphere a disc of
  radius ρ about the origin. Their circles cross on the line x = xc,
  xc = (ρ² − r² + R²) / 2R, with half-chord k = √(ρ² − xc²). The shared lens is a segment
  of the tube's disc (moment R · segment(r, R − xc) − (2/3) k³) and a segment of the
  sphere's disc (moment (2/3) k³, its centre being on the axis). The cubes cancel:
  V(shared) = 2π R · segment(r, R − xc). In the same way the part of the torus outside
  a sphere of radius near R + r is 2π R · segment(r, xc − R). Areas: the arc of the tube
  within the angle α of its inner equator revolves into 4π r (R α − k), within α of its
  outer equator into 4π r (R α + k), and the sphere's zone between the two circles is
  4π ρ k.
- **isect.torus_cyl** (a torus and a coaxial cylinder of radius c): the cylinder is the
  line x = c, at distance d from the tube's centre. The part of the torus beyond it is
  2π (R · segment(r, d) + (2/3) k³) and the part inside a cylinder near the inner equator
  2π (R · segment(r, d) − (2/3) k³), with k = √(r² − d²). At d = 0 the first is
  π² R r² + (4/3) π r³, the outer half of a torus. The cylinder's band inside the tube is
  4π c k.
- **isect.cone_inball** (a sphere centred on a cone's axis, D below the apex): the cone's
  side is a line through the apex at the half-angle α to the axis, and the sphere's
  centre is D sin α from it. A sphere of radius ρ0 = D sin α touches the side along a
  circle. One of radius ρ0 + g crosses it with half-chord k = √(ρ² − ρ0²), and the part
  outside the cone is a segment whose chord makes the angle α with the axis, so
  V(outside) = (4π/3) cos α · k³. The two circles are 2k cos α apart along the axis: the
  sphere's zone between them is 4π ρ k cos α, and the cone's band 4π ρ0 k cos α. Cut from
  the cone, the sphere leaves two bodies once g > 0: the ring it removes goes all the
  way round.
- **isect.ball_bore** (a sphere of radius R and a coaxial cylinder of radius c): the
  sphere stands out of the cylinder in a ring of half-height k = √(R² − c²) whose volume
  is (4/3) π k³ whatever R is (the napkin ring). Its faces are a zone of the sphere,
  4π R k, and a band of the cylinder, 4π c k.
- **isect.cone_cyl** (a cone of base radius r0 and height h, and a coaxial cylinder of
  radius c = r0 − g): the cone's radius is c at height z = h g / r0. The ring outside the
  cylinder has a right triangle for its section, g wide and h g / r0 high, whose centre
  of area is c + g/3 from the axis: V = π g (h g / r0) (r0 + 2c) / 3.
- **isect.villarceau** (a torus cut by a plane through its centre): the half turn about
  the line through the centre perpendicular to the axis and lying in the plane maps the
  torus to itself and swaps the two sides of the plane, so the plane halves the torus:
  V = π² R r², whatever the tilt. A plane tilted from the equator by the angle whose sine
  is r / R touches the torus at two points and meets it in two circles of radius R whose
  centres are r either side of the torus's centre. The cut face is the part of the plane
  inside exactly one of the two discs: 2 (π R² − lens(R, 2r)). Away from that tube radius
  the cut face has no closed form here and an upper bound is used for the band.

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

## Sketched features

A profile lies in a plane given by a point, an x direction and a normal; its y direction
is normal × x. The solids are the ones above, reached through a sketch.

- **sketch.extrude, extrude_on, pocket_floor**: a prism is profile area × height, with
  walls of perimeter × height. A boss or pocket whose wall lies in a side face of the
  block adds no wall there (and a pocket open to a side removes that strip of the side
  face). A pocket as deep as the block, or deeper, is a hole through.
- **sketch.taper** (walls leaning in by a slope s): at height z an A × B rectangle has
  shrunk to (A − 2sz)(B − 2sz), so
  V = A B h − s (A + B) h² + 4 s² h³ / 3 and ∫ z dV = A B h² / 2 − 2 s (A + B) h³ / 3 + s² h⁴.
  A disc gives a frustum. The height is a / 2s, where a profile of width a closes; the
  profile is a + g wide, so the top is g wide. For g < 0 the walls cross below the top
  and no solid has them.
- **sketch.revolve** (Pappus): a profile of area A whose centre is ρ from the axis, turned
  through θ, has volume θ ρ A; the swept faces are θ × (each edge's length × its
  distance), plus the two flat ends when θ is short of a full turn. A turn of θ leaves a
  wedge whose widest chord is at most r θ, and one of 360° − θ leaves a slit that wide:
  that chord against the tolerance decides the class.
- **sketch.revolve_axis** (inner edge g from the axis): rectangle w × h:
  π ((g + w)² − g²) h. Right triangle: π w h (g + w/3), the centre of the triangle being
  g + w/3 out. Half disc of radius w: π² w² g + 4/3 π w³, the half disc's centre being
  g + 4w/3π out. At g = 0 these are the cylinder, the cone and the ball; the edge on the
  axis sweeps no face.
- **sketch.sweep, sweep_bend** (Pappus again): a section kept square to a path of lines
  and tangent arcs sweeps area × path length, with a skin of perimeter × length, provided
  no arc is tighter than the section's half-width. That holds for a disc and for a square
  alike, because the section's centre is on the path. A closed path has no end faces. In
  sweep_bend the inside of the bend has radius g: at g = 0 it is a point, and for g < 0
  the section passes through material it has already swept.
- **sketch.loft** (straight lines between two sections): a rectangle to a smaller one, e
  in on each side, is the tapered block above with s = e/h; a rectangle to itself moved
  sideways is a sheared block (same volume, by Cavalieri); circles give the frustum; a
  circle to itself moved sideways is an oblique cylinder, volume π r² h by Cavalieri, with
  a wall that has no closed-form area here (an upper bound 2π r √(h² + e²) is used for the
  band); a section to a point is a pyramid or a cone, a third of base × height.
- **sketch.loft_top**: the frustum with a top of side g.

## Holes and direct edits

- **feature.hole**: the removed tool is a cylinder π r² t, plus a 90° drill point
  π r³ / 3 (a cone as deep as its radius), plus for a counterbore the ring
  π (R² − r²) e, or for a 90° countersink the frustum from r to R, R − r deep, less the
  cylinder it replaces: π k (R² + R r + r²) / 3 − π r² k with k = R − r.
- **feature.hole_limit**: the same formulas where one length is g: a floor g thick (at 0
  and below, a through hole), a countersink g wider than the hole in radius (at 0, a
  plain hole), a counterbore that stops g above the bottom (at 0, a wider plain hole).
- **edit.scale**: a stretch by (sx, sy, sz) multiplies every volume by sx sy sz and
  carries the centre of mass with it. Area has a closed form only for some: a block; a
  cylinder or cone stretched equally across its axis; a sphere stretched along one axis
  to a prolate spheroid, 2π a² + 2π a c asin(e)/e with e = √(1 − a²/c²), when e is
  rational. Otherwise the band uses the upper bound (original area) × (the two largest
  factors).
- **edit.vertex_chamfer**: the corner cut off is a tetrahedron with three edges d1, d2, d3
  at right angles: d1 d2 d3 / 6. It removes three right triangles of the faces and adds
  the triangle √(d1² d2² + d2² d3² + d3² d1²) / 2.
- **edit.delete_face**: the faces of one feature are deleted and the neighbours extended
  to close the gap; the result is the body before the feature. A side of a plain block
  has no neighbours that can close it: there is no answer, and a refusal is right.
- **edit.move_face**: a through hole moved by its wall is the same hole somewhere else;
  the values are those of contact.wall at the same g.

## File round trips

**io.step** takes 38 bodies from the families above with their expected values unchanged.
Writing a body to a file and reading it back is the identity, so nothing new is derived.

## Moments of inertia

For a body of density 1, S is the matrix of second moments about the centre of mass,
S_ij = ∫ x_i x_j dV. The moments of inertia are ixx = S_yy + S_zz, iyy = S_zz + S_xx,
izz = S_xx + S_yy, and the corpus gives the products as the integrals themselves,
pxy = S_xy and so on (the off-diagonal entries of the usual inertia tensor are their
negatives). Each body is a sum or difference of pieces:

| piece | S about its own centre (diagonal unless stated) |
|---|---|
| block a × b × c | V a²/12, V b²/12, V c²/12 |
| cylinder r, h along z | V r²/4, V r²/4, V h²/12 |
| ball r | V r²/5 each |
| ellipsoid a, b, c | V a²/5, V b²/5, V c²/5 |
| half ball r, flat side down | V r²/5, V r²/5, 19 V r²/320, centre 3r/8 up |
| torus R, r about z | V (4R² + 3r²)/8 twice, V r²/4 |
| frustum r0, r1, h along z | across: π h (r0⁴ + r0³ r1 + r0² r1² + r0 r1³ + r1⁴)/20; along: π h³ (r0² + 3 r0 r1 + 6 r1²)/30 about the base, less V zc² |
| prism on a right triangle with legs p, w, height h | V p²/18, V w²/18, V h²/12, and S_xy = −V p w/36 |

Pieces are combined by the parallel-axis rule: about the origin a piece contributes
±(S + V c cᵀ), with c its centre; the sum, less V c cᵀ for the whole body, is S about the
body's own centre. A placement by a rotation M turns S into M S Mᵀ and a translation
leaves it unchanged, so the trace ixx + iyy + izz is the same in every placement.
`cadexact.verify` integrates the second moments of each reference solid numerically and
compares all six numbers in every placement.

## Two bodies

Two bodies that are never joined, g apart. The expected volume is the sum of the two.
For g > 0 they share nothing and the shortest distance between them is g; for g ≤ 0 the
distance is 0 and the shared volume is:

- **asm.balls**: the lens of two spheres (bool.lens).
- **asm.pin** (a pin g smaller in radius than its hole): for g < 0 a sleeve,
  π ((r − g)² − r²) × the block's height.
- **asm.rods** (parallel cylinders, axes 2r + g apart): lens(r, 2r + g) × length.
- **asm.plates**: a b |g|.
- **asm.ball_plate**: the cap of height −g.
- **asm.rod_plate**: the circular segment at distance r + g from the axis × length.
- **asm.socket** (a ball of radius R − g in a spherical void of radius R, same centre):
  the two spheres are g apart at every point; for g < 0 the ball overlaps the block in
  the shell 4/3 π ((R − g)³ − R³).
- **asm.links** (two rings of centre radius R and tube radius r, at right angles, each
  through the other's centre): a point of the second centre circle is
  (R + R cos t, 0, R sin t); it is R(1 + cos t) from the first ring's axis and R sin t
  above its plane, so its distance to the first centre circle is
  √(R² cos² t + R² sin² t) = R, for every t. The tubes are therefore R − 2r apart along a
  whole closed curve. The family only has g = R − 2r ≥ 0.

The shared volume is checked as a solid of its own on the deepest steps; the shortest
distances are derived here by hand only.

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
never more than 20 tolerance bands wide (a unit test holds this). Of the 1,864, 24 are
wider than one band, all of them the sphere and cylinder moved by the largest steps (up
to 12 bands); the median is a forty-thousandth of a band. That family stops at a move of
a fiftieth of the radius: past it the first-order bound is too wide to be useful. Area
enclosures, a secondary measure, reach 9 bands on the largest size.

## What is not cross-checked

`cadexact.verify` compares **volume** closed forms with the reference solids, and the six
second moments of the bodies that ask for them. It does not compute surface area or centre
of mass of a reference solid, or the distance between two bodies. So an error in an area or
centroid formula on this page would not be caught by this repository's own checks. Two
things limit the damage:

1. area and centre of mass never decide a verdict: they are reported as secondary measures;
2. a wrong formula shows up as every program disagreeing with the corpus in the same way,
   which `cadexact.judge` with two or more results files lists as a corpus dispute.

Two unrelated kernels have been run (results/README.md). They reproduce the area on every
exact result and the centre of mass on all but one, and there is no corpus dispute. That
is evidence for the formulas, not proof.
