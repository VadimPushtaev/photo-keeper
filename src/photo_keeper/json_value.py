"""Values returned by the standard JSON decoder."""

type JsonValue = None | bool | int | float | str | list[JsonValue] | dict[str, JsonValue]
