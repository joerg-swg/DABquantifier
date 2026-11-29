# -*- coding: utf-8 -*-
#
# make_release_mac.py — assemble a GPL-compliant DABquantifier release archive (macOS)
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

"""Bundle the macOS PyInstaller output together with all required licence files.

This is the macOS counterpart of ``make_release_flat.py``. The licence
resolution is identical; everything that differs is a macOS speciality:

* PyInstaller writes an **app bundle** ``dist/DABquantifier.app`` next to the
  plain one-folder directory ``dist/DABquantifier``. The bundle is what users
  double-click, so it is preferred.
* An app bundle contains **symbolic links** (``Python.framework/Versions/
  Current``, the links in ``Contents/MacOS``). Both ``shutil.copytree`` with
  its default settings and ``shutil.make_archive`` silently dereference
  them — the bundle then no longer starts and its code signature is void.
  This script therefore copies with ``symlinks=True`` and archives with
  Apple's ``ditto``, which is the tool Apple's own notarisation
  documentation prescribes.
* The archive name carries the CPU architecture, because an arm64 build does
  not run on an Intel Mac and vice versa.

Run it after PyInstaller:

    pyinstaller DABquantifier_mac.spec
    python make_release_mac.py --version 1.5 --strict

Result:

    release/DABquantifier-1.5-macos-arm64.zip
        DABquantifier.app/        (the app bundle, symlinks intact)
        LICENSE
        THIRD-PARTY-LICENSES.md
        README.md
        licenses/INVENTORY.md
        licenses/openslide-bin/...
        licenses/matplotlib/...

Packages whose wheel records no licence file at all are picked up from
``licenses-manual/<distribution name>/`` in the project root. Put the upstream
licence text there once; it is then copied into every release automatically.

GPL-3.0 §4 requires that every recipient of the program receives a copy of the
licence *with the program*. A bare .app on a release page does not do that.
"""

from __future__ import annotations

import argparse
import importlib.metadata as metadata
import importlib.util
import os
import platform
import plistlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

APP_NAME = "DABquantifier"

# The spec that drives the macOS build. Windows uses its own file, so the two
# must not share a name: shipping the wrong one would publish a build
# configuration that does not describe the binary next to it.
SPEC_FILE = "DABquantifier_mac.spec"

# Files copied from the project root into the archive.
# (path in the project, path inside the archive, required?)
# The target may contain subdirectories; they are created as needed.
# Windows_protection.png is deliberately absent — it documents the Windows
# SmartScreen dialog and has no meaning on macOS.
ROOT_FILES = [
    ("LICENSE", "LICENSE", True),
    ("THIRD-PARTY-LICENSES.md", "THIRD-PARTY-LICENSES.md", True),
    ("THIRD-PARTY-LICENSES.pdf", "THIRD-PARTY-LICENSES.pdf", False),
    ("README.md", "README.md", False),
    ("README.pdf", "README.pdf", False),
    ("graphical_readme_mac.png", "graphical_readme_mac.png", False),
    ("graphical_readme.png", "graphical_readme.png", False),
    ("Windows_protection.png", "Windows_protection.png", False),
    # GPL-3.0 section 6 asks for the complete corresponding source. The spec
    # file is the build configuration, so it travels with the binary — and it
    # has to be the one this build actually came from.
    (SPEC_FILE, SPEC_FILE, True),
    # add the macOS Gatekeeper screenshot here once it exists, e.g.
    # ("macOS_gatekeeper.png", "macOS_gatekeeper.png", False),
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

DITTO = "/usr/bin/ditto"

# --norsrc    do not preserve resource forks and HFS meta-data
# --noextattr do not preserve extended attributes
# --noqtn     do not preserve the quarantine flag
DITTO_CLEAN_FLAGS = ["--norsrc", "--noextattr", "--noqtn"]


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


# ---------------------------------------------------------------------------
# macOS specifics
# ---------------------------------------------------------------------------

def find_payload(dist: Path, allow_plain_dir: bool = False) -> Path:
    """Return the PyInstaller output.

    A windowed build writes BOTH ``dist/DABquantifier.app`` and the plain
    one-folder directory ``dist/DABquantifier``. The bundle is what users
    double-click and what the README describes, so the bare directory is
    not an equivalent substitute — it is what you get when the BUNDLE()
    step of the spec did not run. Falling back to it silently would ship a
    release that cannot be started the documented way, so this refuses
    unless --allow-plain-dir says otherwise.
    """
    bundle = dist / f"{APP_NAME}.app"
    if bundle.exists():
        return bundle

    plain = dist / APP_NAME
    if plain.is_dir():
        if allow_plain_dir:
            print(
                f"WARNING: {bundle} does not exist — shipping the plain "
                f"directory {plain.name}/ because --allow-plain-dir was given.",
                file=sys.stderr,
            )
            return plain
        raise FileNotFoundError(
            f"{bundle} does not exist, only the plain directory {plain}.\n"
            "       PyInstaller did not produce an app bundle. Check the end "
            "of the build log\n"
            "       for an error in the BUNDLE() step and make sure the spec "
            "still contains it.\n"
            "       Pass --allow-plain-dir to package the directory anyway."
        )

    raise FileNotFoundError(
        f"no PyInstaller output found in {dist} — expected "
        f"{APP_NAME}.app or a {APP_NAME}/ directory. Run pyinstaller first."
    )


def detect_arch(payload: Path) -> str:
    """Architecture suffix for the archive name.

    Asks ``lipo`` about the real executable first, so a universal2 build is
    labelled as such instead of being named after the build machine. Falls
    back to the interpreter's own architecture.
    """
    binary = payload
    if payload.is_dir():
        candidate = payload / "Contents" / "MacOS" / APP_NAME
        if candidate.is_file():
            binary = candidate
        else:
            binary = None

    if binary is not None and binary.is_file():
        try:
            result = subprocess.run(
                ["lipo", "-archs", str(binary)],
                capture_output=True, text=True, check=True,
            )
            archs = result.stdout.split()
            if len(archs) > 1:
                return "universal2"
            if archs:
                return archs[0]
        except (OSError, subprocess.CalledProcessError):
            pass

    return platform.machine() or "unknown"


def clear_xattrs(root: Path) -> bool:
    """Strip extended attributes from the staging tree with /usr/bin/xattr.

    Python's os.listxattr/os.removexattr exist on Linux only — on macOS the
    CPython build does not provide them at all, so a pure-Python attempt is
    a silent no-op on exactly the platform where it is needed. The command
    line tool is always present on macOS.

    This is a second line of defence; ditto is already told not to store the
    attributes (see make_zip). The originals are untouched, only the staged
    copies are cleaned.
    """
    xattr = Path("/usr/bin/xattr")
    if not xattr.is_file():
        return False
    try:
        subprocess.run([str(xattr), "-c", "-r", str(root)],
                       capture_output=True, check=True)
        return True
    except (OSError, subprocess.CalledProcessError):
        return False


def strip_mac_junk(root: Path) -> int:
    """Remove Finder leftovers from the staging tree.

    .DS_Store holds folder view settings. ._<name> files are AppleDouble
    side-cars carrying resource forks and extended attributes; they are
    invisible on macOS but show up as clutter when the archive is unpacked
    on Windows or Linux.
    """
    removed = 0
    for junk in list(root.rglob(".DS_Store")) + list(root.rglob("._*")):
        try:
            if junk.is_file() or junk.is_symlink():
                junk.unlink()
                removed += 1
        except OSError:
            pass
    return removed


MACHO_SUFFIXES = (".dylib", ".so")
_MINOS = re.compile(r"^\s*(?:minos|version)\s+(\d+(?:\.\d+)*)\s*$")


def _as_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def detect_min_macos(app: Path) -> tuple[str, Path] | None:
    """Highest macOS version any Mach-O file in the bundle demands.

    Launch Services refuses to start the application when a single bundled
    library was linked against a newer SDK than the running system, even if
    Info.plist carries no LSMinimumSystemVersion at all. The effective floor
    is therefore the maximum over every binary, not the main executable
    alone — and that is the number that belongs in the README.
    """
    binaries: list[Path] = []
    main = app / "Contents" / "MacOS" / APP_NAME
    if main.is_file():
        binaries.append(main)
    for path in app.rglob("*"):
        if path.is_symlink() or not path.is_file():
            continue
        if path.suffix in MACHO_SUFFIXES:
            binaries.append(path)

    highest: tuple[str, Path] | None = None
    for binary in binaries:
        try:
            output = subprocess.run(
                ["otool", "-l", str(binary)],
                capture_output=True, text=True, check=True,
            ).stdout
        except (OSError, subprocess.CalledProcessError):
            continue
        relevant = False
        for line in output.splitlines():
            stripped = line.strip()
            if stripped.startswith("cmd "):
                relevant = stripped in (
                    "cmd LC_BUILD_VERSION", "cmd LC_VERSION_MIN_MACOSX"
                )
                continue
            if not relevant:
                continue
            match = _MINOS.match(line)
            if match:
                value = match.group(1)
                if highest is None or _as_tuple(value) > _as_tuple(highest[0]):
                    highest = (value, binary)
                relevant = False
    return highest


def check_bundle_version(app: Path, version: str) -> None:
    """Compare the version in Info.plist with the one given on the command line."""
    plist_path = app / "Contents" / "Info.plist"
    if not plist_path.is_file():
        return
    try:
        with plist_path.open("rb") as handle:
            plist = plistlib.load(handle)
    except Exception as exc:
        print(f"note:  Info.plist not readable ({exc})")
        return

    short = plist.get("CFBundleShortVersionString")
    if short == version:
        print(f"note:  Info.plist reports version {short}")
        return

    print(
        f"WARNING: Info.plist reports version {short!r}, but this release is "
        f"{version!r}.\n"
        f"         Finder shows that number under 'Get Info'. Set it in "
        f"{SPEC_FILE}, in the\n"
        f"         BUNDLE() call:\n"
        f"             version='{version}',\n"
        f"         or explicitly:\n"
        f"             info_plist={{'CFBundleShortVersionString': '{version}',\n"
        f"                          'CFBundleVersion': '{version}'}},",
        file=sys.stderr,
    )


def make_zip(staging: Path, archive: Path, flat: bool) -> bool:
    """Archive the staging directory.

    Uses ``ditto``, which preserves symbolic links, file modes and bundle
    structure. ``shutil.make_archive`` does not: it turns a symlink into an
    empty directory, which breaks an app bundle and voids its signature.

    Returns True when ditto was used.
    """
    if archive.exists():
        archive.unlink()

    if Path(DITTO).is_file():
        # A zip entry cannot hold resource forks, Finder information or the
        # quarantine flag. Left to itself, ditto writes them into an
        # AppleDouble side-car: ._<name> next to every file, or a parallel
        # __MACOSX/ tree with --sequesterRsrc. Both are invisible on macOS
        # and look like duplicated, broken files on Windows. These three
        # switches tell ditto not to carry the metadata in the first place;
        # the code signature is unaffected, as it lives in _CodeSignature
        # and inside the Mach-O files.
        base = [DITTO, "-c", "-k"]
        if not flat:
            base.append("--keepParent")
        tail = [str(staging), str(archive)]

        try:
            subprocess.run(base + DITTO_CLEAN_FLAGS + tail,
                           check=True, capture_output=True)
        except subprocess.CalledProcessError as exc:
            message = (exc.stderr or b"").decode("utf-8", "replace")
            print(f"note:  ditto rejected {' '.join(DITTO_CLEAN_FLAGS)} "
                  f"({message.strip() or 'unknown option'}) — retrying "
                  "without them", file=sys.stderr)
            if archive.exists():
                archive.unlink()
            subprocess.run(base + tail, check=True)
        return True

    print(
        "WARNING: /usr/bin/ditto not found — falling back to shutil.\n"
        "         Symbolic links inside an .app bundle will NOT survive this;\n"
        "         the bundle may fail to start and its code signature will be\n"
        "         void. Run this script on macOS.",
        file=sys.stderr,
    )
    base = str(archive.with_suffix(""))
    if flat:
        shutil.make_archive(base, "zip", root_dir=staging)
    else:
        shutil.make_archive(
            base, "zip", root_dir=staging.parent, base_dir=staging.name
        )
    return False


def verify_signature(app: Path) -> None:
    """Report the code-signing status of the bundle, if any."""
    if not app.name.endswith(".app"):
        return
    try:
        result = subprocess.run(
            ["codesign", "--verify", "--deep", "--strict", str(app)],
            capture_output=True, text=True,
        )
    except OSError:
        return
    if result.returncode == 0:
        print("note:  code signature verifies")
    else:
        detail = (result.stderr or "").strip().splitlines()
        first = detail[0] if detail else "not signed"
        print(f"note:  code signature not valid ({first}) — "
              "users will see the Gatekeeper dialog")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Assemble a GPL-compliant macOS release archive."
    )
    parser.add_argument("--version", required=True, help="e.g. 1.5")
    parser.add_argument(
        "--platform-tag",
        default=None,
        help="platform suffix for the archive name "
             "(default: macos-<arch>, detected from the build)",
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
             "(note that 'extract here' will then scatter the files)",
    )
    parser.add_argument(
        "--allow-plain-dir",
        action="store_true",
        help="package dist/%s/ when no app bundle was built (not for a "
             "public release — the README describes the bundle)" % APP_NAME,
    )
    args = parser.parse_args(argv)

    if sys.platform != "darwin":
        print(
            "WARNING: this is the macOS build script but the platform is "
            f"{sys.platform}. The licence inventory must be generated in the "
            "environment the bundle was built in.",
            file=sys.stderr,
        )

    root = Path(args.project_root).resolve()
    dist = Path(args.dist).resolve()
    out = Path(args.out).resolve()

    try:
        payload = find_payload(dist, args.allow_plain_dir)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    platform_tag = args.platform_tag or f"macos-{detect_arch(payload)}"
    stem = f"{APP_NAME}-{args.version}-{platform_tag}"
    staging = out / stem
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    # 1. the program itself
    print(f"copying {payload.name} — this takes a moment for an app bundle")
    if payload.is_dir():
        # symlinks=True is essential: an .app bundle contains symbolic links,
        # and copying them as real files breaks the bundle and its signature.
        shutil.copytree(payload, staging / payload.name, symlinks=True)
    else:
        shutil.copy2(payload, staging / payload.name)
        os.chmod(staging / payload.name, 0o755)
    print(f"added: {payload.name}")
    check_bundle_version(staging / payload.name, args.version)

    minimum = detect_min_macos(staging / payload.name)
    if minimum:
        print(f"note:  requires macOS {minimum[0]} or later "
              f"(highest minos: {minimum[1].name})")
    else:
        print("note:  could not determine the minimum macOS version")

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
        f"Generated by make_release_mac.py for {APP_NAME} {args.version} "
        f"({platform_tag}).",
        (f"Requires macOS {minimum[0]} or later." if minimum else
         "Minimum macOS version could not be determined."),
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
    removed = strip_mac_junk(staging)
    if removed:
        print(f"note:  removed {removed} Finder leftover(s) from the staging tree")

    if clear_xattrs(staging):
        print("note:  extended attributes cleared with xattr -cr")
    else:
        print("note:  xattr not available — relying on the ditto switches")

    # the signature is checked on the staged copy, after the attributes were
    # cleared, so a problem shows up here and not on a user's machine
    verify_signature(staging / payload.name)

    print("\ncompressing with ditto (no resource forks, no extended "
          "attributes) — this can take a few minutes")
    archive = out / f"{stem}.zip"
    try:
        used_ditto = make_zip(staging, archive, args.flat)
    except subprocess.CalledProcessError as exc:
        print(f"error: ditto failed with exit code {exc.returncode}",
              file=sys.stderr)
        return 1

    size_mb = archive.stat().st_size / 1024 / 1024
    tool = "ditto" if used_ditto else "shutil (symlinks lost!)"
    print(f"created: {archive} ({size_mb:.1f} MB, {tool})")

    if args.keep_staging:
        print(f"staging directory kept: {staging}")
    else:
        shutil.rmtree(staging, ignore_errors=True)
        print("staging directory removed (use --keep-staging to keep it)")

    print("Upload this archive as the release asset — not the bare .app.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
