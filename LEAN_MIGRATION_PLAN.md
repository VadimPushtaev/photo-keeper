# Finish the Photo Keeper migration to Lean

This plan starts at `ace62ab`, the merge of [PR #12](https://github.com/VadimPushtaev/photo-keeper/pull/12). It describes one future implementation PR made of small, independently reviewable commits.

## Agreed scope

| Decision | Agreement |
|---|---|
| Entry point | Keep the installed Python console script and the wheel with lean.py. The launcher passes command arguments to Lean and returns its exit status. |
| Runtime Python | Lean owns every application decision. Retain a small Python adapter only for a demonstrated capability gap. Record the operation it performs, why it is needed and the test a Lean replacement must pass. |
| Compatibility | Preserve the CLI, exit statuses, summary fields, configuration, archive names and bytes, old lock records, cron command and wheel installation. Retire Python imports as their production callers disappear. |
| Test ownership | Keep Python system and CLI tests. Before removing a Python unit test tied to a retiring class, identify the equivalent Lean proof or compiled test and an outer test for any visible behavior. Continue direct Python tests for every surviving method under [AGENTS.md](AGENTS.md). |
| Delivery | Use one implementation PR with small green commits. Once the migration is complete, review the whole diff, fix findings, add regression coverage and review the revised diff. Repeat until there are no outstanding findings. Run the full checks and installed-wheel acceptance suite on the final revision. Merge once, then deploy locally on explicit request. |

## Dependency choices

The plan starts with the existing toolchain. Python declares zero third-party runtime packages. The wheel already bundles lean.py and the Lean runtime, and the application already invokes rclone and ExifTool. [Package metadata](pyproject.toml) · [Wheel build](build.py)

| Capability | First implementation to evaluate |
|---|---|
| Read TOML | Try `Lake.Toml.loadToml` from the pinned Lean toolchain. Compare results with Python’s `tomllib`, including dates and invalid input, and verify the installed wheel can load the parser. |
| Compute content digests | Keep the current `hashlib` primitives and rclone’s provider-specific `hashsum` available. Lean can choose the algorithm and own Dropbox block handling. A maintained Lean binding to OpenSSL’s libcrypto is one hypothetical way to remove that adapter. [Local digests](src/photo_keeper/storage/local_storage.py) · [Provider digests](src/photo_keeper/storage/remote_checksum_storage.py) |
| Lock and publish files | Test Lean’s `IO.FS.Handle.tryLock` against a lock held by the old Python release. Check no-follow opens, hard-link publication and fsync separately. The existing `os` and `fcntl` calls can supply individual operations if a gap is demonstrated. [Run locks](src/photo_keeper/locking/run_locks.py) · [Publisher](src/photo_keeper/storage/file_publisher.py) |

Use the existing toolchain wherever it meets the requirements. The implementation may add and install any dependency the migration needs. For each addition, document which operation needs it and whether it is used only at build time, bundled in the wheel, or installed separately on the cron host. Verify the resulting wheel in the clean-install test.

## What previous migrations taught us

| Merged work | What to carry forward |
|---|---|
| [#2](https://github.com/VadimPushtaev/photo-keeper/pull/2) put Layout in a compiled, wheel-bundled Lean library. [#3](https://github.com/VadimPushtaev/photo-keeper/pull/3) generated its Python methods. | Use the pinned lean.py build while Python calls Lean. Verify the installed wheel outside the checkout. The SWIG prototype in [#1](https://github.com/VadimPushtaev/photo-keeper/pull/1) was never merged. |
| [#4](https://github.com/VadimPushtaev/photo-keeper/pull/4) exposed Folder as a returned record. [#11](https://github.com/VadimPushtaev/photo-keeper/pull/11) removed that binding when scan planning moved to Lean. | Move the consumer as well as the data. A caller that needs a directory should receive a directory, without having to reconstruct a folder or interpret its traversal state. |
| [#8](https://github.com/VadimPushtaev/photo-keeper/pull/8) moved the step and remote input records. [#9](https://github.com/VadimPushtaev/photo-keeper/pull/9) made the modification window internal. [#10](https://github.com/VadimPushtaev/photo-keeper/pull/10) moved path conflicts and lock planning. | Keep validation and its caller on the same side. Check existing contracts including half-open dates, the first reported conflict and older lock records. |
| [#12](https://github.com/VadimPushtaev/photo-keeper/pull/12) moved remote copy and cleanup, then fixed byte-name errors and large-listing regressions in review. | Start with the installed command and observable outcomes. Carry forward bounded decoding, ordered checksum evidence and at most one digest read per extra algorithm in each upstream query. |

## Where the boundary moves

| Area | On main after #12 | Proposed end state |
|---|---|---|
| Configuration and layout | Python reads TOML, expands legacy chains and constructs Layout and StepConfig. Lean validates layouts, step options and path overlaps. | Lean owns the inventory, steps, layouts and command decisions. A CLI invocation is the largest unit of work crossing the boundary. |
| Local work | Python walks disk, chooses routes, stages files and cleans raw copies. Lean owns folders and scan planning. | Enumeration, route choice, staging, publication and cleanup run under a Lean driver. File records and copy evidence stay with that driver. |
| Remote and chain work | Lean owns remote copy policy and cleanup admission. Python owns the chain, OS effects, result counters and lock records, and holds opaque native handles. | Lean owns chain ordering, locks, remote and local drivers, typed errors, counters and output. rclone and ExifTool remain external programs. |
| Distribution | The Python console script loads a shared library from a versioned wheel. Cron runs the `current` release. | Keep one installable artifact. Exercise upgrades while an older invocation can still hold locks, and verify that the previous release can run against the same archive and config. |

## Baseline and acceptance fixtures

Start the implementation PR with tests that pass against the released revision. Record the observed exit code, counters, archive paths and bytes, retained inputs, and tool calls for each case. Run old and new builds on separate disposable copies of each fixture. Substitute a transport or subprocess at the same observable boundary in both versions so tests survive the removal of Python classes. For side-effect failures, use a controllable rclone or ExifTool executable, fake clock or filesystem error at the narrowest necessary boundary. Keep real local rclone remotes and real ExifTool in the installed-CLI suite. A real user archive is never a test fixture.

| Behavior to protect | Start with these tests | Bring to the CLI boundary before moving the owner |
|---|---|---|
| Config, commands and interrupts | [CLI](tests/test_cli.py), [configuration](tests/test_config.py), [time windows](tests/test_window.py) | Compare legacy and explicit step configurations, first-error precedence, disabled and unknown chains, `login` with and without a config, and exit statuses 0/1/2/130. |
| Local organization and publication | [organize](tests/test_organize.py), [storage](tests/unit/test_storage.py), [hashing](tests/test_hashing.py) | Check capture/mtime fallback, camera and route selection, nested routes, timestamp preservation, long names, existing alternate names, and a concurrent publisher. A source change while staging must leave the archive and source safe. |
| Ordered cleanup across steps | [steps](tests/test_steps.py), [remote CLI](tests/test_remote_cli.py), [integration](tests/test_integration.py) | Exercise a remote → local → previous-output chain in preview, live run and retry. Change upstream evidence between copy and cleanup. Assert uncertain evidence keeps the source, verified successes can survive a partial batch, and a cleanup failure stops later cleanup steps. |
| Locks and operating-system behavior | [locking](tests/unit/test_locking.py), [integration](tests/test_integration.py) | Use separate processes to exercise overlapping deletes, compatible publishers, a live record from the old version, an abandoned record and Ctrl-C. Check lock and staging cleanup and that a subsequent run succeeds. |

## Sequence for the implementation PR

Each numbered stage can take several commits. First add any missing outer test to the old implementation. Then land a small Lean module with its proofs, switch a real caller, and remove the superseded Python path and its binding when the last consumer moves. During a transition, keep one implementation in the production path so a comparison cannot execute a write or deletion twice.

| Stage | What moves | Acceptance check |
|---|---|---|
| 1. Capture the baseline | Land the acceptance fixtures above. Inventory the Python callers of the [native registry](lean/PhotoKeeper.lean), including Python callbacks invoked by Lean. Measure listing time and peak memory and same-size cleanup index construction on fixed inputs. | The baseline passes on the original release. Record which cases already exist, which need promoting and which regressions are known. |
| 2. Media and publication | Move ExifTool tag precedence and date/camera interpretation, hash-provider selection, alternate-name construction, target choice and publication retry policy. Keep the existing hash algorithms and rclone provider digests. Share the publisher between local and remote paths. | Prove decisions about equal and different content given the observed size and digest. Exercise block boundaries for Dropbox hashes, the no-overwrite hard link, lost races, staged verification, fsync and mtime on disk. |
| 3. Local cleanup | Port `LocalCleanup` to a Lean operation over a batch of copy records and the existing presence index. Initially the Python local copier supplies those records. Move source and archive rechecks, unlink admission and per-file failure accounting together. | Prove unlink requires absence upstream and matching fresh evidence for both files. CLI fixtures change each of those inputs separately and confirm the source survives. |
| 4. Local copy and organize | Move enumeration, metadata requests, route selection and the staging driver into Lean, reusing the scan plan and destination rendering. Move `LocalFile`, `SortedCopy` and `SortResult` together. The Python chain can now pass a single opaque result from local copy to the cleanup operation in stage 3. Delete the temporary record conversion. | A nested route is visited once. A dry run performs no archive or source writes. Changed input cannot be published. Python no longer iterates over scan slots or constructs a record for each local file. |
| 5. Remote effects | Move archive lookup, remote counters, rclone argument and manifest construction, listing normalization and batch lifetime out of `ArchiveIO`, `TransferIO` and `Rclone`. Extract the existing remote drivers from their Python-specific bindings as each effect gets an owner. Share the publisher and digest operations from stage 2. | Keep one bounded decode per chunk and validate the whole listing before acting. Recheck partial transfers, request limits, literal filenames, timezone offsets, stderr, interruption and removal of staging directories. A low-level host operation may supply a digest; Lean decides when one is needed. |
| 6. Configuration | Move `ConfigLoader`, `StepParser`, chain defaults, legacy expansion, routes, named-chain selection and errors into small Lean modules. Reuse step validation, layout construction and path-conflict checks. If TOML decoding is separate, pass typed syntax preserving TOML date/time values and source order. | Equivalent legacy and explicit configs produce the same step sequence. Test relative config paths, home expansion errors, Unicode folding, timezone precision and ordered diagnostics through `check-config`. |
| 7. Locking | Give Lean ownership of lock acquisition order, record encoding/decoding, stale-record handling and release. Reuse the existing Lean access plan. Isolate descriptor operations, no-follow opens and OS locks so their lifetimes can be tested. | Old and new processes can share a destination when allowed and reject a conflicting run. Malformed active records fail closed. Interrupts release owned resources. Python lock-plan serialization and overlap-query exports can go. |
| 8. Chain and commands | Move `ChainRunner`, `ExecutedStep`, `RunResult` and command dispatch. Lean resolves `previous`, runs copy passes before cleanup, builds fresh upstream snapshots for live cleanup, and reports the existing summaries. Wire `run`, `check-config`, `list-chains` and `login` through the final entry point. | Python no longer constructs `Layout` or `StepConfig`, passes `Listing`, `Presence` or `RemotePlan`, or holds lock or copy evidence. Remove their registered exports, wrappers, converters and typing stubs after checking all consumers. |
| 9. Verify the shipped boundary | Audit the remaining runtime Python files, every exported symbol and each callback, including those in `_layout_fs.py` and the Lean remote effects module. Record the caller and purpose of each remaining crossing. Update the architecture documentation to match the shipped code. | Build a wheel from the commit, install it in a fresh environment outside the checkout, and exercise every command. Compare CLI fixtures and scaling measurements with stage 1. |

## Checking which Python can actually disappear

During the baseline stage, exercise the candidate runtime operations on the supported Linux wheel. Start with an undecodable filename, a symlinked directory, two competing publishers, a lock held by another process, and Ctrl-C during a child process. Compare Unicode case folding, ISO timestamps and timezone offsets with current behavior. For hashing, use existing library implementations and provider test vectors. Keep large files streaming and pass filenames to tools as data. Use the same fixtures through whichever adapter survives.

One end-state smoke test should run the installed CLI in a clean environment with only its documented runtime dependencies. Inspect the final export registry and the Python package together. A required Python capability should be expressible as an operation such as “open this directory without following a symlink.” Choosing a route, deciding whether a staged download can be published or authorizing deletion belongs in Lean. Keep build, wheel and deploy tooling independent of that runtime audit.

## Proof and test gates

Keep domain modules small. Put reusable facts in sibling `Lemmas.lean`, high-level contracts in `Theorems.lean` and concrete examples in `Tests.lean`. Import the checks into `lean/LayoutChecks.lean`. Extend the Lake test driver, which currently runs the folder runtime suite, so `lake test` also executes the new effectful scenarios. Prefer total `def`. If an effectful loop has no decreasing measure, prove one transition and run the compiled loop against a finite scripted host, including errors and interruption. A theorem about the evidence required to delete a file belongs in Lean. Showing that the live driver obtained fresh evidence and requested the correct unlink belongs in an integration test. [Project Lean conventions](LEAN.md)

Run `make check` as stages land and again after the final review fixes. It checks Ruff, formatting, strict mypy, Lean proofs and runtime tests, the native build, pytest with branch coverage, and the Poetry lockfile. The reviewed baseline had 540 passing Python tests and 98.33% branch-inclusive coverage; the repository threshold is 95%. Track coverage of behaviors as ownership moves. For performance, repeat the 20,000-photo listing and 32,000-same-size-entry fixtures on the same host and inspect scaling as input doubles. The #12 review observed 183 MiB peak process memory and about 0.02 s for index construction respectively. Record the input generator, environment and results in the implementation PR so reviewers can reproduce the comparison. [Project checks](Makefile)
