import hashlib
import shutil
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest

from photo_keeper.chain.runner import ChainRunner
from photo_keeper.config.chain_config import ChainConfig
from photo_keeper.config.config_error import ConfigError
from photo_keeper.config.config_loader import ConfigLoader
from photo_keeper.config.step_config import StepConfig
from photo_keeper.layout import Layout
from photo_keeper.remote.rclone import Rclone
from tests.fake_rclone import FakeRclone

BOUNDS = "modified_from = 2025-05-01T00:00:00+03:00, modified_before = 2025-07-01T00:00:00+03:00"
REMOTE = 'from = { rclone = "cloud:Camera Uploads" }'


def configure(
    root: Path, *, source: str = REMOTE, bounds: str = BOUNDS, delete: bool = False
) -> ChainConfig:
    path = root / "config.toml"
    path.write_text(
        '[[chains]]\nname = "window"\nenabled = true\n'
        '[[chains.steps]]\ntype = "copy"\n'
        f'{source}\nto = "{root}/{{year}}/raw"\ndate_source = "modified"\n'
        f"delete_source = {str(delete).lower()}\nwindow = {{ {bounds} }}\n",
    )
    return ConfigLoader.load(path).chains[0]


@pytest.mark.parametrize(
    ("bounds", "reason"),
    [
        ("modified_from = 2025-05-01T00:00:00Z", "requires"),
        (BOUNDS + ", extra = true", "requires"),
        (BOUNDS.replace("2025-05-01T00:00:00+03:00", "2025-05-01"), "UTC offsets"),
        (BOUNDS.replace("2025-05-01T00:00:00+03:00", "2025-05-01T00:00:00"), "UTC offsets"),
        (BOUNDS.replace("2025-05-01T00:00:00+03:00", '"2025-05-01T00:00:00+03:00"'), "UTC offsets"),
        (BOUNDS.replace("2025-07-01T00:00:00+03:00", "2025-04-30T21:00:00Z"), "precede"),
        (BOUNDS.replace("2025-07-01T00:00:00+03:00", "2025-04-30T20:59:59Z"), "precede"),
    ],
)
def test_window_requires_ordered_offset_datetimes(tmp_path: Path, bounds: str, reason: str) -> None:
    with pytest.raises(ConfigError, match=reason):
        configure(tmp_path, bounds=bounds)


def test_window_rejects_local_sources(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match=r"requires a copy step with from\.rclone"):
        configure(tmp_path, source=f'from = {{ local = "{tmp_path}/input" }}')


def test_preview_and_copy_agree_on_window_and_repeats_skip_verified_files(
    tmp_path: Path, remote: FakeRclone, caplog: pytest.LogCaptureFixture
) -> None:
    chain = configure(tmp_path)
    stamps = {
        "too-early.jpg": "2025-04-30T20:59:59Z",
        "start.jpg": "2025-04-30T21:00:00Z",
        "naive-start.jpg": "2025-04-30T21:00:00",
        "sub/end-minus-one.jpg": "2025-06-30T23:59:59+03:00",
        "end.jpg": "2025-07-01T00:00:00+03:00",
        "unknown.jpg": None,
    }
    for name, stamp in stamps.items():
        remote.add(path=name, modified=datetime.fromisoformat(stamp) if stamp else None)
    with caplog.at_level("INFO"):
        preview = ChainRunner(client=remote).run(chain=chain, dry_run=True)
    assert preview.planned == 3
    assert "3 eligible, 2 outside, 1 without a modification time" in caplog.text
    assert not remote.downloads
    assert not (tmp_path / "2025").exists()

    run = ChainRunner(client=remote).run(chain=chain)
    assert run.copied == 3
    assert not run.failed
    assert {path for _, path in remote.downloads} == {
        Path("start.jpg"),
        Path("naive-start.jpg"),
        Path("sub/end-minus-one.jpg"),
    }
    repeat = ChainRunner(client=remote).run(chain=chain)
    assert repeat.unchanged == 3
    assert repeat.copied == 0
    assert len(remote.downloads) == 3


def test_source_cleanup_leaves_even_verified_files_outside_window(
    tmp_path: Path, remote: FakeRclone
) -> None:
    chain = configure(tmp_path, delete=True)
    content = b"already backed up"
    for name, stamp in [
        ("eligible.jpg", "2025-06-01T00:00:00+03:00"),
        ("excluded.jpg", "2025-07-01T00:00:00+03:00"),
    ]:
        remote.add(path=name, data=content, modified=datetime.fromisoformat(stamp))
        path = tmp_path / "2025/raw" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    assert ChainRunner(client=remote).run(chain=chain, dry_run=True).source_delete_planned == 1
    assert not remote.removed
    assert ChainRunner(client=remote).run(chain=chain).source_deleted == 1
    assert remote.removed == [Path("eligible.jpg")]


def test_filtered_remote_still_protects_earlier_source_during_later_cleanup(
    tmp_path: Path, remote: FakeRclone
) -> None:
    chain = configure(tmp_path)
    content = b"file from an earlier import"
    remote.add(
        path="excluded.jpg",
        data=content,
        modified=datetime.fromisoformat("2025-07-01T00:00:00+03:00"),
    )
    raw = tmp_path / "2025/raw/excluded.jpg"
    raw.parent.mkdir(parents=True)
    raw.write_bytes(content)
    sort = StepConfig(
        kind="sort",
        source="previous",
        destination=Layout(tmp_path / "archive"),
        date_source="modified",
        delete_source=True,
    )
    result = ChainRunner(client=remote).run(chain=replace(chain, steps=(*chain.steps, sort)))
    assert result.sorted == 1
    assert result.raw_deleted == 0
    assert raw.read_bytes() == content
    assert (tmp_path / "archive/excluded.jpg").read_bytes() == content


def test_mailru_hash_mismatch_prevents_publication(tmp_path: Path, remote: FakeRclone) -> None:
    chain = configure(tmp_path)
    remote.add(
        path="bad.jpg",
        data=b"stray",
        checksum=("mailru", b"other".ljust(20, b"\0").hex()),
        modified=datetime.fromisoformat("2025-06-01T00:00:00+03:00"),
    )
    result = ChainRunner(client=remote).run(chain=chain)
    assert result.failed == 1
    assert result.copied == 0
    assert not (tmp_path / "2025/raw/bad.jpg").exists()


@pytest.mark.skipif(not shutil.which("rclone"), reason="Requires rclone")
def test_installed_rclone_computes_mailru_hashes(tmp_path: Path) -> None:
    path = tmp_path / "filename with spaces.HEIC"
    for content in (b"", b"small", b"12345678901234567890", b"photo bytes" * 12):
        path.write_bytes(content)
        expected = (
            content.ljust(20, b"\0").hex()
            if len(content) <= 20
            else hashlib.sha1(
                b"mrCloud" + content + str(len(content)).encode(), usedforsecurity=False
            ).hexdigest()
        )
        assert Rclone(config_file=Path("/dev/null")).hashsum(kind="mailru", path=path) == expected
