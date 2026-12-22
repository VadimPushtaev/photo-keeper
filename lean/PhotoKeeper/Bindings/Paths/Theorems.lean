import PhotoKeeper.Bindings.Paths.Lemmas

namespace PhotoKeeper.Bindings
open Paths

/-- Exactly the canonical spelling of a mode can decode to that mode. -/
theorem named_mode_decodes_iff (name : String) (mode : AccessMode) :
    recordMode (.str name) = some mode ↔ name = modeName mode := by
  constructor
  · intro h
    unfold recordMode at h
    cases mode <;> split at h <;> simp_all [modeName]
  · rintro rfl
    exact written_mode_can_be_read mode

theorem legacy_boolean_preserves_exclusivity (exclusive : Bool) :
    recordMode (.bool exclusive) = some (if exclusive then .delete else .read) := by
  cases exclusive <;> rfl

end PhotoKeeper.Bindings
