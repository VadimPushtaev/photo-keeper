import PhotoKeeper.Paths.Plan.Lemmas

namespace PhotoKeeper.Paths

theorem deleting_previous_protects_every_route (outs previous : List Layout) (path : Layout)
    (h : path ∈ previous) (rest : List PlanStep) :
    ⟨path, .delete⟩ ∈ lockAccesses (⟨none, outs, true⟩ :: rest) previous := by
  rw [previous_accesses]
  simp only [List.mem_append]
  exact Or.inl (Or.inr (List.mem_map.mpr ⟨path, h, rfl⟩))

theorem reject_overlapping_output (step : PlanStep) (guarded : List Layout) (o p : Layout)
    (ho : o ∈ step.outputs) (hp : p ∈ guarded) (h : o.overlaps p = true)
    (rest : List PlanStep) (n : Nat) :
    firstOverlap (step :: rest) guarded n = some n := by
  let inputs := (step.source.filter isAbsolute).toList ++ guarded
  have hp' : p ∈ inputs := List.mem_append_right _ hp
  have found : step.outputs.any (fun out => inputs.any out.overlaps) = true :=
    List.any_eq_true.mpr ⟨o, ho, List.any_eq_true.mpr ⟨p, hp', h⟩⟩
  rw [firstOverlap]
  split
  · rfl
  · rename_i missing
    exact False.elim (missing found)

end PhotoKeeper.Paths
