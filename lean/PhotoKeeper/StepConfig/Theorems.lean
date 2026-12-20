import PhotoKeeper.StepConfig.Lemmas

namespace PhotoKeeper.StepConfig

theorem normalize_idempotent (kind : String) : normalizeKind (normalizeKind kind) = normalizeKind kind := by
  by_cases h : kind = "sort"
  · subst kind; rfl
  · simp [normalize_other h]

theorem outputs_length (s : StepConfig layout time) : s.outputs.length = s.routes.length + 1 := by
  simp [outputs_eq]

theorem output_at_route (s : StepConfig layout time) (i : Nat) :
    s.outputs[i + 1]? = s.routes[i]?.map Prod.snd := by simp [outputs_eq, List.getElem?_map]

end PhotoKeeper.StepConfig
