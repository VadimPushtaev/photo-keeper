import errno
import fcntl
import hashlib
import json
import os
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import AbstractContextManager
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from threading import Barrier
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest

from photo_keeper.chain.runner import ChainRunner
from photo_keeper.config.chain_config import ChainConfig
from photo_keeper.config.deletion_config import DeletionConfig
from photo_keeper.config.step_config import StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.layout import Layout
from photo_keeper.locking.run_locks import RunLocks
from photo_keeper.media.media_reader import MediaReader

if TYPE_CHECKING:
    from photo_keeper._lean_runtime.library import Listing
from photo_keeper.storage.local_storage import LocalStorage
from tests.fake_rclone import FakeRclone

from .reference_hash import reference_hash


def archive_root(chain: ChainConfig) -> Path:
    assert chain.destination is not None
    return chain.destination


def target_path(chain: ChainConfig, year: int = 2025, name: str = "photo.jpg") -> Path:
    return archive_root(chain) / str(year) / chain.subdirectory / name


def assert_no_staging(chain: ChainConfig) -> None:
    assert not list(archive_root(chain).glob(".photo-keeper-*"))


def test_capture_year_takes_priority_and_rerun_reads_local_metadata(
    remote: FakeRclone, chain: ChainConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    capture = Mock(return_value=2022)
    monkeypatch.setattr(MediaReader, "capture_year", capture)
    entry = remote.add()
    result = ChainRunner(client=remote).run(chain=chain)
    target = target_path(chain, 2022)
    assert result.copied == 1
    assert target.read_bytes() == b"photo contents"
    assert entry.modified is not None
    assert target.stat().st_mtime == entry.modified.timestamp()
    assert capture.call_args.args[0].name == "photo.jpg"
    assert ChainRunner(client=remote).run(chain=chain).unchanged == 1
    assert capture.call_args.args[0] == target
    assert remote.downloads == [("cloud:Camera Uploads", Path("photo.jpg"))]
    assert_no_staging(chain)


def test_modified_mode_does_not_read_capture_metadata(
    remote: FakeRclone, chain: ChainConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Exercise a listing with a naive remote timestamp.
    remote.add(modified=datetime(2025, 1, 1, tzinfo=None))  # noqa: DTZ001
    capture = Mock(side_effect=AssertionError("unexpected metadata read"))
    monkeypatch.setattr(MediaReader, "capture_year", capture)
    chain = replace(chain, date_source="modified", recursive=False)
    assert ChainRunner(client=remote).run(chain=chain).copied == 1
    assert ChainRunner(client=remote).run(chain=chain).unchanged == 1
    assert target_path(chain).is_file()
    assert remote.list_calls == [("cloud:Camera Uploads", False)] * 2


def test_missing_date_does_not_write_into_a_guessed_year(
    remote: FakeRclone, chain: ChainConfig
) -> None:
    remote.add(modified=None)
    assert ChainRunner(client=remote).run(chain=chain).failed == 1
    assert not list(archive_root(chain).glob("[0-9]*"))
    assert_no_staging(chain)
    assert (
        ChainRunner(client=remote)
        .run(chain=replace(chain, date_source="modified"), dry_run=True)
        .failed
        == 1
    )


def test_capture_date_can_be_used_without_modification_date(
    remote: FakeRclone, chain: ChainConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    remote.add(modified=None)
    monkeypatch.setattr(MediaReader, "capture_year", lambda _path: 2024)
    assert ChainRunner(client=remote).run(chain=chain).copied == 1
    assert target_path(chain, 2024).is_file()


@pytest.mark.parametrize("kind", ["sha256", "sha1", "md5", "dropbox", "quickxor", None])
def test_hashes_across_backends_and_hashless_comparison(
    remote: FakeRclone, chain: ChainConfig, kind: str | None
) -> None:
    data = b"photo contents"
    if kind is None:
        checksum = None
    elif kind == "dropbox":
        checksum = (kind, reference_hash(data))
    elif kind == "quickxor":
        checksum = (kind, "1" * 40)
    else:
        checksum = (kind, hashlib.new(kind, data).hexdigest())
    remote.add(checksum=checksum)
    assert ChainRunner(client=remote).run(chain=chain).copied == 1
    assert ChainRunner(client=remote).run(chain=chain).unchanged == 1
    assert len(remote.downloads) == (2 if kind is None else 1)


def test_unknown_size_can_be_copied_and_compared(remote: FakeRclone, chain: ChainConfig) -> None:
    remote.add(size=-1)
    assert ChainRunner(client=remote).run(chain=chain).copied == 1
    assert ChainRunner(client=remote).run(chain=chain).unchanged == 1


def test_same_size_different_content_preserves_old_file_and_is_repeatable(
    remote: FakeRclone, chain: ChainConfig
) -> None:
    entry = remote.add()
    original = target_path(chain)
    original.parent.mkdir(parents=True)
    old_bytes = b"x" * entry.size
    original.write_bytes(old_bytes)
    assert ChainRunner(client=remote).run(chain=chain).copied == 1
    assert entry.checksum is not None
    alternate = original.with_name(f"photo--{entry.checksum[1]}.jpg")
    assert alternate.read_bytes() == b"photo contents"
    assert original.read_bytes() == old_bytes
    assert ChainRunner(client=remote).run(chain=chain).unchanged == 1
    original.unlink()
    assert ChainRunner(client=remote).run(chain=chain).unchanged == 1
    assert len(remote.downloads) == 1


def test_conflicting_alternate_is_preserved(remote: FakeRclone, chain: ChainConfig) -> None:
    entry = remote.add()
    original = target_path(chain)
    original.parent.mkdir(parents=True)
    original.write_bytes(b"old")
    assert entry.checksum is not None
    alternate = original.with_name(f"photo--{entry.checksum[1]}.jpg")
    alternate.write_bytes(b"conflict")
    assert ChainRunner(client=remote).run(chain=chain).failed == 1
    assert alternate.read_bytes() == b"conflict"
    assert_no_staging(chain)


def test_rechecks_local_file_after_metadata_places_it_in_another_year(
    remote: FakeRclone, chain: ChainConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    remote.add()
    original = target_path(chain)
    original.parent.mkdir(parents=True)
    original.write_bytes(b"photo contents")
    monkeypatch.setattr(MediaReader, "capture_year", lambda _path: 2023)
    assert ChainRunner(client=remote).run(chain=chain).copied == 1
    assert target_path(chain, 2023).exists()
    assert original.exists()


def test_unicode_and_source_subfolders(remote: FakeRclone, chain: ChainConfig) -> None:
    chain = replace(chain, subdirectory="Камера/__raw__")
    remote.add(path="Поездка/снимок.jpg")
    remote.add(path="Дом/снимок.jpg", data=b"other")
    assert ChainRunner(client=remote).run(chain=chain).copied == 2
    assert target_path(chain, name="Поездка/снимок.jpg").read_bytes() == b"photo contents"
    assert target_path(chain, name="Дом/снимок.jpg").read_bytes() == b"other"


@pytest.mark.parametrize(
    "name", ["video.MOV", "image.HEIC", "image.RAW", "notes.xmp", ".hidden", "-option"]
)
def test_raw_copy_accepts_all_file_types(remote: FakeRclone, chain: ChainConfig, name: str) -> None:
    remote.add(path=name, data=b"")
    assert ChainRunner(client=remote).run(chain=chain).copied == 1
    assert target_path(chain, name=name).read_bytes() == b""


@pytest.mark.parametrize("date_source", ["capture", "modified"])
def test_dry_run_does_not_download_or_write(
    remote: FakeRclone, chain: ChainConfig, date_source: str, caplog: pytest.LogCaptureFixture
) -> None:
    remote.add()
    chain = replace(chain, date_source=date_source)
    with caplog.at_level("INFO"):
        assert ChainRunner(client=remote).run(chain=chain, dry_run=True).planned == 1
    assert not list(archive_root(chain).iterdir())
    assert remote.downloads == []
    assert (
        "capture year" if date_source == "capture" else str(target_path(chain).parent)
    ) in caplog.text


def test_dry_run_verifies_existing_file(remote: FakeRclone, chain: ChainConfig) -> None:
    remote.add()
    ChainRunner(client=remote).run(chain=chain)
    assert ChainRunner(client=remote).run(chain=chain, dry_run=True).unchanged == 1
    assert len(remote.downloads) == 1


@pytest.mark.parametrize(
    "payload", [b"short", b"x" * 14, OSError("disk full"), KeeperError("network failed")]
)
def test_bad_download_is_cleaned_up_and_other_files_still_copy(
    remote: FakeRclone, chain: ChainConfig, payload: bytes | BaseException
) -> None:
    bad = remote.add(path="bad.jpg")
    remote.payloads[bad.path] = payload
    remote.add(path="good.jpg")
    result = ChainRunner(client=remote).run(chain=chain)
    assert (result.failed, result.copied) == (1, 1)
    assert not target_path(chain, name="bad.jpg").exists()
    assert target_path(chain, name="good.jpg").exists()
    assert_no_staging(chain)
    remote.payloads[bad.path] = b"photo contents"
    assert ChainRunner(client=remote).run(chain=chain).copied == 1


def test_success_without_a_downloaded_file_is_an_error(
    remote: FakeRclone, chain: ChainConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    remote.add()
    monkeypatch.setattr(remote, "download_batch", Mock())
    assert ChainRunner(client=remote).run(chain=chain).failed == 1
    assert not target_path(chain).exists()


def test_interruption_cleans_up_and_releases_lock(remote: FakeRclone, chain: ChainConfig) -> None:
    entry = remote.add()
    remote.payloads[entry.path] = KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        ChainRunner(client=remote).run(chain=chain)
    assert_no_staging(chain)
    with RunLocks.destination(root=archive_root(chain)):
        pass


@pytest.mark.parametrize("same_content", [True, False])
def test_remote_publish_verifies_a_concurrently_created_file(
    *, remote: FakeRclone, chain: ChainConfig, monkeypatch: pytest.MonkeyPatch, same_content: bool
) -> None:
    data = b"photo contents"
    competing = data if same_content else b"other contents"
    entry = remote.add(data=data)
    target = target_path(chain)
    real_link = os.link

    def competing_link(source: Path, destination: Path) -> None:
        if destination == target:
            target.write_bytes(competing)
        real_link(source, destination)

    monkeypatch.setattr(os, "link", competing_link)
    result = ChainRunner(client=remote).run(chain=chain)
    assert (result.copied, result.unchanged, result.failed) == (
        int(not same_content),
        int(same_content),
        0,
    )
    assert target.read_bytes() == competing
    if not same_content:
        assert entry.checksum is not None
        digest = entry.checksum[1]
        assert target.with_name(f"photo--{digest}.jpg").read_bytes() == data
    assert_no_staging(chain)


def test_fsync_failure_does_not_publish(
    remote: FakeRclone, chain: ChainConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    remote.add()
    monkeypatch.setattr(os, "fsync", Mock(side_effect=OSError("disk error")))
    assert ChainRunner(client=remote).run(chain=chain).failed == 1
    assert not target_path(chain).exists()
    assert_no_staging(chain)


@pytest.mark.parametrize(
    "component", ["2025", "2025/phone", "2025/phone/__raw__", "2025/phone/__raw__/photo.jpg"]
)
def test_symlinks_in_destination_are_rejected(
    remote: FakeRclone, chain: ChainConfig, tmp_path: Path, component: str
) -> None:
    remote.add()
    outside = tmp_path / "outside"
    outside.mkdir()
    link = archive_root(chain) / component
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(outside)
    assert ChainRunner(client=remote).run(chain=chain).failed == 1
    assert list(outside.iterdir()) == []
    assert link.is_symlink()


def test_unrelated_blocked_year_does_not_prevent_a_valid_copy(
    remote: FakeRclone, chain: ChainConfig
) -> None:
    remote.add()
    (archive_root(chain) / "1999").mkdir()
    (archive_root(chain) / "1999" / "phone").write_bytes(b"not a directory")
    assert ChainRunner(client=remote).run(chain=chain).copied == 1


def test_destination_root_must_exist(
    remote: FakeRclone, chain: ChainConfig, tmp_path: Path
) -> None:
    path = tmp_path / "missing-mount" / "photos"
    with pytest.raises(KeeperError, match="must already exist"):
        ChainRunner(client=remote).run(chain=replace(chain, destination=path))
    assert not path.parent.exists()
    assert not remote.list_calls


@pytest.mark.parametrize(
    "invalidate",
    [
        pytest.param(lambda chain: replace(chain, enabled=False), id="disabled"),
        pytest.param(lambda chain: replace(chain, source=None), id="missing-source"),
        pytest.param(lambda chain: replace(chain, destination=None), id="missing-destination"),
    ],
)
def test_invalid_chain_never_lists_remote_files(
    remote: FakeRclone, chain: ChainConfig, invalidate: Callable[[ChainConfig], ChainConfig]
) -> None:
    with pytest.raises(KeeperError):
        ChainRunner(client=remote).run(chain=invalidate(chain))
    assert not remote.list_calls


def test_concurrent_runs_are_rejected_before_listing(
    remote: FakeRclone, chain: ChainConfig
) -> None:
    with (
        RunLocks.destination(root=archive_root(chain)),
        pytest.raises(KeeperError, match="Another copy run"),
    ):
        ChainRunner(client=remote).run(chain=chain)
    assert not remote.list_calls
    assert ChainRunner(client=remote).run(chain=chain).failed == 0


def test_disjoint_chains_can_copy_at_the_same_time(
    remote: FakeRclone, chain: ChainConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    dropbox = replace(chain, name="dropbox", sort_by_month=True, date_source="modified")
    mailru = replace(
        chain, name="mailru", source="mailru:Camera Uploads", subdirectory="phone/__raw_mailru__"
    )
    remote.add(path="dropbox.jpg")
    mailru_remote = type(remote)()
    mailru_remote.add(path="mailru.jpg")
    original_list = remote.list_files

    def list_while_mailru_runs(*, source: str, recursive: bool) -> "Listing":
        assert ChainRunner(client=mailru_remote).run(chain=mailru).copied == 1
        return original_list(source=source, recursive=recursive)

    monkeypatch.setattr(remote, "list_files", list_while_mailru_runs)
    result = ChainRunner(client=remote).run(chain=dropbox)
    assert (result.copied, result.sorted, result.failed) == (1, 1, 0)
    assert target_path(dropbox, name="dropbox.jpg").is_file()
    assert target_path(mailru, name="mailru.jpg").is_file()


@pytest.mark.parametrize("same_content", [True, False])
def test_chains_can_organize_the_same_filename_concurrently(
    *, remote: FakeRclone, chain: ChainConfig, monkeypatch: pytest.MonkeyPatch, same_content: bool
) -> None:
    dropbox = replace(
        chain,
        name="dropbox",
        sort_by_month=True,
        date_source="modified",
        delete=DeletionConfig(source=True, raw=True),
    )
    mailru = replace(
        dropbox,
        name="mailru",
        source="mailru:Camera Uploads",
        subdirectory="phone/__raw_mailru__",
    )
    first = b"photo contents"
    second = first if same_content else b"other contents"
    remote.add(path="photo.heic", data=first)
    mailru_remote = type(remote)()
    mailru_remote.add(path="photo.heic", data=second)
    shared = archive_root(chain) / "2025/phone/06/photo.heic"
    ready = Barrier(2)
    real_link = os.link

    def simultaneous_link(source: Path, destination: Path) -> None:
        if destination == shared:
            ready.wait(timeout=5)
        real_link(source, destination)

    monkeypatch.setattr(os, "link", simultaneous_link)
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [
            pool.submit(ChainRunner(client=client).run, chain=config)
            for client, config in ((remote, dropbox), (mailru_remote, mailru))
        ]
        results = [job.result(timeout=10) for job in jobs]

    assert all(result.failed == 0 and result.raw_deleted == 1 for result in results)
    assert sum(result.sorted for result in results) == (1 if same_content else 2)
    assert sum(result.sort_unchanged for result in results) == int(same_content)
    files = list(shared.parent.glob("*.heic"))
    assert len(files) == (1 if same_content else 2)
    assert {file.read_bytes() for file in files} == {first, second}
    if not same_content:
        alternate = next(file for file in files if file != shared)
        assert alternate.name == f"photo--{hashlib.sha256(alternate.read_bytes()).hexdigest()}.heic"


def test_same_chain_is_rejected_and_dry_run_is_allowed(
    remote: FakeRclone, chain: ChainConfig
) -> None:
    remote.add()
    with RunLocks.for_user().chain(name=chain.name, steps=chain.resolved_steps()):
        with pytest.raises(KeeperError, match="already running"):
            ChainRunner(client=remote).run(chain=chain)
        assert not remote.list_calls
        assert ChainRunner(client=remote).run(chain=chain, dry_run=True).planned == 1
    assert ChainRunner(client=remote).run(chain=chain).copied == 1


@pytest.mark.parametrize("extra_slash", [False, True])
def test_deleting_a_folder_inside_an_active_output_is_rejected(
    *, remote: FakeRclone, chain: ChainConfig, extra_slash: bool
) -> None:
    nested = archive_root(chain) / "2025" / chain.subdirectory
    nested.mkdir(parents=True)
    if extra_slash:
        nested = Path(f"/{nested}")
    other = replace(
        chain,
        name="fixed",
        steps=(
            StepConfig(
                kind="copy",
                source=Layout(nested / "subfolder"),
                destination=Layout(archive_root(chain) / "fixed"),
                delete_source=True,
            ),
        ),
    )
    with (
        RunLocks.for_user().chain(name=chain.name, steps=chain.resolved_steps()),
        pytest.raises(KeeperError, match="using an overlapping path"),
    ):
        ChainRunner(client=remote).run(chain=other)
    assert not remote.list_calls


def test_previous_output_cannot_be_published_to_during_another_chains_cleanup(
    remote: FakeRclone, chain: ChainConfig
) -> None:
    cleaning = replace(chain, sort_by_month=True, delete=DeletionConfig(raw=True))
    writer = replace(chain, name="writer", source="other:inbox")
    with (
        RunLocks.for_user().chain(name=cleaning.name, steps=cleaning.resolved_steps()),
        pytest.raises(KeeperError, match="using an overlapping path"),
    ):
        ChainRunner(client=remote).run(chain=writer)
    assert not remote.list_calls


def test_active_legacy_writes_still_require_exclusive_access(
    remote: FakeRclone, chain: ChainConfig
) -> None:
    directory = RunLocks.for_user().directory
    directory.mkdir(parents=True)
    earlier = directory / ".photo-keeper-run-legacy"
    output = chain.resolved_steps()[0].destination.path
    with earlier.open("w", encoding="utf-8") as record:
        fcntl.flock(record, fcntl.LOCK_EX)
        json.dump(["legacy", [[str(output), True]]], record)
        record.flush()
        with pytest.raises(KeeperError, match="Chain 'legacy' is using an overlapping path"):
            ChainRunner(client=remote).run(chain=chain)
    assert not remote.list_calls


def test_local_input_cannot_be_read_while_another_chain_writes_it(
    remote: FakeRclone, chain: ChainConfig
) -> None:
    output = archive_root(chain) / "review"
    other = replace(
        chain,
        name="local",
        steps=(
            StepConfig(
                kind="copy", source=Layout(target_path(chain).parent), destination=Layout(output)
            ),
        ),
    )
    with (
        RunLocks.for_user().chain(name=chain.name, steps=chain.resolved_steps()),
        pytest.raises(KeeperError, match="using an overlapping path"),
    ):
        ChainRunner(client=remote).run(chain=other)
    assert not output.exists()


@pytest.mark.parametrize(("delete", "conflicts"), [(True, True), (False, False)])
def test_shared_remote_folder_conflicts_only_with_cleanup(
    *, remote: FakeRclone, chain: ChainConfig, delete: bool, conflicts: bool
) -> None:
    other = replace(chain, name="second", subdirectory="second", source="cloud:/Camera Uploads/sub")
    first = replace(chain, delete=DeletionConfig(source=delete))
    with RunLocks.for_user().chain(name=first.name, steps=first.resolved_steps()):
        if conflicts:
            with pytest.raises(KeeperError, match="using an overlapping path"):
                ChainRunner(client=remote).run(chain=other)
            assert not remote.list_calls
        else:
            assert ChainRunner(client=remote).run(chain=other).failed == 0


def test_abandoned_chain_lock_is_reclaimed(remote: FakeRclone, chain: ChainConfig) -> None:
    directory = RunLocks.for_user().directory
    directory.mkdir(parents=True)
    abandoned = directory / ".photo-keeper-run-abandoned"
    abandoned.write_text("incomplete record")
    assert ChainRunner(client=remote).run(chain=chain).failed == 0
    assert not list(directory.glob(".photo-keeper-run-*"))


def test_lock_symlink_is_not_followed(
    remote: FakeRclone, chain: ChainConfig, tmp_path: Path
) -> None:
    outside = tmp_path / "file"
    outside.write_text("unchanged")
    (archive_root(chain) / ".photo-keeper.lock").symlink_to(outside)
    with pytest.raises(OSError, check=lambda error: error.errno == errno.ELOOP):
        ChainRunner(client=remote).run(chain=chain)
    assert outside.read_text() == "unchanged"


def test_listing_failure_releases_lock(
    remote: FakeRclone, chain: ChainConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(remote, "list_files", Mock(side_effect=KeeperError("listing failed")))
    with pytest.raises(KeeperError, match="listing failed"):
        ChainRunner(client=remote).run(chain=chain)
    with RunLocks.destination(root=archive_root(chain)):
        pass


def test_long_unicode_filename_and_collision_are_handled(
    remote: FakeRclone, chain: ChainConfig
) -> None:
    name = "ф" * 118 + ".jpg"
    remote.add(path=name)
    target = target_path(chain, name=name)
    target.parent.mkdir(parents=True)
    target.write_bytes(b"existing contents")
    assert ChainRunner(client=remote).run(chain=chain).copied == 1
    saved = [path for path in target.parent.iterdir() if path != target]
    assert len(saved) == 1
    assert saved[0].suffix == ".jpg"
    assert saved[0].read_bytes() == b"photo contents"
    assert target.read_bytes() == b"existing contents"
    assert ChainRunner(client=remote).run(chain=chain).unchanged == 1
    assert len(remote.downloads) == 1


def test_run__downloads_only_pending_files_in_bounded_batches(
    remote: FakeRclone, chain: ChainConfig
) -> None:
    remote.add(path="existing.jpg")
    target = target_path(chain, name="existing.jpg")
    target.parent.mkdir(parents=True)
    target.write_bytes(b"photo contents")
    new = [remote.add(path=f"file-{i}.jpg").path for i in range(5)]
    result = ChainRunner(client=remote, batch_size=2).run(chain=chain)
    assert (result.copied, result.unchanged, result.failed) == (5, 1, 0)
    assert remote.batches == [tuple(new[:2]), tuple(new[2:4]), tuple(new[4:])]
    assert_no_staging(chain)


def test_dry_run_scans_each_relevant_folder_once(
    remote: FakeRclone, chain: ChainConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("one.jpg", "two.jpg", "three.jpg"):
        remote.add(path=name)
    archive = target_path(chain).parent
    archive.mkdir(parents=True)
    (archive / "one.jpg").write_bytes(b"photo contents")
    real_scandir = os.scandir
    scanned = []

    def scan(path: Path | str | int) -> AbstractContextManager[Iterator[os.DirEntry[str]]]:
        # Layout opens its directory without following symlinks and passes its descriptor.
        scanned.append(os.fstat(path) if isinstance(path, int) else Path(path).stat())
        return real_scandir(path)

    real_stat = LocalStorage.size
    check_size = Mock(side_effect=real_stat)
    monkeypatch.setattr(os, "scandir", scan)
    monkeypatch.setattr(LocalStorage, "size", staticmethod(check_size))
    result = ChainRunner(client=remote).run(chain=chain, dry_run=True)
    assert (result.unchanged, result.planned) == (1, 2)
    assert len(scanned) == 2
    assert os.path.samestat(scanned[0], archive_root(chain).stat())
    assert os.path.samestat(scanned[1], archive.stat())
    check_size.assert_called_once_with(archive / "one.jpg")
    assert not remote.batches


def test_failed_batch_only_publishes_matching_checksums(
    remote: FakeRclone, chain: ChainConfig
) -> None:
    bad = remote.add(path="broken.jpg")
    remote.payloads[bad.path] = KeeperError("transfer failed")
    remote.add(path="no-checksum.jpg", checksum=None)
    remote.add(path="verified.jpg")
    remote.add(path="next-batch.jpg", checksum=None)
    result = ChainRunner(client=remote, batch_size=3).run(chain=chain)
    assert (result.copied, result.failed) == (2, 2)
    assert not target_path(chain, name="broken.jpg").exists()
    assert not target_path(chain, name="no-checksum.jpg").exists()
    assert target_path(chain, name="verified.jpg").is_file()
    assert target_path(chain, name="next-batch.jpg").is_file()
    assert_no_staging(chain)


def test_interrupt_keeps_published_batches(remote: FakeRclone, chain: ChainConfig) -> None:
    remote.add(path="first.jpg")
    second = remote.add(path="second.jpg")
    remote.payloads[second.path] = KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        ChainRunner(client=remote, batch_size=1).run(chain=chain)
    assert target_path(chain, name="first.jpg").is_file()
    assert not target_path(chain, name="second.jpg").exists()
    assert_no_staging(chain)


def test_batch_logs_largest_file_and_actual_sizes(
    remote: FakeRclone, chain: ChainConfig, caplog: pytest.LogCaptureFixture
) -> None:
    remote.add(path="photo.jpg", data=b"x" * 1024)
    remote.add(path="large-video.mov", data=b"x" * (3 * 1024 * 1024))
    remote.add(path="unknown-video.mov", data=b"x" * 2048, size=-1)
    with caplog.at_level("INFO"):
        assert ChainRunner(client=remote, batch_size=2).run(chain=chain).copied == 3
    assert "Downloading batch 1/2 (2 files, 3.0 MiB)" in caplog.text
    assert "Largest listed file is large-video.mov (3.0 MiB)" in caplog.text
    assert "Downloading batch 2/2 (1 file, size unknown)" in caplog.text
    assert "Copied photo.jpg (1.0 KiB)" in caplog.text
    assert "Copied unknown-video.mov (2.0 KiB)" in caplog.text


def test_preview_shows_reported_file_sizes_without_downloading(
    remote: FakeRclone, chain: ChainConfig, caplog: pytest.LogCaptureFixture
) -> None:
    remote.add(path="large-video.mov", size=2 * 1024**3)
    remote.add(path="unknown.mov", size=-1)
    with caplog.at_level("INFO"):
        assert ChainRunner(client=remote).run(chain=chain, dry_run=True).planned == 2
    assert "Would download large-video.mov (2.0 GiB)" in caplog.text
    assert "Would download unknown.mov (unknown size)" in caplog.text
    assert remote.downloads == []
