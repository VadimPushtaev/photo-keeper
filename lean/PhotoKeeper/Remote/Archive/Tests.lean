import PhotoKeeper.Remote.Archive
open PhotoKeeper.Remote

private def file : Listed := ⟨⟨"img".toUTF8, 3, none, none⟩, "img"⟩
example : (verifySize file true (some 3)).isOk = false := rfl
example : (verifySize file false (some 2)).isOk = false := rfl
example : verifyDigest none "abc" = .ok ("sha256", "abc") := rfl
