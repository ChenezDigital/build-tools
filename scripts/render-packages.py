#!/usr/bin/env python3
"""Writes the files package repositories take for an app's published release, into <templates>/out/:

    python3 path/to/build-tools/scripts/render-packages.py v0.2.0      # in the app's folder

<templates> is the folder build-tools.toml names under [packages] (default: packaging). Every `*.in` file below it is
written to the same place under out/, without the `.in`, with these filled in, in its text and in its path:

    @VERSION@          the version, from the tag (0.2.0)
    @DATE@             the release date (default: today)
    @SHA256_<rest>@    the SHA-256 of the release file `<bin>-<rest>`, such as @SHA256_x86_64-unknown-linux-gnu.tar.gz@

so `aur/PKGBUILD.in` becomes `out/aur/PKGBUILD`, and `winget/manifests/.../@VERSION@/x.yaml.in` the folder winget wants.
The Flatpak manifest named under [flatpak] becomes `out/flathub/<app id>.yml` building from the tagged commit of the
repository (a `git` source in place of its `type: dir` one), with cargo-sources.json beside it.

The checksums come from the release's SHA256SUMS and the Flatpak manifest takes the tag's commit, both read from
GitHub, so the release must be published first. `--sums FILE` and `--commit SHA` read them from here instead, to try
the templates before a release. Only Python's standard library.
"""

import argparse
import datetime
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

import _config

TOKEN = re.compile(r"@(VERSION|DATE|SHA256_[A-Za-z0-9_.-]+)@")
# The source a repository's own manifest builds from (its whole folder), up to the next source.
DIR_SOURCE = re.compile(r"^(?P<indent> *)- type: dir\n(?:(?P=indent)  .*\n)*", re.M)


def read_sums(text: str, bin_name: str) -> dict[str, str]:
    """`<sha256>  <bin>-<rest>` lines, by `<rest>`."""
    sums = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].lstrip("*").startswith(f"{bin_name}-"):
            sums[parts[1].lstrip("*").removeprefix(f"{bin_name}-")] = parts[0]
    return sums


def fill(text: str, values: dict[str, str], name: str) -> str:
    def one(match: re.Match) -> str:
        key = match.group(1)
        if key not in values:
            sys.exit(f"{name}: nothing to fill in for @{key}@ (is the release complete?)")
        return values[key]
    return TOKEN.sub(one, text)


def tag_commit(repo: str, tag: str) -> str:
    """The commit `tag` names on GitHub (an annotated tag's `^{}` line, else the tag's own)."""
    out = subprocess.run(["git", "ls-remote", f"https://github.com/{repo}.git", f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}"],
                         check=True, capture_output=True, text=True).stdout
    refs = dict(reversed(line.split("\t")) for line in out.splitlines() if "\t" in line)
    commit = refs.get(f"refs/tags/{tag}^{{}}") or refs.get(f"refs/tags/{tag}")
    if not commit:
        sys.exit(f"{tag} is not a tag of github.com/{repo}")
    return commit


def write(out: Path, path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"  {path.relative_to(out)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tag", help="the release's tag, such as v0.2.0")
    parser.add_argument("--app", type=Path, default=Path.cwd(), help="the app's folder (default: here)")
    parser.add_argument("--sums", type=Path, help="a SHA256SUMS file to read instead of the release's")
    parser.add_argument("--commit", help="the tag's commit, instead of asking GitHub")
    parser.add_argument("--date", default=datetime.date.today().isoformat(), help="the release date (default: today)")
    args = parser.parse_args()
    app = _config.load(args.app.resolve())
    tag = args.tag if args.tag.startswith("v") else f"v{args.tag}"
    version = tag[1:]
    templates = app.root / app.packages
    out = templates / "out"

    if args.sums:
        sums_text = args.sums.read_text(encoding="utf-8")
    else:
        url = f"https://github.com/{app.repo}/releases/download/{tag}/SHA256SUMS"
        with urllib.request.urlopen(url, timeout=30) as response:
            sums_text = response.read().decode()
    values = {"VERSION": version, "DATE": args.date}
    values.update({f"SHA256_{name}": sha for name, sha in read_sums(sums_text, app.bin).items()})

    shutil.rmtree(out, ignore_errors=True)
    print(f"{app.name} {version}, in {out}:")

    for template in sorted(templates.rglob("*.in")):
        relative = template.relative_to(templates)
        if relative.parts[0] == "out":
            continue
        target = out / fill(str(relative.with_suffix("")), values, str(relative))
        write(out, target, fill(template.read_text(encoding="utf-8"), values, str(relative)))

    if app.flatpak_manifest:
        manifest_path = app.root / app.flatpak_manifest
        manifest = manifest_path.read_text(encoding="utf-8")
        match = DIR_SOURCE.search(manifest)
        if not match:
            sys.exit(f"{app.flatpak_manifest} has no `- type: dir` source to replace with the tagged repository")
        indent = match.group("indent")
        git_source = (f"{indent}- type: git\n{indent}  url: https://github.com/{app.repo}.git\n"
                      f"{indent}  tag: {tag}\n{indent}  commit: {args.commit or tag_commit(app.repo, tag)}\n")
        write(out, out / "flathub" / manifest_path.name, manifest[:match.start()] + git_source + manifest[match.end():])
        sources = manifest_path.parent / "cargo-sources.json"
        if sources.is_file():
            write(out, out / "flathub" / sources.name, sources.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
