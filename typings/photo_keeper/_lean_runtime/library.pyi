from pathlib import Path

from photo_keeper._lean_runtime.registry import LibraryRegistry

class LeanLibrary:
    registry: LibraryRegistry
    def __init__(self, dylib_path: Path, library_name: str) -> None: ...
    def run_cli(self, argv: list[list[int]], /) -> int: ...
