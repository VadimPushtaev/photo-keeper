import PhotoKeeper.Bindings.Paths

namespace PhotoKeeper.Bindings
open Paths

theorem written_mode_can_be_read (mode : AccessMode) :
    recordMode (.str (modeName mode)) = some mode := by
  cases mode <;> rfl

theorem legacy_boolean_preserves_exclusivity (exclusive : Bool) :
    recordMode (.bool exclusive) = some (if exclusive then .delete else .read) := by
  cases exclusive <;> rfl

end PhotoKeeper.Bindings
