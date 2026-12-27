import PhotoKeeper.Config.Legacy

namespace PhotoKeeper.Config

/-- Raw cleanup belongs only to the optional organize step; cloud deletion has an independent flag. -/
theorem legacy_cleanup_permissions (src dating : String) (dest subdir : Layout)
    (recursive month : Bool) (flags : Deletion) :
    (legacySteps src dest subdir recursive month dating flags).map (·.delete_source) =
      if month then [flags.source, flags.raw] else [flags.source] := by
  cases month <;> rfl

end PhotoKeeper.Config
