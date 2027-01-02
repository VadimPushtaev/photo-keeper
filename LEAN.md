# Using Lean in Photo Keeper

The installed Python command calls one Lean function, `run_cli(argv)`, and returns its exit status. Arguments cross as UTF-8 bytes with `surrogatepass` so Unix filenames survive the round trip. Layouts, steps, listings, locks and copy evidence stay in the compiled application. [Launcher](src/photo_keeper/cli.py) · [Lean command](lean/PhotoKeeper/App/Main.lean) · [Export registry](lean/PhotoKeeper.lean)

## Following a command

| Area | Where to start | What it owns |
|---|---|---|
| Configuration | [Config/Load.lean](lean/PhotoKeeper/Config/Load.lean) | Builds the chain inventory from an ordered TOML document, expands legacy chains and validates paths, windows and rates. |
| Chain execution | [App/Runner.lean](lean/PhotoKeeper/App/Runner.lean) and [App/Workflow.lean](lean/PhotoKeeper/App/Workflow.lean) | Resolves `previous`, runs copy passes before cleanup, refreshes evidence for live cleanup and accumulates the summary. |
| Locks | [App/Locks.lean](lean/PhotoKeeper/App/Locks.lean) and [Lock/Registry.lean](lean/PhotoKeeper/Lock/Registry.lean) | Chooses which paths to lock, serializes competing runs and reads records written by older releases. |
| Local files | [Local/Scan.lean](lean/PhotoKeeper/Local/Scan.lean), [Local/Copy.lean](lean/PhotoKeeper/Local/Copy.lean) and [Local/Cleanup.lean](lean/PhotoKeeper/Local/Cleanup.lean) | Discovers folders, selects routes, publishes verified files and checks raw and archived content again before deletion. |
| Remote files | [Remote/Transport.lean](lean/PhotoKeeper/Remote/Transport.lean), [Remote/Copy.lean](lean/PhotoKeeper/Remote/Copy.lean) and [Remote/Cleanup.lean](lean/PhotoKeeper/Remote/Cleanup.lean) | Constructs rclone commands, verifies staged batches and protects sources still present in an upstream snapshot. |
| Download staging | [Staging.lean](lean/PhotoKeeper/Remote/Staging.lean) and [Staging/Host.lean](lean/PhotoKeeper/Remote/Staging/Host.lean) | Decides which abandoned batches qualify for removal and holds the Linux lock through deletion. [Proofs](lean/PhotoKeeper/Remote/Staging/Theorems.lean) cover the decision given filesystem observations. [CLI tests](tests/test_staging.py) exercise lock inheritance and interruption. |

## Where Python is involved

Lake compiles Lean to C and links a shared library. The pinned lean.py loader invokes the exported command through ctypes. The wheel includes the native library, Lean runtime and generated loader metadata. It runs without a Lean toolchain. Generated outputs are ignored. [Build script](build.py) · [Wheel backend](wheel_backend.py)

Lean calls Python standard-library operations through lean.py for OS calls, `hashlib`, Unicode case folding, date handling, subprocesses, JSON decoding, argument parsing and logging. This preserves existing tool argv, Ctrl-C handling, help text and byte-filename behavior. The archive and cleanup rules live in Lean. rclone and ExifTool remain external executables. [POSIX and filename primitives](lean/PhotoKeeper/Storage/Host.lean) · [Subprocess transport](lean/PhotoKeeper/Remote/Transport.lean) · [ExifTool](lean/PhotoKeeper/Media/Read.lean)

Three project-owned Python modules supply host operations with compatibility requirements.

| Module | Reason for the adapter | Replacement must pass |
|---|---|---|
| [_config_host.py](src/photo_keeper/_config_host.py) | Python’s `tomllib` preserves the deployed syntax and diagnostics. The pinned Lake parser accepts some invalid datetimes, including a leap second. The adapter carries source order, date types and exact numbers into Lean. | [Parser parity](tests/test_cli_config_contract.py) and [typed input](tests/unit/test_config_host.py) |
| [_directory_io.py](src/photo_keeper/_directory_io.py) | Opens a directory with `O_NOFOLLOW` and returns byte-preserving names, file types and per-entry errors. Lean supplies the filter and decides whether to descend. | [Directory errors and symlinks](tests/test_directory_io.py) and [layout CLI cases](tests/test_layout.py) |
| [_lock_host.py](src/photo_keeper/_lock_host.py) | Opens a no-follow POSIX descriptor and applies the same shared/exclusive `flock` used by the deployed release. The Lean handle API does not expose the equivalent no-follow open. | [Lock primitives](tests/test_lock_host.py) and [cross-release processes](tests/test_lock_cli.py) |

## Organizing a Lean module

Keep each implementation file focused on one responsibility. For a module such as `Layout/Overlap.lean`, put its proof files in the sibling directory `Layout/Overlap/`.

| File | Purpose | Example from layout overlap |
|---|---|---|
| [Overlap.lean](lean/PhotoKeeper/Layout/Overlap.lean) | The types and functions that implement the behavior. | Decide whether two paths can overlap. |
| [Overlap/Lemmas.lean](lean/PhotoKeeper/Layout/Overlap/Lemmas.lean) | Reusable propositions. Proofs in this module and other modules may import them. | `compatible_comm` proves that swapping two components preserves compatibility. |
| [Overlap/Theorems.lean](lean/PhotoKeeper/Layout/Overlap/Theorems.lean) | High-level statements of the module's contract. Theorems in the file may use each other. If another module needs a result, put the reusable statement in `Lemmas.lean`. | `ancestor_overlaps_descendant` proves that a path overlaps every descendant. |
| [Overlap/Tests.lean](lean/PhotoKeeper/Layout/Overlap/Tests.lean) | Concrete Lean propositions, usually written as `example`. Choose values that make the intended behavior easy to see. | A `{month}` component is incompatible with `"13"`. |

Both lemmas and high-level theorems use Lean's `theorem` keyword. Their role and intended reuse determine which file they belong in. Give every named lemma and theorem a `/-- … -/` doc comment immediately before the declaration and any attributes. State in plain English what it assumes and what it guarantees.

## Keeping effectful loops provable

Prefer an ordinary `def` with structural recursion or a proved decreasing measure. In [folder traversal](lean/PhotoKeeper/Layout/Folders.lean), every recursive call to `collectFolders` consumes one component of the template. The loop over each directory folds over a finite array. Lean checks termination of the traversal assuming each filesystem operation returns. Its [theorems](lean/PhotoKeeper/Layout/Folders/Theorems.lean) cover accepting directory leaves, rejecting other file types, and reporting lookup errors only for matching names.

When an effectful loop has no decreasing measure available to Lean, put one transition in a total `def` and keep the repeating driver small. Prove the transition's decisions. If reasoning about several transitions, use a step count for induction in the proof. The running code can still take one step at a time. Document the external progress assumption, such as a directory stream eventually ending.

## Choosing proofs and tests

Prioritize general theorems for an ordinary `def`. Use a few concrete `example`s in `Tests.lean` for clarity. When an unavoidable `partial def` is opaque to Lean's proof kernel, call that compiled function directly in runtime tests, covering results, errors, and resumption if it maintains a cursor.

The [compiled folder tests](lean/PhotoKeeper/Layout/Folders/RuntimeTests.lean) exercise the complete eager traversal on a small filesystem fixture, including discovery order, empty directories, and interruption. Python tests exercise the real filesystem callbacks.

## Checking the command boundary

Python tests call the launcher or run the installed console script. Assert the exit status, summary, archive bytes and retained inputs. Scripted transports can change the world between listing, copying and cleanup. System tests also run real rclone and ExifTool against temporary directories. [CLI failure cases](tests/test_remote_cli.py) · [Real-tool integration](tests/test_integration.py)

Import proof and example modules in [LayoutChecks.lean](lean/LayoutChecks.lean). Register effectful suites in the [runtime test driver](lean/PhotoKeeper/RuntimeTests.lean). `lake build LayoutChecks` checks the proofs and `lake test` executes the compiled suites. `make check` also rebuilds the native library and runs pytest, branch coverage, strict mypy, Ruff and the Poetry lock check.
