import PhotoKeeper.Layout.Directory

namespace PhotoKeeper.Layout

/-- With no remaining path components, the path check succeeds immediately. -/
theorem check_empty (fs : FileSystem) (start : Name) : checkPath fs start [] = pure () := rfl

/-- If the next component is `.` or `..`, the path check immediately reports an escape. -/
theorem check_escaping_component (fs : FileSystem) (start part : Name) (rest : List Name)
    (h : escapingPart part = true) :
    checkPath fs start (part :: rest) = throw WalkError.escape := by simp [checkPath, h]

-- Unfolding EIO proves these sequencing laws for both success and error.
instance : LawfulMonad Disk := .mk'
  (id_map := fun x => funext fun s => by
    change EST.bind x (fun a => EST.pure (id a)) s = x s
    unfold EST.bind
    cases x s <;> rfl)
  (pure_bind := fun _ _ => rfl)
  (bind_assoc := fun x f g => funext fun s => by
    change EST.bind (EST.bind x f) g s = EST.bind x (fun a => EST.bind (f a) g) s
    unfold EST.bind
    cases x s <;> rfl)

end PhotoKeeper.Layout
