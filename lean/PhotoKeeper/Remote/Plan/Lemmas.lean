import PhotoKeeper.Remote.Plan
namespace PhotoKeeper.Remote

@[simp] theorem keep_unverified [Monad m] (present : path → m Bool) (dryRun : Bool) :
    admission none present dryRun = pure .keep := rfl

end PhotoKeeper.Remote
