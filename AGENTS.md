# Photo Keeper development guidelines

## Python classes and functions

- Give each application class its own small module. Group related modules into packages by responsibility, as in `local`, `remote`, and `storage`.
- If only one class uses a helper, make it a private method of that class. When multiple classes share behavior, prefer a class that owns it and exposes public methods. For example, local and remote copies both use `FilePublisher` to publish a verified file.
- If a standalone function is simpler, put it in a functions-only module. Keep standalone functions and class definitions in separate files.
- Never import a private function from another module. Call the owning class's public interface or give a genuinely shared function a public name in its own module.
- Use keyword-only parameters for application calls with multiple arguments. Use `*` in signatures and `kw_only=True` for dataclasses. For a single argument, prefer a keyword when its name clarifies the call. Preserve positional signatures required by Python protocols or the Lean binding.

## Python method tests

Give every method and standalone function a focused pytest test that calls it and asserts its behavior. This includes private methods, properties, static methods, and class methods. Exercise properties by reading or setting them. Keep integration and system tests alongside these tests.

A constructor that only stores arguments or sets simple defaults may skip a dedicated test. When `__init__` does meaningful work, such as building an index or configuring a parser, exercise it by creating an instance and checking the resulting behavior. Name that test `test_init`.

Name the test by appending the exact method name to `test_`. For a specific case, append `__` and a short description of the behavior.

| Method | General test | Test for a specific case |
|---|---|---|
| `select_remote_files` | `test_select_remote_files` | `test_select_remote_files__half_open_interval` |
| `_window_bounds` | `test__window_bounds` | `test__window_bounds__rejects_missing_end` |

For example, a test of `StepConfig.select_remote_files` calls the method with a file at the upper time bound and asserts that the result is empty.
