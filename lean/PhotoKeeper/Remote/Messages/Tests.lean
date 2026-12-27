import PhotoKeeper.Remote.Messages

open PhotoKeeper.Remote

example : formatSize (-1) = "unknown size" := by native_decide
example : formatSize 1023 = "1023 B" := by native_decide
example : formatSize 1024 = "1.0 KiB" := by native_decide
example : formatSize 1536 = "1.5 KiB" := by native_decide

private def file (name : String) (size : Int) : Listed :=
  ⟨⟨name.toUTF8, size, none, none⟩, name⟩

example : batchMessage #[file "one" (-1)] 1 1 =
    "Downloading batch 1/1 (1 file, size unknown).".toUTF8 := by native_decide
example : batchMessage #[file "first" 3, file "second" 3] 1 1 =
    "Downloading batch 1/1 (2 files, 6 B). Largest listed file is first (3 B).".toUTF8 := by native_decide
