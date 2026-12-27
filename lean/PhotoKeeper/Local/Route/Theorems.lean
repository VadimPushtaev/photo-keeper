import PhotoKeeper.Local.Route
namespace PhotoKeeper.Local
theorem missing_route_uses_default (s : App.Step) (ext : String) (camera : Bool)
    (missing : ∀ key ∈ routeKey ext camera, s.routes.lookup key = none) :
    selectOutput s ext camera = s.destination := by
  cases h : routeKey ext camera with
  | none => simp [selectOutput,h]
  | some key => simp [selectOutput,h, missing key (by simp [h])]
end PhotoKeeper.Local
