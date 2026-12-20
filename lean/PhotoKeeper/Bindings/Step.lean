import LeanPy.Attr
import PhotoKeeper.StepConfig

namespace PhotoKeeper.Bindings
open LeanPy

derive_python StepConfig

/-- Python keeps the original layout objects. A slot identifies the destination
(`none`) or a route's position, including duplicate route names or layouts. -/
structure StepOptions where
  kind : ByteArray
  routeCount : Nat

@[python "make_step_options"] def makeOptions (kind : List Nat) (route_count : Nat) : StepOptions :=
  ⟨⟨kind.toArray.map Nat.toUInt8⟩, route_count⟩

@[python "step_kind_alias"] def kind_alias (s : StepOptions) : Option String :=
  (String.fromUTF8? s.kind).bind StepConfig.kindAlias

@[python "step_outputs"] def output_slots (s : StepOptions) : List (Option Nat) :=
  StepConfig.outputLayouts none ((List.range s.routeCount).map fun i => ((), some i))

@[python "step_defaults"] def stepDefaults (_ : Unit) : Bool × String × Bool :=
  let step : StepConfig Unit Unit := { kind := "copy", source := .inl "previous", destination := () }
  (step.recursive, step.date_source, step.delete_source)

end PhotoKeeper.Bindings
