import PhotoKeeper.Remote.Archive
open PhotoKeeper.Remote

private def file : Listed := ⟨⟨"img".toUTF8, 3, none, none⟩, "img"⟩
example : (verificationKind file true).isOk = false := rfl
example : (verifiedSize file (some 2)).isOk = false := rfl
example : verifyDigest none "abc" = .ok ("sha256", "abc") := rfl
