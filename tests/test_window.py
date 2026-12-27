import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.config_command import command, counts, listed, rejected
from tests.scripted_rclone import ScriptedRclone

BOUNDS = "modified_from = 2025-05-01T00:00:00+03:00, modified_before = 2025-07-01T00:00:00+03:00"
REMOTE = 'from = { rclone = "cloud:Camera Uploads" }'


def configure(
    root: Path, *, source: str = REMOTE, bounds: str = BOUNDS, delete: bool = False
) -> Path:
    path = root / "config.toml"
    path.write_text(
        '[[chains]]\nname = "window"\nenabled = true\n'
        '[[chains.steps]]\ntype = "copy"\n'
        f'{source}\nto = "{root}/{{year}}/raw"\ndate_source = "modified"\n'
        f"delete_source = {str(delete).lower()}\nwindow = {{ {bounds} }}\n",
    )
    return path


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
    rejected(configure(tmp_path, bounds=bounds), reason)


def test_window_rejects_local_sources(tmp_path: Path) -> None:
    rejected(
        configure(tmp_path, source=f'from = {{ local = "{tmp_path}/input" }}'),
        r"requires a copy step with from\.rclone",
    )


def test_preview_and_copy_agree_on_window_and_repeats_skip_verified_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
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
    transport = ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)
    rows = [listed(name, name, stamp) for name, stamp in stamps.items()]
    transport.listing(rows)
    preview = command(chain, "run", "window", "--dry-run")
    assert counts(preview)["planned"] == 3
    assert "3 eligible, 2 outside, 1 without a modification time" in preview.stderr
    assert len(transport.calls) == 1
    assert not (tmp_path / "2025").exists()

    names = ["start.jpg", "naive-start.jpg", "sub/end-minus-one.jpg"]
    transport.listing(rows)
    transport.queue("copy", writes={name: name for name in names})
    assert counts(command(chain, "run", "window"))["copied"] == 3
    assert transport.calls[-1][1] == "".join(f"{name}\n" for name in names)
    transport.listing(rows)
    result = counts(command(chain, "run", "window"))
    assert (result["unchanged"], result["copied"]) == (3, 0)
    assert len(transport.calls) == 4


def test_source_cleanup_leaves_even_verified_files_outside_window(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)
    chain = configure(tmp_path, delete=True)
    rows = []
    for name, stamp in [
        ("eligible.jpg", "2025-06-01T00:00:00+03:00"),
        ("excluded.jpg", "2025-07-01T00:00:00+03:00"),
    ]:
        rows.append(listed(name, "already backed up", stamp))
        path = tmp_path / "2025/raw" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("already backed up")
    transport.listing(rows)
    assert counts(command(chain, "run", "window", "--dry-run"))["source_delete_planned"] == 1
    assert len(transport.calls) == 1
    transport.listing(rows)
    transport.listing(rows)
    transport.queue("delete")
    assert counts(command(chain, "run", "window"))["source_deleted"] == 1
    assert transport.calls[-1][1] == "eligible.jpg\n"


def test_filtered_remote_still_protects_earlier_source_during_later_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    chain = configure(tmp_path)
    chain.write_text(
        chain.read_text() + '[[chains.steps]]\ntype="sort"\nfrom="previous"\n'
        f'to="{tmp_path}/archive"\ndate_source="modified"\ndelete_source=true\n'
    )
    transport = ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)
    content = "file from an earlier import"
    rows = [listed("excluded.jpg", content, "2025-07-01T00:00:00+03:00")]
    transport.listing(rows)
    transport.listing(rows)
    raw = tmp_path / "2025/raw/excluded.jpg"
    raw.parent.mkdir(parents=True)
    raw.write_text(content)
    result = counts(command(chain, "run", "window"))
    assert result["sorted"] == 1
    assert result["raw_deleted"] == 0
    assert raw.read_text() == content
    assert (tmp_path / "archive/excluded.jpg").read_text() == content


def test_mailru_hash_mismatch_prevents_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    chain = configure(tmp_path)
    transport = ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)
    row = listed("bad.jpg", "stray", "2025-06-01T00:00:00+03:00")
    row["Hashes"] = {"mailru": b"other".ljust(20, b"\0").hex()}
    transport.listing([row])
    transport.queue("copy", writes={"bad.jpg": "stray"})
    transport.queue("hashsum", stdout=b"stray".ljust(20, b"\0").hex() + "  bad.jpg")
    result = counts(command(chain, "run", "window", status=1))
    assert result["failed"] == 1
    assert result["copied"] == 0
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
        result = subprocess.run(  # noqa: S603 -- Known executable and fixture path.
            ["rclone", "--config", "/dev/null", "hashsum", "mailru", "--", str(path)],  # noqa: S607
            check=True,
            text=True,
            capture_output=True,
        )
        assert result.stdout.split()[0] == expected


def test_run__one_microsecond_window_at_the_last_representable_instant(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    start, stop = "9999-12-31T23:59:59.999998", "9999-12-31T23:59:59.999999Z"
    path = configure(tmp_path, bounds=f"modified_from={start}Z, modified_before={stop}")
    transport = ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)
    transport.listing([listed("included.jpg", "one", start), listed("excluded.jpg", "two", stop)])
    result = command(path, "run", "window", "--dry-run")
    assert counts(result)["planned"] == 1
    assert "included.jpg" in result.stderr
    assert "excluded.jpg" not in result.stderr
