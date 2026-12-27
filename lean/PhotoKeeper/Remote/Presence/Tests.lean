import PhotoKeeper.Remote.Presence

open PhotoKeeper.Remote

example : matchesUpstream (m := Id) (fun _ => "different") [("md5", "abc")]
    [some ("md5", "other"), none] = true := rfl
example : matchesUpstream (m := Id) (fun _ => "abc") []
    [some ("md5", "other"), some ("md5", "abc")] = true := rfl
example : matchesUpstream (m := Id) (fun _ => "abc") [("md5", "different")]
    [some ("md5", "abc")] = false := rfl
