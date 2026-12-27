import logging
from contextlib import ExitStack
from pathlib import Path

from photo_keeper.bindings.library import library
from photo_keeper.chain.executed_step import ExecutedStep
from photo_keeper.chain.run_result import RunResult
from photo_keeper.config.chain_config import ChainConfig
from photo_keeper.config.step_config import StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.layout import Layout
from photo_keeper.local.cleanup import LocalCleanup
from photo_keeper.local.step_processor import LocalStepProcessor
from photo_keeper.locking.run_locks import RunLocks
from photo_keeper.remote.rclone import Rclone
from photo_keeper.remote.run import run_remote
from photo_keeper.storage.local_storage import LocalStorage

logger = logging.getLogger(__name__)


class ChainRunner:
    def __init__(self, *, client: Rclone, batch_size: int = 16) -> None:
        self.client = client
        self.batch_size = batch_size

    def run(self, *, chain: ChainConfig, dry_run: bool = False) -> RunResult:
        if not chain.enabled:
            raise KeeperError(f"Chain {chain.name!r} is disabled.")
        steps = chain.resolved_steps()
        if not steps:
            raise KeeperError("Chain requires at least one step with a source and destination.")

        result = RunResult()
        roots = self._validated_roots(steps)

        with ExitStack() as locks:
            if not dry_run:
                registry = RunLocks.for_user()
                for root in sorted(roots):
                    locks.enter_context(registry.destination(root=root, shared=True))
                locks.enter_context(registry.chain(name=chain.name, steps=steps))

            runs = []
            previous: tuple[Layout, ...] = ()
            for number, step in enumerate(steps, start=1):
                logger.info(
                    "Step %d/%d: %s to %s", number, len(steps), step.kind, step.destination.path
                )
                run = self._execute(step=step, previous=previous, result=result, dry_run=dry_run)
                runs.append(run)
                previous = step.outputs

            self._clean_steps(runs=runs, result=result, dry_run=dry_run)
        return result

    def _execute(
        self, *, step: StepConfig, previous: tuple[Layout, ...], result: RunResult, dry_run: bool
    ) -> ExecutedStep:
        source: str | tuple[Layout, ...]
        if isinstance(step.source, Layout):
            source = (step.source,)
        elif step.source == "previous":
            source = previous
        else:
            source = step.source

        step_client = self.client
        if step.requests_per_second is not None:
            step_client = self.client.with_request_limit(step.requests_per_second)
        run = ExecutedStep(step=step, source=source, client=step_client)
        if isinstance(source, str):
            run.remote_files = step_client.list_files(source=source, recursive=step.recursive)
            run_remote(
                step=step,
                client=step_client,
                source=source,
                result=result,
                batch_size=self.batch_size,
                dry_run=dry_run,
                listing=run.remote_files,
            )
        else:
            local_processor = LocalStepProcessor(step=step)
            copies = local_processor.run(sources=source, dry_run=dry_run)
            run.local_copies = copies.copies
            result.record_local(kind=step.kind, copies=copies)
        return run

    def _clean_steps(self, *, runs: list[ExecutedStep], result: RunResult, dry_run: bool) -> None:
        preceding: list[ExecutedStep] = []
        for run in runs:
            if run.step.delete_source:
                before = result.failed
                upstream = library.upstream_index(
                    [earlier.snapshot(dry_run=dry_run) for earlier in preceding]
                )
                if isinstance(run.source, str):
                    run_remote(
                        step=run.step,
                        client=run.client,
                        source=run.source,
                        result=result,
                        batch_size=self.batch_size,
                        dry_run=dry_run,
                        listing=run.snapshot(dry_run=dry_run),
                        upstream=upstream,
                    )
                elif run.local_copies:
                    local_cleanup = LocalCleanup(client=run.client, upstream=upstream)
                    deleted, planned, failed = local_cleanup.run(
                        copies=run.local_copies, dry_run=dry_run
                    )
                    result.raw_deleted += deleted
                    result.raw_delete_planned += planned
                    result.failed += failed
                if result.failed > before:
                    break
            preceding.append(run)

    @staticmethod
    def _validated_roots(steps: tuple[StepConfig, ...]) -> set[Path]:
        roots = {layout.root for step in steps for layout in step.outputs}
        roots.update(
            step.source.root
            for step in steps
            if step.delete_source and isinstance(step.source, Layout)
        )
        for root in roots:
            if not root.is_dir():
                raise KeeperError(f"Destination root must already exist: {root}")
            LocalStorage.check_path(root=Path(root.anchor), path=root)
        return roots
