# Using Lean in photo-keeper

Python is the entry point for photo-keeper. When we migrate a component, its data and behavior move to small Lean modules. Keep the CLI stable. When all callers need only the result of an operation, keep the intermediate types in Lean. For example, Python imports `Layout` and calls `layout.folder_paths()` to list matching archive directories.

## Binding a Lean component to Python

Compile Lean to C with Lake and expose the functions with `@[python "name"]`. The [binding module](lean/PhotoKeeper.lean) registers them with `#export_python_registry`. Use `derive_python` on structures that Python needs to construct. Keep a nested structure private to Lean when its parent can expose the whole operation. The pinned [lean.py fork](https://github.com/VadimPushtaev/lean.py/tree/feat/returned-records) reads the registry and calls the shared library using ctypes. The upstream submodule supplies the native Python bridge.

The [build script](build.py) compiles the binding modules and bundles the Lean shared library, upstream bridge, private Python loader, and licenses. It generates lean.py’s description of the C types from the pinned toolchain’s header. This lets a wheel load from a read-only installation with no compiler or Lean installation. The wheel build uses auditwheel to identify the glibc version required by the compiled libraries and set the matching manylinux tag. Generated Python, C, object files, and shared libraries are ignored.

Keep a Python value type when callers rely on `pathlib.Path`, keyword arguments, frozen dataclass equality, hashing, or pickling. Use `LeanLibrary.value_class` to generate a frozen dataclass from a Lean constructor. Exports in the same namespace whose first parameter has the constructor’s return type become Python methods. The library preserves keyword arguments and owns the thread-local handles. [layout_args](src/photo_keeper/bindings/conversions.py) defines the public constructor and converts its paths. The [Layout subclass](src/photo_keeper/layout.py) translates folder results and errors for Python callers. Filesystem names cross as UTF-8 bytes with `surrogatepass`. Years and months cross as decimal strings to preserve Python integer precision.

Lean keeps each matched folder’s path components and captured calendar fields together. The [scan plan](lean/PhotoKeeper/Layout/Scan.lean) gives each directory one slot in discovery order. A later layout that matches the same directory takes over that slot. A nested root is excluded from its parent’s walk. Lean computes the relative directory and resolves each date field independently when rendering the destination.

Python holds one opaque plan for a local scan. It walks the scheduled directories, sends their path components as one JSON array of octet arrays per directory, and applies Lean’s child exclusions to `Path.walk`. For each file, Python supplies the capture or modification date and joins the relative filename to the directory rendered by Lean. Archive lookup receives a list of paths once per planning pass. Individual folders and their captured dates stay inside Lean.

Lean runs template discovery using two [Python filesystem operations](src/photo_keeper/_layout_fs.py). They check a path with `lstat` and scan a directory descriptor opened with `O_NOFOLLOW`. Lean supplies the filename filter and decides when to descend. The bridge returns the original filesystem exception to the Python caller. Compiled Lean tests can supply a deterministic filesystem through the same [interface](lean/PhotoKeeper/Layout/Directory.lean).

## Remote copy and cleanup

Python constructs a frozen, keyword-only `StepConfig`. Its source, destination and routes retain the original Python layout objects. Lean validates the time window and creates an opaque remote plan from the destination layout, date source, batch size and window. [Step binding](lean/PhotoKeeper/Bindings/Step.lean) · [Remote plan](lean/PhotoKeeper/Remote/Plan.lean)

A remote listing crosses the boundary once per scan. Rows travel in JSON chunks so Lean can release each decoded chunk while building the snapshot. Duplicate checks span the entire listing. Python decodes rclone JSON, interprets ISO datetimes, and supplies literal filename bytes and Unicode case folds. Lean validates paths, sizes and checksums, rejects duplicates, and constructs the listing. `RemoteFile` and `ModifiedWindow` are internal Lean records. The chain keeps an opaque snapshot for previews and asks for fresh snapshots before live cleanup. Local scans also supply snapshots for upstream presence checks. [Listing validation](lean/PhotoKeeper/Remote/RcloneListing.lean) · [Snapshot and window selection](lean/PhotoKeeper/Remote/Listing.lean)

The Lean copy driver decides which files are already verified, which files to download together, and which staged files can be published after a partial failure. The cleanup driver verifies the archived copy and checks earlier inputs before requesting deletion. Local and remote cleanup share the same upstream matcher. It requests a local digest only when the earlier listing requires that algorithm. [Copy driver](lean/PhotoKeeper/Bindings/Remote/Copy.lean) · [Cleanup driver](lean/PhotoKeeper/Bindings/Remote/Cleanup.lean) · [Presence proofs](lean/PhotoKeeper/Remote/Presence/Theorems.lean)

Each driver returns a lean.py callable that accepts the I/O adapter for that run. Python runs rclone and ExifTool, reads and hashes actual files, publishes them atomically, and owns temporary-directory lifetimes. Exceptions from those operations travel back to the caller, including interrupts. Lean's proofs cover decisions given the reported evidence. The CLI tests check the filesystem, counters, exit status, and rclone manifests across the boundary. [Host operations](src/photo_keeper/remote/transfer_io.py) · [CLI failure cases](tests/test_remote_cli.py) · [Real rclone system tests](tests/test_integration.py)

## Path conflicts

[Plan validation](lean/PhotoKeeper/Paths/Plan.lean) checks a chain's local inputs and outputs in order and returns the first conflicting step number. The same step paths produce a lock plan. [Access checks](lean/PhotoKeeper/Paths/Access.lean) decide whether two runs conflict and identify the first conflicting path in the proposed run. Path accesses, modes, and layout overlap are internal to Lean.

Python reads TOML and performs the OS locks. It passes normalized path components and their Unicode case folds to Lean in batches. The [lock binding](lean/PhotoKeeper/Bindings/Paths.lean) returns an opaque plan. Python can write its entries in the existing JSON format, load an active plan, and ask about a conflict. Lean accepts the older boolean modes when loading records. [Lock tests](tests/unit/test_locking.py) exercise both formats and concurrent runs.

## Organizing a Lean module

Keep each implementation file focused on one responsibility. For a module such as `Layout/Overlap.lean`, put its proof files in the sibling directory `Layout/Overlap/`.

| File | Purpose | Example from layout overlap |
|---|---|---|
| [Overlap.lean](lean/PhotoKeeper/Layout/Overlap.lean) | The types and functions that implement the behavior. | Decide whether two paths can overlap. |
| [Overlap/Lemmas.lean](lean/PhotoKeeper/Layout/Overlap/Lemmas.lean) | Reusable propositions. Proofs in this module and other modules may import them. | `compatible_comm` proves that swapping two components preserves compatibility. |
| [Overlap/Theorems.lean](lean/PhotoKeeper/Layout/Overlap/Theorems.lean) | High-level statements of the module's contract. Theorems in the file may use each other. If another module needs a result, put the reusable statement in `Lemmas.lean`. | `ancestor_overlaps_descendant` proves that a path overlaps every descendant. |
| [Overlap/Tests.lean](lean/PhotoKeeper/Layout/Overlap/Tests.lean) | Concrete Lean propositions, usually written as `example`. Choose values that make the intended behavior easy to see. | A `{month}` component is incompatible with `"13"`. |

Both lemmas and high-level theorems use Lean's `theorem` keyword. Their role and intended reuse determine which file they belong in.

## Keeping effectful loops provable

Prefer an ordinary `def` with structural recursion or a proved decreasing measure. In [folder traversal](lean/PhotoKeeper/Layout/Folders.lean), every recursive call to `collectFolders` consumes one component of the template. The loop over each directory folds over a finite array. Lean checks termination of the traversal assuming each filesystem operation returns. Its [theorems](lean/PhotoKeeper/Layout/Folders/Theorems.lean) cover accepting directory leaves, rejecting other file types, and reporting lookup errors only for matching names.

When an effectful loop has no decreasing measure available to Lean, put one transition in a total `def` and keep the repeating driver small. Prove the transition's decisions. If reasoning about several transitions, use a step count for induction in the proof. The running code can still take one step at a time. Document the external progress assumption, such as a directory stream eventually ending.

## Choosing proofs and tests

Prioritize general theorems for an ordinary `def`. Use a few concrete `example`s in `Tests.lean` for clarity. When an unavoidable `partial def` is opaque to Lean's proof kernel, call that compiled function directly in runtime tests, covering results, errors, and resumption if it maintains a cursor.

The [compiled folder tests](lean/PhotoKeeper/Layout/Folders/RuntimeTests.lean) exercise the complete eager traversal on a small filesystem fixture, including discovery order, empty directories, and interruption. Python tests exercise the real filesystem callbacks.

## Checking the Python boundary

Keep Python tests alongside the Lean checks. Import the built extension through its public API and exercise what Python callers observe. For example, the Lean overlap theorem covers every pair of Lean paths. [tests/test_layout.py](tests/test_layout.py) also checks that Python `Path` values containing unusual filenames survive conversion and that directory errors surface when `folder_paths()` is called.

Include new proof and example modules in [LayoutChecks.lean](lean/LayoutChecks.lean). Run `lake build LayoutChecks` to check the proofs and examples, and `lake test` to execute the Lean runtime tests. `make test` runs both, rebuilds the extension, and runs pytest.
