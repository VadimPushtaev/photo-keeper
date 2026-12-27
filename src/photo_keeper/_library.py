from pathlib import Path

from photo_keeper._lean_runtime.library import LeanLibrary

library = LeanLibrary(
    Path(__file__).resolve().parent / "_lean_runtime" / "libPhotoKeeper.so", "PhotoKeeper"
)
