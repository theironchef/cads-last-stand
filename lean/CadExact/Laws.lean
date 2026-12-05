/-
The laws the corpus's derivations rest on, for volume in three-dimensional space.

Each closed form in docs/DERIVATIONS.md is built from a few solids whose volume is known
and these rules for combining them. The rules are theorems of Mathlib; this file restates
them in the corpus's terms so that the dependency is explicit and checked.

What this file does not do: it does not prove that a given family's closed form is the
volume of that family's reference solid. That step is checked numerically
(`python -m cadexact.verify`) and argued on paper (docs/DERIVATIONS.md).
-/
import Mathlib.MeasureTheory.Measure.Lebesgue.VolumeOfBalls
import Mathlib.MeasureTheory.Measure.Lebesgue.EqHaar

namespace CadExact

open MeasureTheory Real
open scoped Pointwise

/-- Three-dimensional Euclidean space. -/
abbrev E3 := EuclideanSpace ℝ (Fin 3)

/-- Join: the volumes of two solids add up to the volume of their union plus the volume
of their overlap. Every `join` expectation is `V(A) + V(B) - V(A ∩ B)`. -/
theorem join_law (A : Set E3) {B : Set E3} (hB : MeasurableSet B) :
    volume (A ∪ B) + volume (A ∩ B) = volume A + volume B :=
  measure_union_add_inter A hB

/-- Cut: what a cut removes is the overlap. Every `cut` expectation is `V(A) - V(A ∩ B)`. -/
theorem cut_law (A : Set E3) {B : Set E3} (hB : MeasurableSet B) :
    volume (A ∩ B) + volume (A \ B) = volume A :=
  measure_inter_add_diff A hB

/-- Contact: two solids that meet in a set of no volume (a face, an edge, a point) have
volumes that simply add. This is why a tangent or flush contact has the same expected
volume as a clear gap, and why volume alone cannot tell them apart. -/
theorem contact_law (A : Set E3) {B : Set E3} (hB : MeasurableSet B)
    (h : volume (A ∩ B) = 0) : volume (A ∪ B) = volume A + volume B := by
  have e := join_law A hB
  rw [h, add_zero] at e
  exact e

/-- Far placement: moving a solid does not change its volume. -/
theorem move_law (t : E3) (A : Set E3) : volume ((fun x => t + x) '' A) = volume A := by
  rw [Set.image_add_left, measure_preimage_add]

/-- Turned placement: a rotation or reflection does not change volume. -/
theorem turn_law (f : E3 ≃ₗᵢ[ℝ] E3) {A : Set E3} (hA : MeasurableSet A) :
    volume (f '' A) = volume A := by
  have e : f '' A = f.symm ⁻¹' A := by
    ext x
    constructor
    · rintro ⟨y, hy, rfl⟩
      simpa using hy
    · intro hx
      exact ⟨f.symm x, hx, by simp⟩
  rw [e]
  exact f.symm.measurePreserving.measure_preimage hA.nullMeasurableSet

/-- Scale: a solid scaled by `s` has `|s|³` times the volume. The corpus builds each
family at three sizes and expects exactly this. -/
theorem scale_law (s : ℝ) (A : Set E3) :
    volume (s • A) = ENNReal.ofReal |s ^ 3| * volume A := by
  have e := Measure.addHaar_smul (volume : Measure E3) s A
  rw [finrank_euclideanSpace_fin] at e
  exact e

/-- The ball: radius `r` gives `4/3 π r³`. -/
theorem ball_law (x : E3) (r : ℝ) :
    volume (Metric.closedBall x r) = ENNReal.ofReal r ^ 3 * ENNReal.ofReal (π * 4 / 3) :=
  EuclideanSpace.volume_closedBall_fin_three x r

/-- The block: the product of its three sides. -/
theorem box_law (a b : Fin 3 → ℝ) :
    volume (Set.Icc a b) = ∏ i, ENNReal.ofReal (b i - a i) :=
  Real.volume_Icc_pi

end CadExact
