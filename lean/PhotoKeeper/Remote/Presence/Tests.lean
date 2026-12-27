import PhotoKeeper.Remote.Presence

open PhotoKeeper.Remote

example : compareSums [("sha256", "abc")] [some ("md5", "other"), none] = .hash "md5" := rfl
example : compareSums [("md5", "abc")] [some ("md5", "other"), none] = .present := rfl
example : compareSums [("md5", "abc")] [some ("md5", "other")] = .absent := rfl
