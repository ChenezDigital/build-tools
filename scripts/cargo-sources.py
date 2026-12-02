#!/usr/bin/env python3
"""Writes cargo-sources.json beside an app's Flatpak manifest: every crates.io crate in its Cargo.lock as a Flatpak
source, for a build without network access (Flathub's). Run it in the app's folder whenever Cargo.lock changes:

    python3 path/to/build-tools/scripts/cargo-sources.py

The manifest is the one build-tools.toml names under [flatpak]; it lists cargo-sources.json among its sources.
flatpak-builder downloads each crate from crates.io, checks it against the checksum Cargo.lock records, unpacks it into
cargo/vendor/<name>-<version> with the .cargo-checksum.json cargo wants beside it; cargo/config points cargo at
that folder instead of crates.io. The same as flatpak-builder-tools' flatpak-cargo-generator writes for a lock file
whose crates all come from crates.io (path dependencies, such as a submodule's crates, are in the source already),
with nothing but Python's standard library.
"""

import argparse
import json
import sys
import tomllib
from pathlib import Path

import _config

CRATES_IO = "registry+https://github.com/rust-lang/crates.io-index"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--app", type=Path, default=Path.cwd(), help="the app's folder (default: here)")
    app = _config.load(parser.parse_args().app.resolve())
    if not app.flatpak_manifest:
        sys.exit("build-tools.toml names no [flatpak] manifest")
    lock_path = app.root / "Cargo.lock"
    out = (app.root / app.flatpak_manifest).parent / "cargo-sources.json"
    lock = tomllib.loads(lock_path.read_text(encoding="utf-8"))
    sources = []
    for package in lock["package"]:
        source = package.get("source")
        if source is None:
            continue  # the workspace's own crates, in the repository
        if source != CRATES_IO:
            print(f"{package['name']} {package['version']} comes from {source}, which this script does not fetch", file=sys.stderr)
            return 1
        name, version, checksum = package["name"], package["version"], package["checksum"]
        dest = f"cargo/vendor/{name}-{version}"
        sources.append({
            "type": "archive",
            "archive-type": "tar-gzip",
            "url": f"https://static.crates.io/crates/{name}/{name}-{version}.crate",
            "sha256": checksum,
            "dest": dest,
        })
        sources.append({
            "type": "inline",
            "contents": json.dumps({"package": checksum, "files": {}}),
            "dest": dest,
            "dest-filename": ".cargo-checksum.json",
        })
    sources.append({
        "type": "inline",
        "contents": '[source.vendored-sources]\ndirectory = "cargo/vendor"\n\n[source.crates-io]\nreplace-with = "vendored-sources"\n',
        "dest": "cargo",
        "dest-filename": "config",
    })
    out.write_text(json.dumps(sources, indent=4) + "\n", encoding="utf-8")
    print(f"{out.relative_to(app.root)}: {len(sources) // 2} crates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
