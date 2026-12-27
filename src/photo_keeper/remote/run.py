from contextlib import ExitStack
from typing import TYPE_CHECKING

from photo_keeper.bindings.library import library
from photo_keeper.chain.run_result import RunResult
from photo_keeper.config.step_config import StepConfig
from photo_keeper.remote.rclone import Rclone
from photo_keeper.remote.transfer_io import TransferIO

if TYPE_CHECKING:
    from photo_keeper._lean_runtime.library import Listing, Presence


def run_remote(  # noqa: PLR0913
    *,
    step: StepConfig,
    client: Rclone,
    source: str,
    result: RunResult,
    batch_size: int,
    dry_run: bool,
    listing: "Listing",
    upstream: "Presence | None" = None,
) -> None:
    plan = step.remote_plan(batch_size=batch_size)
    with ExitStack() as stack:
        host = TransferIO(client=client, step=step, source=source, result=result, stack=stack)
        operation = (
            library.remote_copy(plan, listing, dry_run)
            if upstream is None
            else library.remote_cleanup(plan, listing, upstream, dry_run)
        )
        error = operation(host)
        if error is not None:
            raise error
