import PhotoKeeper.Paths.Plan

namespace PhotoKeeper.Paths

theorem previous_accesses (outs previous : List Layout) (delete : Bool) (rest : List PlanStep) :
    lockAccesses (⟨none, outs, delete⟩ :: rest) previous =
      outs.map (⟨·, .publish⟩) ++ previous.map (⟨·, if delete then .delete else .read⟩) ++
        lockAccesses rest outs := rfl

end PhotoKeeper.Paths
