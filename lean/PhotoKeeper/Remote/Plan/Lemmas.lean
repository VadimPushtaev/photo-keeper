import PhotoKeeper.Remote.Plan
namespace PhotoKeeper.Remote

/-- Without a verified archive path, remote cleanup keeps the source and skips the upstream check,
in both preview and live runs. -/
@[simp] theorem keep_unverified [Monad m] (present : path → m Bool) (dryRun : Bool) :
    admission none present dryRun = pure .keep := rfl

end PhotoKeeper.Remote
