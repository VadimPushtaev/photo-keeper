import PhotoKeeper.Local.Cleanup
open PhotoKeeper.Local
example : admit (m := Id) false true false false = .mismatch := rfl
example : admit (m := Id) false true true true = .preview := rfl
example : admit (m := Except String) true (.error "must skip") (.error "must skip") false = .ok .keep := rfl
