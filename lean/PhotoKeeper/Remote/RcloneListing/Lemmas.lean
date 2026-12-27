import PhotoKeeper.Remote.RcloneListing
namespace PhotoKeeper.Remote.RcloneListing

theorem parsed_path_is_safe (raw : Candidate) (r : Listed) (h : parse raw = .ok r) :
    safeName r.path = true := by
  unfold parse at h
  split at h <;> try contradiction
  dsimp only at h
  split at h <;> simp_all [pure, bind, Except.bind, throw]
  split at h <;> try contradiction
  split at h <;> simp_all
  split at h <;> simp_all [Except.pure]
  subst r
  assumption

end PhotoKeeper.Remote.RcloneListing
