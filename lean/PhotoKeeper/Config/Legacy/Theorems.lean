import PhotoKeeper.Config.Legacy

namespace PhotoKeeper.Config

/-- In a legacy chain, the copy step takes its deletion setting from the source flag. When monthly
organization is enabled, the additional organize step takes its deletion setting from the raw flag. -/
theorem legacy_cleanup_permissions (src dating : String) (dest subdir : Layout)
    (recursive month : Bool) (flags : Deletion) :
    (legacySteps src dest subdir recursive month dating flags).map (·.delete_source) =
      if month then [flags.source, flags.raw] else [flags.source] := by
  cases month <;> rfl

end PhotoKeeper.Config
