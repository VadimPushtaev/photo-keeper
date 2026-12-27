import PhotoKeeper.Storage.Publish

namespace PhotoKeeper.Storage

/-- If the original filename is free, the publisher chooses it regardless of whether the alternate
name is occupied. -/
@[simp] theorem vacant_original (alt : Bool) : vacant false alt = .original := rfl
/-- If the original filename is occupied, the publisher chooses the alternate name when it is free
and reports a conflict when it is occupied. -/
@[simp] theorem vacant_occupied (alt : Bool) :
    vacant true alt = if alt then .conflict else .alternate := by cases alt <;> rfl

end PhotoKeeper.Storage
