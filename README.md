# Build tools

Shared GitHub Actions workflows and scripts that build, test, release and package a Rust desktop app, as
[Cyberdog](https://github.com/ChenezDigital/cyberdog) does. An app describes itself once, in `build-tools.toml` at
its root. The workflows and the scripts all read it, so the app keeps only short workflow files that call these.

| | What it does |
|---|---|
| [`ci.yml`](.github/workflows/ci.yml) | Clippy; tests on Linux, macOS and Windows (x86_64 and aarch64); the minimum Rust version; the app's `install.sh` and `install.ps1` run against a locally served build |
| [`release.yml`](.github/workflows/release.yml) | On a version tag: builds every platform, a per-user Windows installer (Inno Setup) and Flatpak bundles, installs each once as a check, scans everything with ClamAV and publishes a GitHub release with SHA-256 checksums and signed build-provenance attestations |
| [`security.yml`](.github/workflows/security.yml) | cargo-deny, OSV-Scanner, gitleaks, a zizmor audit of the workflows, ClamAV, and dependency review on pull requests |
| [`codeql.yml`](.github/workflows/codeql.yml) | CodeQL on the Rust code and the workflows |
| [`fuzz.yml`](.github/workflows/fuzz.yml) | The app's cargo-fuzz targets: a minute each on every change, ten minutes weekly; a crash's inputs are kept as an artifact |
| [`retry.yml`](.github/workflows/retry.yml) | Re-runs a CI run whose jobs failed only because GitHub never gave them a runner, as macOS arm64 jobs often are; any other failure is left alone |
| [`scripts/render-install.py`](scripts/render-install.py) | Writes the app's `install.sh` (Linux, macOS) and `install.ps1` (Windows) from [`templates/`](templates) |
| [`scripts/cargo-sources.py`](scripts/cargo-sources.py) | Writes `cargo-sources.json` for the app's Flatpak manifest, so it builds without network access, as Flathub builds |
| [`scripts/render-packages.py`](scripts/render-packages.py) | Fills in the app's package templates (Flathub, AUR, winget, Homebrew, ...) from a published release |

The scripts need only Python 3.11+ and git.

## What an app needs

- A Cargo workspace at the repository root, whose `version` (in `[workspace.package]` or `[package]`) is the release
  version, with a package named as the program (`bin` below). Submodules are checked out recursively.
- A program that prints one line for `--version` and exits: every check runs it.
- A `CHANGELOG.md` with a `## [x.y.z]` section per release; the release notes come from it.
- A `deny.toml` for cargo-deny.
- `build-tools.toml`:

```toml
[app]
name = "Example"                       # display name: menus, Start Menu, installer, release titles
bin = "example"                        # the program and its Cargo package; release files are example-<target>.tar.gz, ...
repo = "Owner/example"
description = "One line about the app" # menu entries and shortcuts
env-prefix = "EXAMPLE"                 # install scripts' settings: EXAMPLE_VERSION, EXAMPLE_INSTALL_DIR, ...
docs = ["LICENSE-MIT", "LICENSE-APACHE", "README.md"]  # beside the program in archives and the installer
changelog = "CHANGELOG.md"

[rust]
msrv = "1.95"                          # optional: a job checks this toolchain

[icons]                                # optional
png = "assets/icon/example-{size}.png" # Linux archives carry these; install.sh adds them to the icon theme
sizes = [16, 32, 48, 64, 128, 256, 512]
svg = "assets/icon/example.svg"
ico = "assets/icon/example.ico"        # the Windows installer's

[linux]                                # optional
libc = "gnu"                           # the Linux builds: "gnu" (the default, for a GUI app) or "musl" (static)
desktop-entry = true                   # install.sh adds icons and an application-menu entry; false for a CLI
generic-name = "Example Tool"          # the menu entry's
categories = "Utility;"
fallback-icon = "application-x-executable"

[install]                              # optional: the install scripts' last line
note = "Run example --help to start"
note-windows = "Run example --help to start"

[windows]                              # optional: without installer-id, no installer is made
installer-id = "00000000-0000-0000-0000-000000000000"  # a new GUID, fixed for good: Windows updates the app by it
publisher = "Example contributors"

[flatpak]                              # optional: without a manifest, no Flatpak is made
manifest = "packaging/flatpak/io.github.Owner.Example.yml"   # the file name is the app ID
metainfo = "packaging/flatpak/io.github.Owner.Example.metainfo.xml"  # must have a <release> per version tag
check = "true"                         # run inside the installed bundle as a further check

[release]                              # optional
macos = "nightly"                      # leave macOS out of the tag's release and add it later (default "with-release")

[packages]
templates = "packaging"                # where render-packages.py looks for *.in templates

[ci]
linux-packages = "pkg-config ..."      # optional: apt packages the build needs on Linux (default: eframe's)

[fuzz]                                 # only for fuzz.yml
dir = "fuzz"                           # the cargo-fuzz crate (the default)
targets = ["parse_input"]              # its fuzz targets, each run as a job
seconds = 60                           # per target on each change (the default); scheduled-seconds = 600 weekly
linux-packages = ""                    # optional: apt packages the fuzz build needs

[security]
allow-licenses = "MIT, Apache-2.0, ..."  # licenses dependency review lets a pull request bring in
```

Generate the GUID with `python3 -c "import uuid; print(str(uuid.uuid4()).upper())"`.

## Calling the workflows

In the app's repository, one small workflow per job. Each passes on the permissions the shared one needs, and can be
switched off with a repository variable, as Cyberdog's are:

```yaml
# .github/workflows/release.yml
name: Release
on:
  push:
    tags: ["v[0-9]+.[0-9]+.[0-9]+*"]
permissions: {}
jobs:
  release:
    if: vars.EXAMPLE_WORKFLOWS == 'enabled'
    uses: ChenezDigital/build-tools/.github/workflows/release.yml@v1
    permissions:
      contents: write
      id-token: write
      attestations: write
```

```yaml
# .github/workflows/ci.yml
name: CI
on:
  push:
    branches: [main]
  pull_request:
permissions: {}
jobs:
  ci:
    uses: ChenezDigital/build-tools/.github/workflows/ci.yml@v1
    permissions:
      contents: read
```

`security.yml` needs `actions: read`, `contents: read` and `security-events: write`; `codeql.yml` those and
`packages: read`; `fuzz.yml` only `contents: read`, and a weekly `schedule` in the caller for the longer runs. [Cyberdog's workflows](https://github.com/ChenezDigital/cyberdog/tree/main/.github/workflows) are a
complete set, with a Scorecard workflow of its own (Scorecard cannot publish from a shared workflow). A different
config file name goes in `with: { config: path/to/file.toml }`.

With `[release] macos = "nightly"` the tag's release has Linux, Windows and the Flatpak, and a scheduled workflow adds
macOS to it later, when the macOS runners are free (the slowest, and arm64 ones are often unavailable). It calls
`release.yml` with `macos-only`, which builds only the macOS targets the latest release lacks, checks and attests them
as a release does, adds them and writes its `SHA256SUMS` again. A build that fails or is cancelled is tried again on
the next run; a run with nothing to add ends at once:

```yaml
# .github/workflows/macos.yml
name: macOS builds
on:
  schedule:
    - cron: "17 2 * * *"
  workflow_dispatch:
    inputs:
      tag: { description: "Release tag (default: the latest release)", type: string }
permissions: {}
jobs:
  macos:
    uses: ChenezDigital/build-tools/.github/workflows/release.yml@v1
    with:
      macos-only: true
      tag: ${{ inputs.tag }}
    permissions:
      contents: write
      id-token: write
      attestations: write
```

Until then, macOS users of the install script or the updater find no file for that version. Render the packages
(`render-packages.py`, which needs the macOS checksums for Homebrew) once the macOS builds are in.

GitHub cancels a job no runner takes within about 15 minutes ("The job was not acquired by Runner of type hosted
even after multiple attempts"), which turns CI red with nothing wrong in the code; the macOS arm64 runners are the
usual cause. `retry.yml`, called when the CI run completes, re-runs the failed jobs if every one of them failed that
way, up to `max-attempts` attempts in all (default 3). It needs `actions: write` and `checks: read`:

```yaml
# .github/workflows/retry.yml
name: Retry
on:
  workflow_run: # zizmor: ignore[dangerous-triggers] checks out nothing; only reads job annotations and re-runs jobs
    workflows: [CI]
    types: [completed]
permissions: {}
jobs:
  retry:
    uses: ChenezDigital/build-tools/.github/workflows/retry.yml@v1
    permissions:
      actions: write
      checks: read
```

`@v1` follows the latest compatible version of this repository; a commit SHA pins one exactly.

## Running the scripts

From the app's folder, with this repository cloned somewhere:

```sh
python3 path/to/build-tools/scripts/render-install.py            # install.sh and install.ps1; --check compares
python3 path/to/build-tools/scripts/cargo-sources.py             # after Cargo.lock changes
python3 path/to/build-tools/scripts/render-packages.py v0.2.0    # after the release is published
```

Commit what the first two write. `render-packages.py` writes `<templates>/out/` (keep it out of git). Every `*.in`
file there has `@VERSION@`, `@DATE@` and `@SHA256_<file>@` filled in, in its text and its path. `<file>` is the
release file's name without `<bin>-`, such as `@SHA256_x86_64-unknown-linux-gnu.tar.gz@`. The Flatpak manifest also
gets a copy that builds from the tagged commit, for Flathub. Each script's `--help` has the details.

## Releasing this repository

Tag a release `v1.x.y` and move `v1` to it (`git tag -f v1 && git push -f origin v1`) when it stays compatible; a
change that needs apps to change their `build-tools.toml` or callers goes to `v2`.

License: MIT OR Apache-2.0.
