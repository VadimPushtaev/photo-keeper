from dataclasses import field, make_dataclass

from photo_keeper.bindings.library import library


def keyword_record(
    name: str, *, module: str, types: dict[str, object], defaults: dict[str, object] | None = None
) -> type[object]:
    """Project a reflected Lean structure into a frozen keyword-only Python dataclass."""
    schema = library.registry.find_type(f"PhotoKeeper.{name}")
    if schema is None or not schema.isStructure:
        raise TypeError(f"Missing Lean structure PhotoKeeper.{name}")
    values: dict[str, object] = dict.fromkeys(schema.noneDefaults)
    values.update(defaults or {})
    fields: list[tuple[str, object] | tuple[str, object, object]] = []
    for key, lean_type in zip(schema.fieldNames, schema.ctors[0].fields, strict=True):
        annotation = types.get(key, lean_type.python_annotation())
        if key in values:
            fields.append((key, annotation, field(default=values[key])))
        else:
            fields.append((key, annotation))
    return make_dataclass(name, fields, module=module, frozen=True, kw_only=True)
