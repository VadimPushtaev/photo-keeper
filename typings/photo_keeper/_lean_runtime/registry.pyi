# Field names follow the pinned lean.py registry API.

class TypeRepr:
    def python_annotation(self) -> str: ...

class CtorInfo:
    fields: tuple[TypeRepr, ...]

class TypeInfo:
    isStructure: bool  # noqa: N815
    fieldNames: tuple[str, ...]  # noqa: N815
    noneDefaults: tuple[str, ...]  # noqa: N815
    ctors: tuple[CtorInfo, ...]

class LibraryRegistry:
    def find_type(self, name: str) -> TypeInfo | None: ...
