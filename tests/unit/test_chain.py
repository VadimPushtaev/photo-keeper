import hashlib
from dataclasses import replace
from pathlib import Path

import pytest

from photo_keeper.bindings.library import library
from photo_keeper.chain.executed_step import ExecutedStep
from photo_keeper.chain.run_result import RunResult
from photo_keeper.chain.runner import ChainRunner
from photo_keeper.chain.upstream_files import UpstreamFiles
from photo_keeper.config.chain_config import ChainConfig
from photo_keeper.config.step_config import StepConfig
from photo_keeper.layout import Layout
from photo_keeper.local.sort_result import SortResult
from photo_keeper.storage.local_storage import LocalStorage
from tests.fake_rclone import FakeRclone
from tests.listing_helpers import listing, presence


def test_resolved_steps__expands_monthly_chain(tmp_path: Path) -> None:
    chain = ChainConfig(
        name="phone", source="cloud:inbox", destination=tmp_path, sort_by_month=True
    )
    copy, organize = chain.resolved_steps()
    assert (copy.kind, copy.source, copy.destination.path) == (
        "copy",
        "cloud:inbox",
        tmp_path / "{year}/__raw__",
    )
    assert (organize.kind, organize.source, organize.destination.path) == (
        "organize",
        "previous",
        tmp_path / "{year}/{month}",
    )


def test_snapshot__preview_uses_saved_listing_and_cleanup_refreshes_it(
    remote: FakeRclone, copy_step: StepConfig
) -> None:
    assert isinstance(copy_step.source, str)
    saved = remote.add(path="first.jpg")
    run = ExecutedStep(
        step=copy_step, source=copy_step.source, client=remote, remote_files=listing(saved)
    )
    added = remote.add(path="second.jpg")
    assert run.snapshot(dry_run=True) is run.remote_files
    assert remote.list_calls == []
    fresh = library.upstream_index([run.snapshot(dry_run=False)])
    for member in (saved, added):
        assert library.upstream_match(fresh, member.path.as_posix().encode().hex(), "0", []) == (
            True,
            None,
        )
    assert remote.list_calls == [(copy_step.source, copy_step.recursive)]


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("copy", RunResult(copied=2, unchanged=3, planned=4, failed=6)),
        ("organize", RunResult(sorted=2, sort_unchanged=3, sort_planned=4, failed=6)),
    ],
)
def test_record_local__accumulates_step_counters(kind: str, expected: RunResult) -> None:
    result = RunResult(failed=1)
    result.record_local(
        kind=kind, copies=SortResult(copies=[], sorted=2, unchanged=3, planned=4, failed=5)
    )
    assert result == expected


class TestUpstreamFiles:
    def test_init(self, remote: FakeRclone) -> None:
        first = remote.add(path="Trip/STRAẞE.jpg", size=5)
        second = remote.add(path="other.jpg", size=5)
        unknown = remote.add(path="unknown.jpg", size=-1)
        upstream = UpstreamFiles(entries=presence(first, second, unknown), storage=LocalStorage())
        assert upstream.contains(
            path=Path("unused"), relative=Path("trip/strasse.jpg"), size=0, checksum=("md5", "x")
        )
        assert upstream.contains(
            path=Path("unused"), relative=Path("new"), size=0, checksum=("md5", "x")
        )

    @pytest.mark.parametrize(("data", "expected"), [(b"abc", True), (b"xyz", False)])
    def test_contains__compares_content_across_hash_algorithms(
        self, *, tmp_path: Path, remote: FakeRclone, data: bytes, expected: bool
    ) -> None:
        earlier = remote.add(
            path="earlier.jpg",
            size=3,
            checksum=("sha1", hashlib.sha1(data, usedforsecurity=False).hexdigest()),
        )
        local = tmp_path / "renamed.jpg"
        local.write_bytes(b"abc")
        upstream = UpstreamFiles(entries=presence(earlier), storage=LocalStorage())
        assert (
            upstream.contains(
                path=local,
                relative=Path("renamed.jpg"),
                size=3,
                checksum=("sha256", hashlib.sha256(b"abc").hexdigest()),
            )
            is expected
        )


class TestChainRunner:
    def test__execute__uses_previous_local_output_in_preview(
        self, tmp_path: Path, copy_step: StepConfig, remote: FakeRclone
    ) -> None:
        source = Layout(tmp_path / "input")
        source.path.mkdir()
        (source.path / "a.jpg").write_bytes(b"photo")
        target = Layout(tmp_path / "out")
        step = replace(copy_step, kind="organize", source="previous", destination=target)
        result = RunResult()
        run = ChainRunner(client=remote)._execute(
            step=step, previous=(source,), result=result, dry_run=True
        )
        assert run.source == (source,)
        assert run.local_copies == []
        assert result == RunResult(sort_planned=1)
        assert not target.path.exists()

    @pytest.mark.parametrize("still_upstream", [True, False])
    def test__clean_steps__protects_files_present_in_earlier_inputs(
        self, *, tmp_path: Path, remote: FakeRclone, copy_step: StepConfig, still_upstream: bool
    ) -> None:
        assert isinstance(copy_step.source, str)
        entry = remote.add(path="photo.jpg", data=b"new")
        path = tmp_path / "2025/raw/photo.jpg"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"new")
        earlier_step = replace(
            copy_step, source="cloud:earlier", destination=Layout(tmp_path / "other")
        )
        assert isinstance(earlier_step.source, str)
        earlier = ExecutedStep(
            step=earlier_step,
            source=earlier_step.source,
            client=remote,
            remote_files=listing(entry) if still_upstream else listing(),
        )
        current = ExecutedStep(
            step=replace(copy_step, delete_source=True),
            source=copy_step.source,
            client=remote,
            remote_files=listing(entry),
        )
        result = RunResult()
        ChainRunner(client=remote)._clean_steps(
            runs=[earlier, current], result=result, dry_run=True
        )
        assert result == RunResult(source_delete_planned=0 if still_upstream else 1)
        assert remote.removed == []

    @pytest.mark.parametrize("delete_source", [True, False])
    def test__validated_roots__locks_local_input_only_for_deletion(
        self, *, tmp_path: Path, copy_step: StepConfig, delete_source: bool
    ) -> None:
        source, target, route = (Layout(tmp_path / name) for name in ("inbox", "archive", "video"))
        for layout in (source, target, route):
            layout.path.mkdir()
        step = replace(
            copy_step,
            kind="organize",
            source=source,
            destination=target,
            routes=(("video", route),),
            delete_source=delete_source,
        )
        expected = {target.root, route.root}
        if delete_source:
            expected.add(source.root)
        assert ChainRunner._validated_roots((step,)) == expected
