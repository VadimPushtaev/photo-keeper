import PhotoKeeper.App.Workflow

open PhotoKeeper.App

example : cleanupPass (m := Id) (fun seen (_ : Nat) => {copied := seen.size})
    #[] {failed := 3} [1,2,3] = {copied := 3, failed := 3} := rfl
