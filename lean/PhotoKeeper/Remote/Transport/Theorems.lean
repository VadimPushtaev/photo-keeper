import PhotoKeeper.Remote.Transport

namespace PhotoKeeper.Remote.Transport

theorem provider_root_cannot_be_deleted (source : String) (h : atRoot source = true) :
    canDelete source = false := by
  simp [atRoot] at h
  rcases h with h | h <;> simp [canDelete, h] <;> native_decide

end PhotoKeeper.Remote.Transport
