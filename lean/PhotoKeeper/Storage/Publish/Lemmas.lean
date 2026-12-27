import PhotoKeeper.Storage.Publish

namespace PhotoKeeper.Storage

@[simp] theorem vacant_original (alt : Bool) : vacant false alt = .original := rfl
@[simp] theorem vacant_occupied (alt : Bool) :
    vacant true alt = if alt then .conflict else .alternate := by cases alt <;> rfl

end PhotoKeeper.Storage
