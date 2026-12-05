/-
Enclosures of the corpus's exact values.

Every Tier A value in the corpus has the form `c0 + c1 * π + c2 * π ^ 2` with rational
coefficients. Mathlib proves twenty digits of π. From those this file derives, once and
for all coefficients, a rational lower and upper bound of such a value. The generated
files under `CadExact/Values` then state one theorem per value: the decimal interval the
corpus publishes contains it.

Nothing here trusts the Python code: the coefficients and the interval ends are plain
rational numbers in the theorem statements, and Lean's kernel checks the arithmetic.
-/
import Mathlib.Analysis.Real.Pi.Bounds

namespace CadExact

open Real

/-- π from below, to twenty digits. -/
def piLo : ℚ := 314159265358979323846 / 100000000000000000000

/-- π from above, to twenty digits. -/
def piHi : ℚ := 314159265358979323847 / 100000000000000000000

theorem piLo_lt_pi : (piLo : ℝ) < π := by
  have h : ((piLo : ℚ) : ℝ) = 3.14159265358979323846 := by norm_num [piLo]
  rw [h]
  exact Real.pi_gt_d20

theorem pi_lt_piHi : π < (piHi : ℝ) := by
  have h : ((piHi : ℚ) : ℝ) = 3.14159265358979323847 := by norm_num [piHi]
  rw [h]
  exact Real.pi_lt_d20

/-- The real number `c0 + c1 π + c2 π²`. -/
noncomputable def val (c0 c1 c2 : ℚ) : ℝ := c0 + c1 * π + c2 * π ^ 2

/-- A rational number that is at most `val c0 c1 c2`: each term takes the end of the
interval for π that makes it smallest. -/
def lower (c0 c1 c2 : ℚ) : ℚ :=
  c0 + (if 0 ≤ c1 then c1 * piLo else c1 * piHi)
    + (if 0 ≤ c2 then c2 * piLo ^ 2 else c2 * piHi ^ 2)

/-- A rational number that is at least `val c0 c1 c2`. -/
def upper (c0 c1 c2 : ℚ) : ℚ :=
  c0 + (if 0 ≤ c1 then c1 * piHi else c1 * piLo)
    + (if 0 ≤ c2 then c2 * piHi ^ 2 else c2 * piLo ^ 2)

private theorem lo_le : (piLo : ℝ) ≤ π := piLo_lt_pi.le

private theorem le_hi : π ≤ (piHi : ℝ) := pi_lt_piHi.le

private theorem lo_nonneg : (0 : ℝ) ≤ (piLo : ℝ) := by norm_num [piLo]

private theorem lo_sq_le : (piLo : ℝ) ^ 2 ≤ π ^ 2 := by
  nlinarith [lo_le, lo_nonneg, Real.pi_pos]

private theorem sq_le_hi : π ^ 2 ≤ (piHi : ℝ) ^ 2 := by
  nlinarith [le_hi, Real.pi_pos]

private theorem cast_nonneg' {c : ℚ} (h : 0 ≤ c) : (0 : ℝ) ≤ (c : ℝ) := by exact_mod_cast h

private theorem cast_nonpos' {c : ℚ} (h : ¬ 0 ≤ c) : (0 : ℝ) ≤ -(c : ℝ) := by
  have h' : c ≤ 0 := le_of_lt (not_le.mp h)
  have : (c : ℝ) ≤ 0 := by exact_mod_cast h'
  linarith

theorem lower_le (c0 c1 c2 : ℚ) : ((lower c0 c1 c2 : ℚ) : ℝ) ≤ val c0 c1 c2 := by
  unfold lower val
  split_ifs with h1 h2 h2 <;> push_cast
  · nlinarith [mul_nonneg (cast_nonneg' h1) (sub_nonneg.mpr lo_le),
      mul_nonneg (cast_nonneg' h2) (sub_nonneg.mpr lo_sq_le)]
  · nlinarith [mul_nonneg (cast_nonneg' h1) (sub_nonneg.mpr lo_le),
      mul_nonneg (cast_nonpos' h2) (sub_nonneg.mpr sq_le_hi)]
  · nlinarith [mul_nonneg (cast_nonpos' h1) (sub_nonneg.mpr le_hi),
      mul_nonneg (cast_nonneg' h2) (sub_nonneg.mpr lo_sq_le)]
  · nlinarith [mul_nonneg (cast_nonpos' h1) (sub_nonneg.mpr le_hi),
      mul_nonneg (cast_nonpos' h2) (sub_nonneg.mpr sq_le_hi)]

theorem le_upper (c0 c1 c2 : ℚ) : val c0 c1 c2 ≤ ((upper c0 c1 c2 : ℚ) : ℝ) := by
  unfold upper val
  split_ifs with h1 h2 h2 <;> push_cast
  · nlinarith [mul_nonneg (cast_nonneg' h1) (sub_nonneg.mpr le_hi),
      mul_nonneg (cast_nonneg' h2) (sub_nonneg.mpr sq_le_hi)]
  · nlinarith [mul_nonneg (cast_nonneg' h1) (sub_nonneg.mpr le_hi),
      mul_nonneg (cast_nonpos' h2) (sub_nonneg.mpr lo_sq_le)]
  · nlinarith [mul_nonneg (cast_nonpos' h1) (sub_nonneg.mpr lo_le),
      mul_nonneg (cast_nonneg' h2) (sub_nonneg.mpr sq_le_hi)]
  · nlinarith [mul_nonneg (cast_nonpos' h1) (sub_nonneg.mpr lo_le),
      mul_nonneg (cast_nonpos' h2) (sub_nonneg.mpr lo_sq_le)]

/-- The statement every generated theorem has: the value lies between two rationals. -/
def Encloses (lo hi c0 c1 c2 : ℚ) : Prop :=
  (lo : ℝ) ≤ val c0 c1 c2 ∧ val c0 c1 c2 ≤ (hi : ℝ)

/-- An enclosure follows from two comparisons of rational numbers. -/
theorem encloses {lo hi c0 c1 c2 : ℚ} (hlo : lo ≤ lower c0 c1 c2) (hhi : upper c0 c1 c2 ≤ hi) :
    Encloses lo hi c0 c1 c2 := by
  have a : (lo : ℝ) ≤ ((lower c0 c1 c2 : ℚ) : ℝ) := by exact_mod_cast hlo
  have b : ((upper c0 c1 c2 : ℚ) : ℝ) ≤ (hi : ℝ) := by exact_mod_cast hhi
  exact ⟨le_trans a (lower_le c0 c1 c2), le_trans (le_upper c0 c1 c2) b⟩

/-- A worked example, the first value anyone meets: a cylinder of radius 15 and height 25
has volume 5625 π, which lies between 17671.4586764425 and 17671.4586764426. -/
example : Encloses (176714586764425 / 10000000000) (176714586764426 / 10000000000) 0 5625 0 :=
  encloses (by norm_num [lower, piLo, piHi]) (by norm_num [upper, piLo, piHi])

/-- And one with a negative coefficient and a π² term. -/
example : Encloses (-3) (-2) 3 (-5) 1 :=
  encloses (by norm_num [lower, piLo, piHi]) (by norm_num [upper, piLo, piHi])

end CadExact
