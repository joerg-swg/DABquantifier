# -*- coding: utf-8 -*-
#
# make_release_windows.py — assemble a GPL-compliant DABquantifier release archive
#
# This file is part of DABquantifier.
# https://github.com/joerg-swg/DABquantifier
#
# Copyright (C) 2026 Jörg Schweiggert <joerg.schweiggert@gmail.com>
# Copyright (C) 2026 Franz Schweiggert <franz.schweiggert@uni-ulm.de>
#
# DABquantifier is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# DABquantifier is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with DABquantifier.  If not, see <https://www.gnu.org/licenses/>.
#
# FOR RESEARCH USE ONLY. Not for use in diagnostic procedures.
# Any liability is excluded.
#
# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Jörg Schweiggert <joerg.schweiggert@gmail.com>
# SPDX-FileCopyrightText: 2026 Franz Schweiggert <franz.schweiggert@uni-ulm.de>

"""Bundle the PyInstaller output together with all required licence files.

GPL-3.0 §4 requires that every recipient of the program receives a copy of
the licence *with the program*. A bare .exe on a release page does not do
that — someone who downloads only the executable has nothing. This script
therefore produces a ZIP archive that carries the executable, the GPL text,
the third-party inventory and the licence texts of the bundled native
libraries.

Run it after PyInstaller:

    pyinstaller DABquantifier_win.spec
    python make_release_windows.py --version 1.5 --strict

Result:

    release/DABquantifier-1.5-win64.zip
        DABquantifier/            (the one-folder build, or DABquantifier.exe)
        LICENSE
        THIRD-PARTY-LICENSES.md
        README.md
        DABquantifier_win.spec
        licenses/INVENTORY.md
        licenses/openslide-bin/...
        licenses/matplotlib/...

Packages whose wheel records no licence file at all are picked up from ``licenses-manual/<distribution name>/`` in the
project root. Put the upstream licence text there once; it is then copied
into every release automatically.
"""

from __future__ import annotations

import argparse
import importlib.metadata as metadata
import importlib.util
import shutil
import sys
from pathlib import Path

APP_NAME = "DABquantifier"
# The spec that drives the Windows build. macOS uses its own file, so the
# two must not share a name: shipping the wrong one would publish a build
# configuration that does not describe the binary next to it.
SPEC_FILE = "DABquantifier_win.spec"

# Files copied from the project root into the archive.
# (path in the project, path inside the archive, required?)
# The target may contain subdirectories; they are created as needed.
ROOT_FILES = [
    ("LICENSE", "LICENSE", True),
    ("THIRD-PARTY-LICENSES.md", "THIRD-PARTY-LICENSES.md", True),
    ("THIRD-PARTY-LICENSES.pdf", "THIRD-PARTY-LICENSES.pdf", False),
    ("README.md", "README.md", False),
    ("README.pdf", "README.pdf", False),
    ("graphical_readme.png", "graphical_readme.png", False),
    ("graphical_readme_mac.png", "graphical_readme_mac.png", False),
    ("Windows_protection.png", "Windows_protection.png", False),
    # GPL-3.0 section 6 asks for the complete corresponding source. The spec
    # file is the build configuration, so it travels with the binary.
    (SPEC_FILE, SPEC_FILE, True),
]

# Distributions DABquantifier imports directly. Their dependencies are
# resolved automatically — PyInstaller bundles those too, so their licences
# must ship as well.
ROOT_DISTRIBUTIONS = [
    "aicspylibczi",
    "openslide-python",
    "openslide-bin",
    "numpy",
    "pandas",
    "scikit-image",
    "matplotlib",
    "matplotlib-scalebar",
    "pillow",
    "openpyxl",       # required by pandas for .xlsx read/write
]

# Import names of packages that ship licence files inside the package
# directory rather than in the .dist-info metadata.
LICENSE_PACKAGE_DIRS = {"openslide-bin": "openslide_bin"}

# Licence texts fetched by hand for packages whose wheel ships none.
# Layout:  licenses-manual/<distribution name>/LICENSE
MANUAL_LICENSE_DIRNAME = "licenses-manual"

LICENSE_KEYWORDS = ("LICENSE", "LICENCE", "COPYING", "NOTICE", "AUTHORS")


def _is_license_file(path_str: str) -> bool:
    upper = path_str.upper()
    return any(keyword in upper for keyword in LICENSE_KEYWORDS)


def _requirement_name(requirement: str) -> str | None:
    """Extract the distribution name from a Requires-Dist entry.

    Skips optional requirements (``; extra == "test"``), which are not
    installed for a normal build and therefore not bundled.
    """
    if "extra ==" in requirement:
        return None
    name = requirement.split(";", 1)[0].strip()
    for separator in ("[", "(", "<", ">", "=", "!", "~", " "):
        name = name.split(separator, 1)[0]
    return name.strip() or None


def _canonical(name: str) -> str:
    return name.lower().replace("_", "-").replace(".", "-")


def resolve_closure(roots: list[str]) -> list[str]:
    """Return the roots plus every runtime dependency, transitively.

    PyInstaller bundles the whole import graph, so the licence inventory
    has to cover it — not just the packages the source imports by name.
    """
    seen: dict[str, str] = {}
    queue = list(roots)

    while queue:
        name = queue.pop(0)
        key = _canonical(name)
        if key in seen:
            continue
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            seen[key] = name  # keep it, so it shows up as missing later
            continue
        seen[key] = dist.metadata["Name"] or name
        for requirement in dist.requires or []:
            dependency = _requirement_name(requirement)
            if dependency and _canonical(dependency) not in seen:
                queue.append(dependency)

    return sorted(seen.values(), key=str.lower)


def distribution_license(dist_name: str) -> str:
    """Best-effort licence string from a distribution's metadata."""
    try:
        meta = metadata.distribution(dist_name).metadata
    except metadata.PackageNotFoundError:
        return "NOT INSTALLED"
    expression = meta.get("License-Expression")
    if expression:
        return expression
    classifiers = [
        value.split("::")[-1].strip()
        for value in meta.get_all("Classifier") or []
        if value.startswith("License ::")
    ]
    if classifiers:
        return ", ".join(classifiers)
    declared = (meta.get("License") or "").strip()
    if declared:
        return declared.splitlines()[0][:80]
    return "UNKNOWN — check upstream"


def distribution_version(dist_name: str) -> str:
    try:
        return metadata.distribution(dist_name).version
    except metadata.PackageNotFoundError:
        return "-"


def _relative_target(parts: tuple[str, ...]) -> Path:
    """Strip the .dist-info/ and licenses/ prefixes from a metadata path."""
    if parts and parts[0].endswith((".dist-info", ".egg-info")):
        parts = parts[1:]
    if parts and parts[0].lower() == "licenses":
        parts = parts[1:]
    return Path(*parts) if parts else Path("LICENSE")


def copy_distribution_licenses(dist_name: str, dest_root: Path) -> int:
    """Copy every licence file of an installed distribution.

    Returns the number of files copied. Looks in the .dist-info metadata
    (where wheels record licence files), in the .dist-info directory
    itself (some build backends write the file but do not list it), and
    in the package directory — openslide-bin ships its component
    licences there.
    """
    copied = 0
    dest = dest_root / dist_name

    try:
        dist = metadata.distribution(dist_name)
    except metadata.PackageNotFoundError:
        return 0

    for entry in dist.files or []:
        if not _is_license_file(str(entry)):
            continue
        try:
            source = Path(dist.locate_file(entry))
        except Exception:
            continue
        if not source.is_file():
            continue
        target = dest / _relative_target(entry.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        copied += 1

    # Some wheels place a LICENSE next to METADATA without recording it in
    # RECORD; conda-installed packages often lose the record entirely.
    if not copied:
        info_dir = getattr(dist, "_path", None)
        if isinstance(info_dir, Path) and info_dir.is_dir():
            for source in info_dir.rglob("*"):
                if source.is_file() and _is_license_file(source.name):
                    target = dest / source.relative_to(info_dir)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target)
                    copied += 1

    package = LICENSE_PACKAGE_DIRS.get(dist_name)
    if package:
        spec = None
        try:
            spec = importlib.util.find_spec(package)
        except (ImportError, ValueError):
            pass
        if spec is not None and spec.origin:
            extra = Path(spec.origin).parent / "licenses"
            if extra.is_dir():
                shutil.copytree(extra, dest / "licenses", dirs_exist_ok=True)
                copied += sum(1 for p in extra.rglob("*") if p.is_file())

    return copied


def copy_manual_licenses(dist_name: str, dest_root: Path, project_root: Path) -> int:
    """Fall back to licenses-manual/<name>/ for packages whose wheel
    records no licence file at all.

    Returns the number of files copied. The directory name may be given
    either exactly as the distribution names itself or in canonical form
    (lower case, hyphens), so both ``typing_extensions`` and
    ``typing-extensions`` work.
    """
    base = project_root / MANUAL_LICENSE_DIRNAME
    for candidate in (base / dist_name, base / _canonical(dist_name)):
        if candidate.is_dir():
            shutil.copytree(candidate, dest_root / dist_name, dirs_exist_ok=True)
            return sum(1 for p in candidate.rglob("*") if p.is_file())
    return 0


def find_payload(dist: Path) -> Path:
    """Return the PyInstaller output: a one-file .exe or a one-folder dir.

    ``.app`` is deliberately absent — that is a macOS bundle and belongs to
    make_release_mac.py, which knows how to archive it without destroying
    its symbolic links.
    """
    for suffix in (".exe", ""):
        candidate = dist / f"{APP_NAME}{suffix}"
        if candidate.exists():
            return candidate
    raise FileNotFoundError(
        f"no PyInstaller output found in {dist} — expected "
        f"{APP_NAME}.exe or a {APP_NAME}/ directory. Run pyinstaller first."
    )


def strip_junk(root: Path) -> int:
    """Remove file-manager leftovers from the staging tree.

    Thumbs.db and desktop.ini come from Windows Explorer. .DS_Store and the
    AppleDouble ._<name> side-cars come from macOS and do turn up here when
    the project lives in a folder that is synchronised between both systems.
    """
    patterns = ("Thumbs.db", "desktop.ini", ".DS_Store", "._*")
    removed = 0
    for pattern in patterns:
        for junk in list(root.rglob(pattern)):
            try:
                if junk.is_file() or junk.is_symlink():
                    junk.unlink()
                    removed += 1
            except OSError:
                pass
    return removed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Assemble a GPL-compliant release archive."
    )
    parser.add_argument("--version", required=True, help="e.g. 1.1")
    parser.add_argument(
        "--platform-tag",
        default="win64",
        help="platform suffix for the archive name (default: win64)",
    )
    parser.add_argument(
        "--dist", default="dist", help="PyInstaller output directory"
    )
    parser.add_argument(
        "--out", default="release", help="where to place the archive"
    )
    parser.add_argument(
        "--project-root",
        default=".",
        help="directory holding LICENSE and THIRD-PARTY-LICENSES.md",
    )
    parser.add_argument(
        "--keep-staging",
        action="store_true",
        help="keep the uncompressed staging directory next to the archive",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="fail instead of warning when a licence text cannot be found",
    )
    parser.add_argument(
        "--flat",
        action="store_true",
        help="pack the files without the enclosing folder inside the archive "
             "(Windows Explorer then creates only one directory; note that "
             "'extract here' in other tools will scatter the files)",
    )
    args = parser.parse_args(argv)

    if sys.platform != "win32":
        print(
            "WARNING: this is the Windows build script but the platform is "
            f"{sys.platform}. The licence inventory must be generated in the "
            "environment the executable was built in; for a macOS bundle use "
            "make_release_mac.py.",
            file=sys.stderr,
        )

    root = Path(args.project_root).resolve()
    dist = Path(args.dist).resolve()
    out = Path(args.out).resolve()

    try:
        payload = find_payload(dist)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    stem = f"{APP_NAME}-{args.version}-{args.platform_tag}"
    staging = out / stem
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    # 1. the program itself
    print(f"copying {payload.name} — this takes a moment for a one-folder build")
    if payload.is_dir():
        shutil.copytree(payload, staging / APP_NAME)
    else:
        shutil.copy2(payload, staging / payload.name)
    print(f"added: {payload.name}")

    # 2. licence and documentation files
    missing_required = False
    for filename, archive_name, required in ROOT_FILES:
        source = root / filename
        if source.is_file():
            target = staging / archive_name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            print(f"added: {archive_name}")
        elif required:
            print(f"ERROR: required file missing: {source}", file=sys.stderr)
            missing_required = True
        else:
            print(f"note:  optional file not found, skipped: {filename}")

    if missing_required:
        print(
            "\nAborting: the archive would not satisfy GPL-3.0 §4.",
            file=sys.stderr,
        )
        shutil.rmtree(staging)
        return 1

    # 3. licence texts of the bundled third-party components
    licenses_dir = staging / "licenses"
    licenses_dir.mkdir()

    distributions = resolve_closure(ROOT_DISTRIBUTIONS)
    print(
        f"\nresolved {len(distributions)} distribution(s) "
        f"from {len(ROOT_DISTRIBUTIONS)} direct dependencies"
    )

    missing_licenses = []
    inventory = []
    for name in distributions:
        if distribution_version(name) == "-":
            # a distribution that is not installed cannot be in the bundle:
            # it comes from a dependency whose environment marker does not
            # apply to this build (e.g. python_version < "3.11")
            print(f"note:  {name} is not installed - not bundled, skipped")
            continue

        origin = "package"
        count = copy_distribution_licenses(name, licenses_dir)
        if not count:
            count = copy_manual_licenses(name, licenses_dir, root)
            origin = "manual" if count else "-"
        inventory.append(
            (name, distribution_version(name),
             distribution_license(name), count, origin)
        )
        if count:
            print(f"added: licenses/{name}/ ({count} file(s), {origin})")
        else:
            missing_licenses.append(name)

    # machine-generated inventory of what is actually in the bundle
    lines = [
        "# Bundled component inventory",
        "",
        f"Generated by make_release_windows.py for {APP_NAME} {args.version}.",
        "Licence texts are in the directories next to this file.",
        "",
        "`Source` is *package* when the licence text came from the installed",
        "distribution itself and *manual* when it was supplied from the",
        "project's `licenses-manual/` directory because the wheel ships none.",
        "",
        "| Component | Version | Licence (from package metadata) | Files | Source |",
        "|---|---|---|---|---|",
    ]
    for name, version, license_name, count, origin in inventory:
        note = str(count) if count else "**none found**"
        lines.append(
            f"| {name} | {version} | {license_name} | {note} | {origin} |"
        )
    lines.append("")
    (licenses_dir / "INVENTORY.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )
    print("added: licenses/INVENTORY.md")

    if missing_licenses:
        print(
            "\nWARNING: no licence files found for: "
            + ", ".join(missing_licenses)
            + "\nRun this script in the environment you built with. If a "
            "package genuinely ships no licence text, fetch it from the "
            "upstream project and place it in "
            f"{MANUAL_LICENSE_DIRNAME}/<name>/LICENSE in the project root; "
            "it is then included in every future release automatically.",
            file=sys.stderr,
        )
        if args.strict:
            print("Aborting because --strict was given.", file=sys.stderr)
            shutil.rmtree(staging)
            return 1

    # 4. zip it up
    removed = strip_junk(staging)
    if removed:
        print(f"note:  removed {removed} file-manager leftover(s) "
              "from the staging tree")

    print("\ncompressing — for a one-folder build this can take a few minutes")
    if args.flat:
        # contents only, no enclosing directory inside the archive
        archive = shutil.make_archive(
            base_name=str(out / stem), format="zip", root_dir=staging
        )
    else:
        archive = shutil.make_archive(
            base_name=str(out / stem), format="zip", root_dir=out, base_dir=stem
        )
    size_mb = Path(archive).stat().st_size / 1024 / 1024
    print(f"created: {archive} ({size_mb:.1f} MB)")

    if args.keep_staging:
        print(f"staging directory kept: {staging}")
    else:
        shutil.rmtree(staging, ignore_errors=True)
        print("staging directory removed (use --keep-staging to keep it)")

    print("Upload this archive as the release asset — not the bare .exe.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())