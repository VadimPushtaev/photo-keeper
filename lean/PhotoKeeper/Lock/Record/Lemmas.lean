import PhotoKeeper.Lock.Record

namespace PhotoKeeper.Lock
open Paths

/-- Writing any lock access mode as its canonical name and reading that name back recovers the
original mode. -/
theorem written_mode_can_be_read (mode : AccessMode) :
    recordMode (.str (modeName mode)) = some mode := by
  cases mode <;> rfl

end PhotoKeeper.Lock
