"""Values returned by the standard JSON decoder."""

type JsonValue = bool | int | float | str | list[JsonValue] | dict[str, JsonValue] | None
