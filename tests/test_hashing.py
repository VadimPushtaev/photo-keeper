from pathlib import Path

import pytest

from photo_keeper.cli import main
from tests.reference_hash import reference_hash
from tests.scripted_rclone import ScriptedRclone

BLOCK_SIZE = 4 * 1024 * 1024


@pytest.mark.parametrize(
    "length", [0, 1, 31, BLOCK_SIZE - 1, BLOCK_SIZE, BLOCK_SIZE + 1, 2 * BLOCK_SIZE + 9]
)
@pytest.mark.parametrize("correct", [True, False])
def test_run__compares_dropbox_content_digest_against_reference(
    *,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    length: int,
    correct: bool,
) -> None:
    data = (b"abcdefgh01234567" * (length // 16 + 1))[:length]
    archive = tmp_path / "out"
    archive.mkdir()
    (archive / "file").write_bytes(data)
    expected = reference_hash(data) if correct else "0" * 64
    transport = ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)
    transport.listing([{"Path": "file", "Size": length, "Hashes": {"dropbox": expected}}])
    config = tmp_path / "config.toml"
    config.write_text(
        '[[chains]]\nname = "digest"\nenabled = true\n[[chains.steps]]\ntype = "copy"\n'
        f'from = {{rclone = "cloud:camera"}}\nto = "{archive}"\n'
    )
    assert main(["--config", str(config), "run", "digest", "--dry-run"]) == 0
    summary = capfd.readouterr().out
    assert f"unchanged={int(correct)}, planned={int(not correct)}" in summary
    assert (archive / "file").read_bytes() == data
