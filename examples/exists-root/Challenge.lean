/-
The fundamental theorem of algebra, as a challenge: every nonconstant complex
polynomial has a root.

The statement below and the list of imports are those of Mathlib's
`Mathlib/Analysis/Complex/Polynomial/Basic.lean` at the tag `v4.36.0`
(Copyright (c) 2019 Chris Hughes; authors Chris Hughes, Junyan Xu and Yury
Kudryashov; released under the Apache License 2.0). They are copied so that
this build gives the declaration the address Mathlib's own build gives it:
the same name, the same statement, elaborated with the same modules in scope.

The proof is left out. A claim is looked up by the address of the statement,
and `vlean comparator` compares the claim with this file.
-/
module

public import Mathlib.Analysis.Calculus.Deriv.Polynomial
public import Mathlib.Analysis.Complex.Liouville
public import Mathlib.FieldTheory.PolynomialGaloisGroup
public import Mathlib.LinearAlgebra.Complex.FiniteDimensional
public import Mathlib.Topology.Algebra.Polynomial

set_option autoImplicit false

public section

open Polynomial Bornology Complex

open scoped ComplexConjugate

namespace Complex

theorem exists_root {f : ℂ[X]} (hf : 0 < degree f) : ∃ z : ℂ, IsRoot f z := by
  sorry

end Complex
