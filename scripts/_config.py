"""Reads an app's build-tools.toml: the one file that tells the workflows and these scripts about the app."""

import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

CONFIG = "build-tools.toml"


@dataclass
class App:
    root: Path
    name: str
    bin: str
    repo: str
    description: str
    env_prefix: str
    docs: list[str]
    changelog: str
    icon_png: str = ""
    icon_sizes: list[int] = field(default_factory=list)
    icon_svg: str = ""
    icon_ico: str = ""
    generic_name: str = ""
    categories: str = "Utility;"
    fallback_icon: str = "application-x-executable"
    libc: str = "gnu"
    desktop_entry: bool = True
    note: str = ""
    note_windows: str = ""
    flatpak_manifest: str = ""
    packages: str = "packaging"

    @property
    def flatpak_id(self) -> str:
        return Path(self.flatpak_manifest).stem if self.flatpak_manifest else ""


def load(root: Path) -> App:
    path = root / CONFIG
    if not path.is_file():
        sys.exit(f"{path} not found: run this from the app's folder, or give --app")
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    app, icons, linux, install = data.get("app", {}), data.get("icons", {}), data.get("linux", {}), data.get("install", {})
    libc = linux.get("libc", "gnu")
    if libc not in ("gnu", "musl"):
        sys.exit(f'{path}: [linux] libc must be "gnu" or "musl", not {libc!r}')
    desktop_entry = linux.get("desktop-entry", True)
    if not isinstance(desktop_entry, bool):
        sys.exit(f"{path}: [linux] desktop-entry must be true or false")
    try:
        return App(
            root=root,
            name=app["name"],
            bin=app["bin"],
            repo=app["repo"],
            description=app["description"],
            env_prefix=app.get("env-prefix", app["bin"].upper().replace("-", "_")),
            docs=app.get("docs", ["README.md"]),
            changelog=app.get("changelog", "CHANGELOG.md"),
            icon_png=icons.get("png", ""),
            icon_sizes=icons.get("sizes", []),
            icon_svg=icons.get("svg", ""),
            icon_ico=icons.get("ico", ""),
            generic_name=linux.get("generic-name", app["name"]),
            categories=linux.get("categories", "Utility;"),
            fallback_icon=linux.get("fallback-icon", "application-x-executable"),
            libc=libc,
            desktop_entry=desktop_entry,
            note=install.get("note", ""),
            note_windows=install.get("note-windows", install.get("note", "")),
            flatpak_manifest=data.get("flatpak", {}).get("manifest", ""),
            packages=data.get("packages", {}).get("templates", "packaging"),
        )
    except KeyError as missing:
        sys.exit(f"{path}: [app] needs {missing}")
