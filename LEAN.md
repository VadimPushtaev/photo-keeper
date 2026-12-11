# Using Lean in photo-keeper

Python is the entry point for photo-keeper. When we migrate a component, its data and behavior move to small Lean modules. Python callers keep their existing imports, constructors, and methods. For example, callers can still use `from photo_keeper.layout import Layout` and iterate over `layout.folders()`.

## Binding a Lean component to Python

Compile Lean to C and link the compiled code into a Python extension. For new bindings, write and commit a small SWIG interface (`.i`). SWIG generates the CPython binding code at build time. Keep generated C, C++, and extension binaries out of version control.

Layout's template rules, path checks, and traversal are implemented in Lean. Give each function called by the extension a stable C name with `@[export ...]`. The [SWIG interface](native/layout.i) declares these functions and converts common types. Python holds an opaque reference to the Lean layout. Lean's JSON codecs carry structured data across the boundary. Path text is encoded using UTF-8 with Python's `surrogatepass` to preserve filenames that Python represents with surrogate escapes.

Keep the public Python type when callers rely on behavior such as keyword arguments, equality, hashing, or pickling. Both consumers of `Layout.folders()` need the complete collection. One call to the extension returns all matches in discovery order, and Python exposes them as a `list[Folder]`. A filesystem error reaches the caller during that call.

Lean asks for two operations through its [filesystem interface](lean/PhotoKeeper/Layout/Directory.lean). The [Python callbacks](src/photo_keeper/layout.py) use `os.lstat` for file types and `os.scandir` for directory entries. Lean supplies a filename pattern for each scan. Python applies it before checking entry types or sending names back to Lean. The scan opens the directory with `O_NOFOLLOW` and closes it before returning. Python's filesystem codec handles raw POSIX names, and `DirEntry` can report a cached file type. Lean validates dates, decides which errors matter, and chooses when to descend. The same interface lets compiled Lean tests supply deterministic directory listings.

## Organizing a Lean module

Keep each implementation file focused on one responsibility. For a module such as `Layout/Overlap.lean`, put its proof files in the sibling directory `Layout/Overlap/`.

| File | Purpose | Example from layout overlap |
|---|---|---|
| [Overlap.lean](lean/PhotoKeeper/Layout/Overlap.lean) | The types and functions that implement the behavior. | Decide whether two paths can overlap. |
| [Overlap/Lemmas.lean](lean/PhotoKeeper/Layout/Overlap/Lemmas.lean) | Reusable propositions. Proofs in this module and other modules may import them. | `compatible_comm` proves that swapping two components preserves compatibility. |
| [Overlap/Theorems.lean](lean/PhotoKeeper/Layout/Overlap/Theorems.lean) | High-level statements of the module's contract. Theorems in the file may use each other. If another module needs a result, put the reusable statement in `Lemmas.lean`. | `overlaps_symmetric` proves that swapping two paths preserves overlap. |
| [Overlap/Tests.lean](lean/PhotoKeeper/Layout/Overlap/Tests.lean) | Concrete Lean propositions, usually written as `example`. Choose values that make the intended behavior easy to see. | A `{month}` component is incompatible with `"13"`. |

Both lemmas and high-level theorems use Lean's `theorem` keyword. Their role and intended reuse determine which file they belong in.

## Keeping effectful loops provable

Prefer an ordinary `def` with structural recursion or a proved decreasing measure. In [folder traversal](lean/PhotoKeeper/Layout/Folders.lean), every recursive call to `collectFolders` consumes one component of the template. The loop over each directory folds over a finite array. Lean checks termination of the traversal assuming each filesystem operation returns. Its [theorems](lean/PhotoKeeper/Layout/Folders/Theorems.lean) cover accepting directory leaves, rejecting other file types, and reporting lookup errors only for matching names.

When an effectful loop has no decreasing measure available to Lean, put one transition in a total `def` and keep the repeating driver small. Prove the transition's decisions. If reasoning about several transitions, use a step count for induction in the proof. The running code can still take one step at a time. Document the external progress assumption, such as a directory stream eventually ending.

## Choosing proofs and tests

Prioritize general theorems for an ordinary `def`. Use a few concrete `example`s in `Tests.lean` for clarity. When an unavoidable `partial def` is opaque to Lean's proof kernel, call that compiled function directly in runtime tests, covering results, errors, and resumption if it maintains a cursor.

The [compiled folder tests](lean/PhotoKeeper/Layout/Folders/RuntimeTests.lean) exercise the complete eager traversal on a small filesystem fixture, including discovery order, empty directories, and interruption. Python tests exercise the real filesystem callbacks.

## Checking the Python boundary

Keep Python tests alongside the Lean checks. Import the built extension through its public API and exercise what Python callers observe. For example, the Lean overlap theorem covers every pair of Lean paths. [tests/test_layout.py](tests/test_layout.py) also checks that Python `Path` values containing unusual filenames survive conversion and that directory errors surface when `folders()` is called.

Include new proof and example modules in [LayoutChecks.lean](lean/LayoutChecks.lean). Run `lake build LayoutChecks` to check the proofs and examples, and `lake test` to execute the Lean runtime tests. `make test` runs both, rebuilds the extension, and runs pytest.
