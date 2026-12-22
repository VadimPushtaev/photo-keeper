import PhotoKeeper.Paths.Plan

namespace PhotoKeeper.Paths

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

theorem overlapsAt_zero (step : PlanStep) (rest : List PlanStep) (guarded : List Layout) :
    overlapsAt (step :: rest) guarded 0 =
      step.outputs.any (fun out => ((step.source.filter isAbsolute).toList ++ guarded).any out.overlaps) := by
  simp [overlapsAt]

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
