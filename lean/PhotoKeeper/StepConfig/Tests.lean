import PhotoKeeper.StepConfig

open PhotoKeeper

private def exampleStep : StepConfig Nat Int :=
  { kind := "organize", source := .inl "previous", destination := 10,
    routes := [("png", 3), ("video", 10), ("png", 3)] }

example : exampleStep.outputs = [10, 3, 10, 3] := rfl
example : StepConfig.normalizeKind "sort" = "organize" := rfl
example : exampleStep.window = none ∧ exampleStep.recursive = true := by decide

private def timestamps : List (Option Int) := [none, some 1, some 2, some 1]
private def compareTimes (a b : Int) := some (compare a b)

example : StepConfig.selectRemoteFiles none compareTimes id timestamps = some .all := rfl
example : StepConfig.selectRemoteFiles (some ⟨1, 2⟩) compareTimes id timestamps =
    some (.filtered [some 1, some 1] 1) := by decide
