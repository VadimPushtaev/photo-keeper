import PhotoKeeper.Bindings.Step.Selection
import PhotoKeeper.ModifiedWindow.Lemmas

namespace PhotoKeeper.Bindings

theorem same_zone_compares_wall_time (a b : HostTime) (same : a.2.1 = b.2.1) :
    compareHostTime a b = some (compare a.1 b.1) := by
  simp [compareHostTime, same]

theorem distinct_aware_zones_compare_instants (a b offsetA offsetB : Int) (zoneA zoneB : Nat)
    (different : zoneA ≠ zoneB) :
    compareHostTime (a, zoneA, some offsetA) (b, zoneB, some offsetB) =
      some (compare (a - offsetA) (b - offsetB)) := by
  simp [compareHostTime, different]

theorem valid_window_iff (a b : HostTime) :
    windowError (some ⟨a, b⟩) = none ↔
      a.2.2.isSome ∧ b.2.2.isSome ∧ compareHostTime a b = some .lt := by
  cases ha : a.2.2 <;> cases hb : b.2.2 <;> simp [windowError, ha, hb]

end PhotoKeeper.Bindings
