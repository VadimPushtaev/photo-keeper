# Using Lean in photo-keeper

Python is the entry point for photo-keeper. When we migrate a component, its data and behavior move to small Lean modules. Python callers keep their existing imports, constructors, and methods. For example, callers can still use `from photo_keeper.layout import Layout` and iterate over `layout.folders()`.

## Binding a Lean component to Python

Compile Lean to C and link the compiled code into a Python extension. For new bindings, write and commit a small SWIG interface (`.i`). SWIG generates the CPython binding code at build time. Keep generated C, C++, and extension binaries out of version control.

Give operations explicit C names with `@[export ...]`. Let SWIG generate CPython entry points from these declarations. Share conversions for common types, and use opaque handles when Lean state must survive between calls. Python can keep a small value class for language-specific behavior such as pickling. Keep component decisions in Lean and count all handwritten boundary code when choosing the interface.

## Organizing a Lean module

Keep each implementation file focused on one responsibility. Give the module three companion files:

- `Lemmas.lean` contains reusable propositions that other modules can import.
- `Theorems.lean` states high-level module contracts. If another module needs a result, move the reusable statement to `Lemmas.lean`.
- `Tests.lean` gives concrete examples checked by Lean. Also exercise compiled partial definitions directly and keep Python tests for the public interface.
