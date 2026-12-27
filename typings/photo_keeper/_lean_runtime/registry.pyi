class FuncInfo:
    exportName: str  # noqa: N815

class LibraryRegistry:
    funcs: tuple[FuncInfo, ...]
    types: tuple[object, ...]
