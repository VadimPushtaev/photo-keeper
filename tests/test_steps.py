import json
import shutil
import sys
from pathlib import Path

import pytest

from tests.config_command import command, counts, listed, rejected
from tests.scripted_rclone import ScriptedRclone

CHAIN = '[[chains]]\nname = "example"\nenabled = true\n'
COPY = '[[chains.steps]]\ntype = "copy"\n'
ORGANIZE = '[[chains.steps]]\ntype = "organize"\n'


def configure(root: Path, settings: str) -> Path:
    path = root / "settings.toml"
    path.write_text(CHAIN + settings.replace("ROOT", str(root)), encoding="utf-8")
    return path


def fixture_file(directory: Path, name: str, payload: bytes) -> Path:
    path = directory / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return path


def metadata(transport: ScriptedRclone, tags: dict[str, dict[str, str]]) -> None:
    exe = transport.directory / "exiftool"
    shutil.copyfile(Path(__file__).parent / "tools/exiftool", exe)
    exe.chmod(0o700)
    exe.with_name("tags.json").write_text(json.dumps(tags))


def test_remote_then_local_routes_pics_and_screenshots_at_year_level(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    chain = configure(
        tmp_path,
        COPY
        + 'from = { rclone = "cloud:inbox" }\nto = "ROOT/{year}/Phone/__raw__"\n'
        + ORGANIZE
        + 'from = "previous"\nto = "ROOT/{year}/Phone/{month}"\n'
        '[chains.steps.routes]\nvideo = "video"\npng = "ROOT/{year}/Phone/screenshot"\n'
        'jpeg_without_camera = "ROOT/{year}/Phone/pics"\n',
    )
    files = {
        "screen.PNG": ("screenshot/screen.PNG", False),
        "nested/download.jpeg": ("pics/nested/download.jpeg", False),
        "shot.jpg": ("08/shot.jpg", True),
        "trip.mov": ("08/video/trip.mov", False),
        "motion.heic": ("08/motion.heic", True),
    }
    transport = ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)
    tags = {
        Path(name).name: {"DateTimeOriginal": "2025:08:30", "Make": "camera" if camera else ""}
        for name, (_, camera) in files.items()
    }
    metadata(transport, tags)
    rows = [listed(name, name) for name in files]
    transport.listing(rows)
    transport.queue("copy", writes={name: name for name in files})
    old = fixture_file(tmp_path / "2025/Phone/08/screenshot", "screen.PNG", b"previous archive")
    result = counts(command(chain, "run", "example"))
    assert (result["copied"], result["sorted"], result["failed"]) == (5, 5, 0)
    for name, (where, _) in files.items():
        assert (tmp_path / "2025/Phone" / where).read_bytes() == name.encode()
    assert old.read_bytes() == b"previous archive"
    assert not (tmp_path / "2025/Phone/08/pics").exists()
    transport.listing(rows)
    again = counts(command(chain, "run", "example"))
    assert (again["unchanged"], again["sort_unchanged"], again["sorted"]) == (5, 5, 0)
    assert [args[0] for args, _ in transport.calls].count("copy") == 1


@pytest.mark.parametrize("delete_origin", [True, False])
def test_three_local_steps_use_checked_output_and_cleanup_in_order(
    *, tmp_path: Path, delete_origin: bool
) -> None:
    original = fixture_file(tmp_path / "inbox", "trip.mov", b"video")
    chain = configure(
        tmp_path,
        COPY
        + 'from = { local = "ROOT/inbox" }\nto = "ROOT/staging"\n'
        + f"delete_source = {str(delete_origin).lower()}\n"
        + ORGANIZE
        + 'from = "previous"\nto = "ROOT/review"\ndelete_source = true\n'
        '[chains.steps.routes]\nvideo = "video"\n'
        + COPY
        + 'from = "previous"\nto = "ROOT/final"\ndelete_source = true\n',
    )
    result = counts(command(chain, "run", "example"))
    assert (result["copied"], result["sorted"], result["failed"]) == (2, 1, 0)
    assert result["raw_deleted"] == (3 if delete_origin else 0)
    assert original.exists() is not delete_origin
    assert (tmp_path / "staging/trip.mov").exists() is not delete_origin
    assert (tmp_path / "review/video/trip.mov").exists() is not delete_origin
    assert (tmp_path / "final/trip.mov").read_bytes() == b"video"
    repeat = counts(command(chain, "run", "example"))
    assert (repeat["copied"], repeat["sorted"], repeat["raw_deleted"], repeat["failed"]) == (
        0,
        0,
        0,
        0,
    )
    assert (tmp_path / "final/trip.mov").read_bytes() == b"video"


def test_later_remote_step_cannot_delete_while_earlier_local_copy_exists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = fixture_file(tmp_path / "inbox", "first-name.heic", b"content")
    transport = ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)
    rows = [listed("other-name.heic", "content")]
    transport.listing(rows)
    transport.queue("copy", writes={"other-name.heic": "content"})
    transport.listing(rows)
    chain = configure(
        tmp_path,
        COPY
        + 'from = { local = "ROOT/inbox" }\nto = "ROOT/first"\n'
        + COPY
        + 'from = { rclone = "cloud:inbox" }\nto = "ROOT/second"\ndelete_source = true\n',
    )
    result = counts(command(chain, "run", "example"))
    assert (result["copied"], result["source_deleted"], result["failed"]) == (2, 0, 0)
    assert original.exists()
    assert all("delete" not in args for args, _ in transport.calls)


def test_request_limit_stays_with_its_step_during_copy_and_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)
    first, second = [listed("mailru.jpg", "mailru photo")], [listed("dropbox.jpg", "dropbox photo")]
    transport.listing(first)
    transport.queue("copy", writes={"mailru.jpg": "mailru photo"})
    transport.listing(second)
    transport.queue("copy", writes={"dropbox.jpg": "dropbox photo"})
    transport.listing(first)
    transport.queue("delete")
    transport.listing([])
    transport.listing(second)
    transport.queue("delete")
    chain = configure(
        tmp_path,
        COPY + 'from = { rclone = "mailru:inbox" }\nto = "ROOT/mailru"\n'
        "requests_per_second = 1\ndelete_source = true\n"
        + COPY
        + 'from = { rclone = "dropbox:inbox" }\nto = "ROOT/dropbox"\ndelete_source = true\n',
    )

    result = counts(command(chain, "run", "example"))
    assert (result["copied"], result["source_deleted"], result["failed"]) == (2, 2, 0)
    for args, _ in transport.calls:
        if "mailru:inbox" in args:
            assert args[args.index("--tpslimit") + 1] == "1"
        else:
            assert "--tpslimit" not in args
    assert [manifest for args, manifest in transport.calls if "delete" in args] == [
        "mailru.jpg\n",
        "dropbox.jpg\n",
    ]


@pytest.mark.parametrize(
    "value",
    ["true", "0", "-0.5", '"1"', "inf", "nan", str(int(sys.float_info.max) + 1), str(10**400)],
)
def test_request_limit_requires_positive_finite_number(tmp_path: Path, value: str) -> None:
    path = configure(
        tmp_path,
        COPY + f'from = {{ rclone = "cloud:inbox" }}\nto = "ROOT/out"\n'
        f"requests_per_second = {value}\n",
    )
    rejected(path, "requests_per_second must be a positive finite number")


@pytest.mark.parametrize(
    "value",
    [
        "1",
        "1.0",
        "0.5",
        "5e-324",
        "9007199254740993",
        str(sys.float_info.max),
        str(int(sys.float_info.max)),
    ],
)
def test_request_limit_preserves_rclone_argument(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    chain = configure(
        tmp_path,
        COPY
        + 'from = { rclone = "cloud:inbox" }\nto = "ROOT/out"\n'
        + f"requests_per_second = {value}\n",
    )
    transport = ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)
    transport.listing([])
    command(chain, "run", "example")
    args = transport.calls[0][0]
    assert args[args.index("--tpslimit") + 1] == value


def test_remote_copy_can_use_both_year_and_month(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)
    rows = [listed("image.heic", "image")]
    transport.listing(rows)
    transport.queue("copy", writes={"image.heic": "image"})
    metadata(transport, {"image.heic": {"DateTimeOriginal": "2024:02:29", "Make": "camera"}})
    chain = configure(
        tmp_path,
        COPY + 'from = { rclone = "cloud:inbox" }\nto = "ROOT/{year}/{month}"\n',
    )
    assert counts(command(chain, "run", "example"))["copied"] == 1
    assert (tmp_path / "2024/02/image.heic").is_file()
    transport.listing(rows)
    assert counts(command(chain, "run", "example", "--dry-run"))["unchanged"] == 1


@pytest.mark.parametrize("kind", ["organize", "sort"])
def test_local_organize_preview_preserves_source_when_output_does_not_exist(
    tmp_path: Path, kind: str
) -> None:
    origin = fixture_file(tmp_path / "inbox", "top.mov", b"video")
    fixture_file(tmp_path / "inbox", "nested/hidden.mov", b"nested video")
    chain = configure(
        tmp_path,
        f'[[chains.steps]]\ntype = "{kind}"\n'
        'from = { local = "ROOT/inbox" }\nto = "ROOT/output"\nrecursive = false\n'
        'delete_source = true\n[chains.steps.routes]\nvideo = "video"\n',
    )
    result = counts(command(chain, "run", "example", "--dry-run"))
    assert (result["sort_planned"], result["raw_delete_planned"], result["failed"]) == (1, 0, 0)
    assert origin.exists()
    assert not (tmp_path / "output").exists()
    assert counts(command(chain, "run", "example"))["raw_deleted"] == 1
    assert (tmp_path / "inbox/nested/hidden.mov").is_file()
    assert (tmp_path / "output/video/top.mov").is_file()


@pytest.mark.parametrize(
    ("settings", "match"),
    [
        ("steps = []", "nonempty array"),
        ("steps = [1]", "must be a table"),
        (COPY + 'from = "previous"\nto = "ROOT/out"', "previous"),
        (ORGANIZE + 'from = { rclone = "cloud:inbox" }\nto = "ROOT/out"', "needs"),
        (
            COPY + 'from = { rclone = "cloud:" }\nto = "ROOT/out"\ndelete_source = true',
            "named folder",
        ),
        (COPY + 'from = { local = "ROOT/in" }\nto = "relative"', "absolute local folder"),
        (COPY + 'from = { local = "ROOT/in" }\nto = "ROOT/../out"', "placeholder"),
        (COPY + 'from = { local = "ROOT/in" }\nto = "ROOT/{week}"', "placeholder"),
        (COPY + 'from = { local = "ROOT/in" }\nto = "ROOT/{year}/{year}"', "placeholder"),
        (COPY + 'from = { local = "ROOT/in" }\nto = "ROOT/out"\ndelete_source = 1', "booleans"),
        (
            COPY + 'from = { local = "ROOT/in" }\nto = "ROOT/out"\ndate_source = "today"',
            "date_source",
        ),
        (COPY + 'from = { local = "ROOT/in" }\nto = "ROOT/in/nested"', "overlaps"),
        (COPY + 'from = { local = "ROOT/{year}/in" }\nto = "ROOT/2025/in"', "overlaps"),
        (
            COPY + 'from = { local = "ROOT/in" }\nto = "ROOT/out"\nroutes = { video = "sub" }',
            "organize step",
        ),
        (
            ORGANIZE + 'from = { local = "ROOT/in" }\nto = "ROOT/out"\nroutes = { raw = "sub" }',
            "unknown route",
        ),
        (
            ORGANIZE
            + 'from = { local = "ROOT/in" }\nto = "ROOT/out"\nroutes = { video = "../in" }',
            "relative path",
        ),
        (COPY + 'from = { local = "ROOT/in" }\nto = "ROOT/out"\nextras = true', "unknown keys"),
        (
            COPY + 'from = { local = "ROOT/in" }\nto = "ROOT/out"\nrequests_per_second = 1',
            "requests_per_second requires a copy step with from.rclone",
        ),
        (
            COPY
            + 'from = { rclone = "cloud:inbox" }\nto = "ROOT/stage"\n'
            + ORGANIZE
            + 'from = "previous"\nto = "ROOT/out"\nrequests_per_second = 1',
            "requests_per_second requires a copy step with from.rclone",
        ),
        (
            '[[chains.steps]]\ntype = "move"\nfrom = { local = "ROOT/in" }\nto = "ROOT/out"',
            "copy.*organize",
        ),
        (
            'source = "cloud:folder"\n' + COPY + 'from = { local = "ROOT/in" }\nto = "ROOT/out"',
            "cannot mix",
        ),
        (
            COPY
            + 'from = { local = "ROOT/in" }\nto = "ROOT/out"\n'
            + COPY
            + 'from = "previous"\nto = "ROOT/in"\ndelete_source = true',
            "overlaps",
        ),
    ],
)
def test_step_configuration_rejects_invalid_or_unsafe_layout(
    tmp_path: Path, settings: str, match: str
) -> None:
    rejected(configure(tmp_path, settings), match)


def test_path_template_ignores_noncalendar_folders_and_symlinks(tmp_path: Path) -> None:
    for relative in ("2024/01", "2025/12", "2025/13", "2025/3", "2026/10"):
        (tmp_path / relative).mkdir(parents=True)
    (tmp_path / "2020").symlink_to(tmp_path / "2024")
    for folder in ("2024/01", "2025/12", "2025/13", "2025/3", "2026/10"):
        (tmp_path / folder / "photo.jpg").write_text(folder)
    output = tmp_path / "final"
    output.mkdir()
    chain = configure(
        tmp_path,
        COPY + 'from={local="ROOT/{year}/{month}"}\n'
        'to="ROOT/final/{year}/{month}"\ndate_source="modified"',
    )
    assert counts(command(chain, "run", "example"))["copied"] == 3
    assert {p.read_text() for p in output.rglob("photo.jpg")} == {"2024/01", "2025/12", "2026/10"}
