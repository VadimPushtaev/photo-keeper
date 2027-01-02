# Photo Keeper

Photo Keeper runs ordered copy and organize steps for photos and other files. Sources can be
named rclone remotes, local folders, or the output of the preceding step. Each invocation
runs one chain, so cron can manage scheduling.

## Setup

Use Python 3.12+, Poetry 2.x, and rclone on Linux or WSL. Capture date mode also needs
[ExifTool](https://exiftool.org/) on PATH (`libimage-exiftool-perl` on Ubuntu).
Building from a Git checkout also requires a C compiler, [Elan](https://lean-lang.org/install/),
and the pinned lean.py submodule. The wheel includes the native runtime. See [LEAN.md](LEAN.md)
for the binding and proof conventions.

The destination root must exist on a filesystem that supports file locks and hard links.

```bash
git submodule update --init
poetry install
cp -n config.example.toml config.toml
poetry run photo-keeper login
```

The login command opens the interactive `rclone config` menu. Create a remote named
`dropbox`, choose Dropbox storage, leave the app key and secret blank, and authorize it in
your browser. If you already configured a remote, use its name in the chain. Other clouds
use the same setup flow with their respective storage type. [Dropbox setup](https://rclone.org/dropbox/)
and [headless login](https://rclone.org/remote_setup/).

Rclone stores and refreshes its credentials. It uses its standard config location by default.
To use a specific file, add `[rclone]` with `config_file = ".secrets/rclone.conf"` to
`config.toml`. Both `login` and `run` use that file. Relative paths are resolved from the
Photo Keeper config. Keep personal chains and credentials in the ignored `config.toml` and
`.secrets/` directory.

If upgrading from direct Dropbox access, remove the old `[dropbox]` table, change
`source = "/Camera Uploads"` to `source = "dropbox:Camera Uploads"`, and authorize the remote
in rclone. The previous app credentials are separate from rclone's login.

## Chain configuration

```toml
[[chains]]
name = "example"
enabled = true

[[chains.steps]]
type = "copy"
from = { rclone = "dropbox:Camera Uploads" }
to = "/absolute/path/to/photos/{year}/phone/__raw__"
delete_source = false

[[chains.steps]]
type = "organize"
from = "previous"
to = "/absolute/path/to/photos/{year}/phone/{month}"
delete_source = false

[chains.steps.routes]
video = "video"
png = "/absolute/path/to/photos/{year}/phone/screenshot"
jpeg_without_camera = "/absolute/path/to/photos/{year}/phone/pics"
```

Steps run in the order listed. A copy step accepts a named rclone remote, a local folder
(`from = { local = "/absolute/path/to/inbox" }`), or `from = "previous"`. An organize step takes
local input and can send file types to separate folders. `from = "previous"` reads every
output folder of the preceding step, including files from earlier runs. Existing configs
with `type = "sort"` are accepted as an alias for `type = "organize"`.

Destinations are absolute local folders. Use `{year}` and `{month}` as whole path
components. The directory before the first date component must exist. A fixed destination
uses its existing parent directory. A relative route such as `video = "video"` adds a
subfolder to `to`, while an absolute route defines its own layout. In the example, videos
go into `year/phone/MM/video/`, PNGs into `year/phone/screenshot/`, and JPEGs without an
EXIF camera make or model into `year/phone/pics/`. Everything else goes into `year/phone/MM/`.

Each step preserves paths relative to its input folder. Date values already present in a
local input layout carry forward. For the remaining values, steps use ExifTool's capture
date or fall back to the file's modification date. Set `date_source = "modified"` on a
step to skip capture date lookup. The JPEG route still checks EXIF when that rule is set.
`recursive` defaults to true. `enabled` and `delete_source` default to false.

Copy and organize steps preserve the original bytes, including embedded motion in HEIC photos,
and the modification time. Existing files with different contents are kept and new copies
receive a checksum suffix. Legacy chain settings are still accepted with their original
layout. To use the new layout, replace them with explicit step tables.

### Limit a remote copy to a date window

An rclone copy step can select files by the remote modification time before download:

```toml
window = { modified_from = 2025-05-01T00:00:00+03:00, modified_before = 2025-07-01T00:00:00+03:00 }
```

Write both values as TOML datetimes with offsets. The start is inclusive, and the end is
exclusive. Files without a modification time are skipped. The window also limits any
source cleanup enabled on that step. `date_source` still controls how local folder names
are chosen. For Mail.ru Cloud, you can set up a WebDAV remote in `photo-keeper login` with
URL `https://webdav.cloud.mail.ru/`, vendor `other`, your Mail.ru email, and an app password.
Use the configured remote name in `from.rclone`. [Mail.ru WebDAV setup](https://help.mail.ru/cloud/desktop/webdav/)

Set `requests_per_second = 1` on an rclone copy step to limit its HTTP request rate.
The setting applies to each rclone command for that step, including listings and cleanup,
and takes precedence over `RCLONE_TPSLIMIT`. Download bandwidth is unaffected.

## Optional cleanup

Set `delete_source = true` on the step that reads the input you want to clean up. Cleanup
runs in step order after the copy and organize phases. An input is eligible only if its
output copy is verified and the file is absent from every earlier input in the chain.
The first step has no earlier input to check. The last step's output is preserved
because cleanup only applies to step inputs. Configuration rejects overlapping inputs
and outputs that would turn an earlier source into a later destination.

Cleanup refreshes earlier file listings before deleting and retains files when upstream
presence is uncertain. Dry runs preview cleanup only when the verified output already exists.

Remote cleanup requires a named folder and permission to delete files. It checks a fresh
listing against the local output by size and checksum, then deletes the verified paths
directly from the source. This assumes files stay unchanged at those paths during cleanup.
Files without a comparable checksum are retained. Existing recovery files from older
versions in `.photo-keeper-cleanup/` remain outside normal chain processing.

## Run

```bash
poetry run photo-keeper check-config
poetry run photo-keeper list-chains
poetry run photo-keeper run example --dry-run
poetry run photo-keeper run example
```

Dry runs list the remote and check existing files without downloading, writing, or deleting
files. Cleanup previews use copies that already exist, so a dry run may show an organize step
whose result would make a later cleanup eligible during a real run.
Capture date mode can confirm the year from an existing verified copy. For new files, the
exact year is determined after download. Planning reads the filenames in each relevant
archive folder once and hashes only potential matches.

Rclone downloads pending files in batches of up to 16, with four transfers in parallel.
The log shows the batch number, total size, and largest listed file. Rclone reports bytes
transferred, transfer rate, and estimated time remaining every five seconds during a download.
Dry runs and copy logs also show individual file sizes.

Each batch downloads into a temporary directory on the destination drive. Photo Keeper
checks the expected size and supported remote checksum before publishing each copy. Backends
without a supported checksum may need to download the file again on subsequent runs so its
contents can be compared locally. A matching file is skipped. If a destination filename
contains different content, the new copy receives a deterministic checksum suffix.

With cleanup off, the operation only reads the cloud source. Local files survive deletion
on the remote. If a raw copy is removed and the cloud file remains, a later run can download
it again. Different chains can publish to the same archive under the same user.
When both publish the same filename, matching content is reused and different content
is saved with a checksum suffix. Cleanup holds exclusive access to its input paths.
Two copies of the same chain are blocked.
Photo Keeper tracks active runs in `~/.local/state/photo-keeper/locks`.
Failed downloads are cleaned up on exit.
After an abrupt kill or power loss, the next non-dry remote copy to the same root
can reclaim abandoned `.photo-keeper-stage-*` directories once their records are
24 hours old. Each batch holds an exclusive lock in the Linux lock registry and
passes it to the rclone copy process. Cleanup skips locked batches and checks the
recorded path and directory inode before removal. Older unregistered folders
(such as `.photo-keeper-abcdefgh`) require manual review.

The summary reports counts for downloads, organization, cleanup, and their previews.
`sorted` counts new organize outputs. `sort_unchanged` counts existing organize outputs verified
against their inputs. Exit codes are `0` for
success, `1` for runtime or copy failures, `2` for configuration or usage errors, and `130`
for an interrupted run. Results go to stdout and timestamped logs go to stderr.

## Deploying for cron

Run `make deploy` as the user who runs cron. It builds the checked-out Git commit, installs
it in a new virtual environment under `~/.local/share/photo-keeper/releases/`, and checks
that the installed CLI starts. It then atomically switches `~/.local/share/photo-keeper/current`
to that release. Existing runs can finish using the previous release. Run `make deploy` again
to deploy a later commit. Changes to the config file still apply on the next run.

For cron, use absolute executable and configuration paths and make sure both rclone and
ExifTool are on cron's PATH. Run as the user who authorized the rclone remote.

```cron
*/30 * * * * /home/YOUR_USER/.local/share/photo-keeper/current/bin/photo-keeper --config /path/to/photo-keeper/config.toml run example
```

## Development

```bash
make check
make build
```

Run `make lint` to check formatting and all stable Ruff rules across the Python source, tests,
and build tools. Project-specific exceptions are documented in `pyproject.toml`.

Run `make typecheck` for strict mypy checks on the application, tests, and build and
deployment scripts. `make check` includes this target. The application and project
tools also reject expressions typed as `Any`. The runtime stub describes the single native command, `run_cli`.

The tests cover rclone arguments and output parsing, capture dates, checksum verification,
organization by month, per-step cleanup, repeat runs, conflicts, interrupted downloads, and CLI errors.
Integration tests use actual rclone and ExifTool with local fixtures.
