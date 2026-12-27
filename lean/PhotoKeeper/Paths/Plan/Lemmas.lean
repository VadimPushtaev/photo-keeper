import PhotoKeeper.Paths.Plan

namespace PhotoKeeper.Paths

/-- For a step that reads the previous outputs, the plan lists publish access to this step's outputs
first, then read or delete access to every previous output according to the deletion flag. The
remaining steps inherit this step's outputs. -/
theorem previous_accesses (outs previous : List Layout) (delete : Bool) (rest : List PlanStep) :
    lockAccesses (⟨none, outs, delete⟩ :: rest) previous =
      outs.map (⟨·, .publish⟩) ++ previous.map (⟨·, if delete then .delete else .read⟩) ++
        lockAccesses rest outs := rfl

/-- Test the step at a zero-based index against its explicit local source, all
earlier outputs and explicit local sources, and any paths guarded on entry. -/
def overlapsAt (steps : List PlanStep) (guarded : List Layout) (i : Nat) : Bool :=
  steps[i]?.any fun step => step.outputs.any fun out =>
    (step.source.filter isAbsolute).toList.any out.overlaps ||
    (steps.take i).any (fun earlier => earlier.outputs.any out.overlaps ||
      (earlier.source.filter isAbsolute).toList.any out.overlaps) ||
    guarded.any out.overlaps

/-- The first step has an overlap exactly when one of its outputs overlaps its explicit absolute
source or one of the already protected layouts. -/
theorem overlapsAt_zero (step : PlanStep) (rest : List PlanStep) (guarded : List Layout) :
    overlapsAt (step :: rest) guarded 0 =
      step.outputs.any (fun out => ((step.source.filter isAbsolute).toList ++ guarded).any out.overlaps) := by
  simp [overlapsAt]

/-- To check a later step for overlap, first add the current step's outputs and any explicit
absolute source to the protected layouts, then check one position earlier in the remaining list. -/
theorem overlapsAt_succ (step : PlanStep) (rest : List PlanStep) (guarded : List Layout) (i : Nat) :
    overlapsAt (step :: rest) guarded (i + 1) =
      overlapsAt rest (step.outputs ++ ((step.source.filter isAbsolute).toList ++ guarded)) i := by
  unfold overlapsAt
  simp only [List.getElem?_cons_succ, List.take_succ_cons, List.any_cons, List.any_append]
  congr 1
  funext current
  congr 1
  funext out
  ac_rfl

/-- Starting at any step number with any list of protected layouts, the reported number is the
starting number plus the index of the earliest overlapping step. If no step overlaps, the search
returns no result. -/
theorem firstOverlap_eq_find (steps : List PlanStep) (guarded : List Layout) (number : Nat) :
    firstOverlap steps guarded number =
      ((List.range steps.length).find? (overlapsAt steps guarded)).map (number + ·) := by
  induction steps generalizing guarded number with
  | nil => rfl
  | cons step rest ih =>
    rw [firstOverlap, List.length_cons, List.range_succ_eq_map, List.find?_cons, overlapsAt_zero]
    split <;> rename_i h
    · rw [h]
      rfl
    · simp only [Bool.not_eq_true] at h
      simp only [h, List.find?_map, Function.comp_def, overlapsAt_succ, Option.map_map]
      rw [ih]
      congr 1
      funext i
      omega

end PhotoKeeper.Paths
