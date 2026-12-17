#!/usr/bin/env python3
"""Writes an app's install.sh and install.ps1 from the templates in ../templates and its build-tools.toml:

    python3 path/to/build-tools/scripts/render-install.py            # in the app's folder
    python3 path/to/build-tools/scripts/render-install.py --check    # fail if the committed copies differ

The scripts download the app's release archive for this computer from GitHub, check its SHA-256, and install it (on
Linux with icons and an application-menu entry; on Windows with a Start Menu shortcut and the user PATH). They are
committed in the app's repository, whose README points at them on its `main` branch. Only Python's standard library.
"""

import argparse
import sys
from pathlib import Path

import _config

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"

# Why install.sh picks that Linux build ([linux] libc).
LIBC_COMMENT = {
    "gnu": "glibc builds: a GUI program loads the system's display libraries.",
    "musl": "static musl builds: one file runs on any distribution.",
}
# Lines between these two, the marker lines included, are left out when [linux] desktop-entry is false: a
# command-line program gets no icons and no application-menu entry. The marker lines are always left out.
DESKTOP_BEGIN, DESKTOP_END = "@DESKTOP_ENTRY_BEGIN@", "@DESKTOP_ENTRY_END@"


def render(app: _config.App, template: str) -> str:
    sizes = app.icon_sizes or [16, 24, 32, 48, 64, 128, 256, 512]
    values = {
        "NAME": app.name,
        "BIN": app.bin,
        "REPO": app.repo,
        "ENV": app.env_prefix,
        "DESCRIPTION": app.description,
        "GENERIC_NAME": app.generic_name,
        "CATEGORIES": app.categories,
        "FALLBACK_ICON": app.fallback_icon,
        "ICON_SIZES": " ".join(str(size) for size in sizes),
        # The size whose PNG tells install.sh that the archive has icons at all.
        "ICON_CHECK_SIZE": str(256 if 256 in sizes else max(sizes)),
        "NOTE": app.note,
        "NOTE_WINDOWS": app.note_windows,
        "LIBC": app.libc,
        "LIBC_COMMENT": LIBC_COMMENT[app.libc],
    }
    for key in ("NOTE", "DESCRIPTION", "NAME"):
        if '"' in values[key] or "'" in values[key] or "$" in values[key]:
            sys.exit(f"build-tools.toml: the {key.lower()} goes into shell strings; leave out quotes and $")
    lines = []
    in_desktop = False
    for line in template.splitlines(keepends=True):
        if DESKTOP_BEGIN in line or DESKTOP_END in line:
            in_desktop = DESKTOP_BEGIN in line
            continue
        if in_desktop and not app.desktop_entry:
            continue
        # A note left empty takes its line with it.
        if ("@NOTE@" in line and not app.note) or ("@NOTE_WINDOWS@" in line and not app.note_windows):
            continue
        lines.append(line)
    text = "".join(lines)
    for key, value in values.items():
        text = text.replace(f"@{key}@", value)
    if "@" in text and any(f"@{key}@" in text for key in values):
        sys.exit("a token was left in the rendered script")
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--app", type=Path, default=Path.cwd(), help="the app's folder (default: here)")
    parser.add_argument("--check", action="store_true", help="only compare with the committed copies")
    args = parser.parse_args()
    app = _config.load(args.app.resolve())

    stale = []
    for name in ("install.sh", "install.ps1"):
        text = render(app, (TEMPLATES / f"{name}.in").read_text(encoding="utf-8"))
        out = app.root / name
        if args.check:
            if not out.is_file() or out.read_text(encoding="utf-8") != text:
                stale.append(name)
            continue
        out.write_text(text, encoding="utf-8", newline="")
        if name.endswith(".sh"):
            out.chmod(0o755)
        print(f"  {out}")
    if stale:
        sys.exit(f"out of date with the templates: {', '.join(stale)} (run render-install.py without --check)")


if __name__ == "__main__":
    main()
