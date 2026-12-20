import LeanPy.Attr
import Lean.Data.Json
import PhotoKeeper.Bindings.Step.Selection

namespace PhotoKeeper.Bindings
open LeanPy

derive_python RemoteFile, StepConfig

/-- Python keeps the original layout objects. A slot identifies the destination
(`none`) or a route's position, including duplicate route names or layouts. -/
structure StepOptions where
  kind : ByteArray
  routeCount : Nat
  window : Option (ModifiedWindow HostTime)

@[python "make_step_options"] def makeOptions (kind : List Nat) (route_count : Nat)
    (bounds : Option ((Int × Nat × Option Int) × (Int × Nat × Option Int))) : StepOptions :=
  ⟨⟨kind.toArray.map Nat.toUInt8⟩, route_count, bounds.map fun (lo, hi) => ⟨lo, hi⟩⟩

/-- The Python constructor reports a configuration error or applies a legacy kind alias. -/
@[python "step_validate"] def validate (s : StepOptions) : Option String × Option String :=
  (windowError s.window, (String.fromUTF8? s.kind).bind StepConfig.kindAlias)

@[python "step_outputs"] def output_slots (s : StepOptions) : List (Option Nat) :=
  StepConfig.outputLayouts none ((List.range s.routeCount).map fun i => ((), some i))

/-- Absent indices mean reuse the full listing. An absent result means incomparable timestamps. -/
@[python "step_select_remote_files"] def select_rows (s : StepOptions) (stamps : String) :
    IO (Option (Option (List Nat) × Nat)) := do
  let rows ← IO.ofExcept (Lean.Json.parse stamps >>= Lean.fromJson?)
  return selectIndices s.window rows

@[python "step_defaults"] def stepDefaults (_ : Unit) : Bool × String × Bool :=
  let step : StepConfig Unit Unit := { kind := "copy", source := .inl "previous", destination := () }
  (step.recursive, step.date_source, step.delete_source)

end PhotoKeeper.Bindings
