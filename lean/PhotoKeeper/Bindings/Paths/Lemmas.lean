import PhotoKeeper.Bindings.Paths

namespace PhotoKeeper.Bindings
open Paths

theorem written_mode_can_be_read (mode : AccessMode) :
    recordMode (.str (modeName mode)) = some mode := by
  cases mode <;> rfl

end PhotoKeeper.Bindings
