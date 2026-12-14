# Photo Keeper development guidelines

## Python classes and functions

- Give each application class its own small module. Group related modules into packages by responsibility, as in `local`, `remote`, and `storage`.
- If only one class uses a helper, make it a private method of that class. When multiple classes share behavior, prefer a class that owns it and exposes public methods. For example, local and remote copies both use `FilePublisher` to publish a verified file.
- If a standalone function is simpler, put it in a functions-only module. Keep standalone functions and class definitions in separate files.
- Never import a private function from another module. Call the owning class's public interface or give a genuinely shared function a public name in its own module.
- Use keyword-only parameters for application calls with multiple arguments. Use `*` in signatures and `kw_only=True` for dataclasses. For a single argument, prefer a keyword when its name clarifies the call. Preserve positional signatures required by Python protocols or the Lean binding.

## Python method tests

Every method must have at least one focused pytest test that calls it and asserts its behavior. This includes private methods, constructors, properties, static methods, and class methods. Exercise constructors by creating an instance and properties by reading or setting them. Keep integration and system tests alongside these method tests.

Name the test by appending the exact method name to `test_`. For a specific case, append `__` and a short description of the behavior.

| Method | General test | Test for a specific case |
|---|---|---|
| `select` | `test_select` | `test_select__skips_missing_timestamp` |
| `_includes` | `test__includes` | `test__includes__excludes_end` |

For example, `test__includes__excludes_end` calls `window._includes(window.modified_before)` and asserts that it returns `False`.
