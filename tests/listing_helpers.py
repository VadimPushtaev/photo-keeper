from typing import TYPE_CHECKING
from unittest.mock import Mock

from photo_keeper.bindings.conversions import path
from photo_keeper.bindings.library import library
from photo_keeper.bindings.listings import listing_row, snapshot
from photo_keeper.config.step_config import StepConfig
from tests.listed_file import RemoteFile

if TYPE_CHECKING:
    from photo_keeper._lean_runtime.library import Listing, Presence


def listing(*rows: RemoteFile) -> "Listing":
    return snapshot(
        listing_row(path=r.path, size=r.size, modified=r.modified, checksum=r.checksum)
        for r in rows
    )


def presence(*rows: RemoteFile) -> "Presence":
    return library.upstream_index([listing(*rows)])


def preview(step: StepConfig, rows: list[RemoteFile]) -> list[bytes]:
    return preview_listing(step, listing(*rows))


def preview_listing(step: StepConfig, rows: "Listing") -> list[bytes]:
    host = Mock(directories=[], path=path)
    host.choose.return_value = (None, False)
    error = library.remote_copy(step.remote_plan(batch_size=16), rows, True)(host)  # noqa: FBT003 -- native positional ABI.
    if error is not None:
        raise error
    return [call.args[0] for call in host.preview_copy.call_args_list]


def contains(
    index: "Presence", name: str, size: str, checksum: tuple[str, str] = ("sha256", "")
) -> bool:
    digest = Mock(side_effect=AssertionError("Unexpected local hash request"))
    answer = library.upstream_contains(index, name, size, *checksum)(digest)
    if isinstance(answer, BaseException):
        raise answer
    return answer
