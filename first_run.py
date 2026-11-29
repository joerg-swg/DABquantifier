# -*- coding: utf-8 -*-
#
# first_run.py — remember whether the legal notice has already been shown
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

"""Show the startup legal notice, with a "do not show again" checkbox.

A tiny JSON file in the per-user configuration directory records which
program version the user has already acknowledged. The notice reappears
after an update, which is what you want: the version the user agreed to
is documented, and a changed disclaimer is seen again.

The module never raises. If the settings file cannot be read or written
(read-only home directory, roaming profile problems, permission errors),
``should_show_startup_notice`` returns True and the notice is shown --
failing towards showing it, never towards hiding it. If tkinter is
unavailable, the notice is printed to stdout instead.

Usage
-----
The whole sequence in one call, from the main GUI module::

    from first_run import run_startup_notice

    run_startup_notice(NOTICE_TEXT, software_version, parent=root,
                       title=f'{PROGRAM_NAME} {software_version}')

The pieces separately, if you want to control the order yourself::

    from first_run import (should_show_startup_notice,
                           show_startup_notice, mark_notice_shown)

    if should_show_startup_notice(software_version):
        if show_startup_notice(NOTICE_TEXT, parent=root):
            mark_notice_shown(software_version)

tkinter is imported inside the dialog function only, so this module can
also be imported by the worker and executor subprocesses, which run
without Tk.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

APP_NAME = "DABquantifier"
SETTINGS_FILENAME = "settings.json"
ACK_KEY = "legal_notice_acknowledged_version"


def config_dir() -> Path:
    """Return the per-user configuration directory for this application.

    Windows : %LOCALAPPDATA%\\DABquantifier
    macOS   : ~/Library/Application Support/DABquantifier
    Linux   : $XDG_CONFIG_HOME/DABquantifier or ~/.config/DABquantifier

    Never put this next to the executable: under "C:\\Program Files"
    the application directory is not writable for ordinary users, and a
    portable install would share the setting between users.
    """
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")
    return Path(base) / APP_NAME


def settings_path() -> Path:
    return config_dir() / SETTINGS_FILENAME


def load_settings() -> dict:
    """Return the stored settings, or an empty dict on any problem."""
    try:
        with settings_path().open(encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(data: dict) -> bool:
    """Write the settings atomically. Return True on success."""
    target = settings_path()
    tmp = target.with_suffix(target.suffix + ".tmp")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tmp.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, target)  # atomic on Windows and POSIX
        return True
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        return False


def should_show_startup_notice(version: str) -> bool:
    """True if this user has not yet acknowledged the notice for *version*."""
    return load_settings().get(ACK_KEY) != version


def mark_notice_shown(version: str) -> bool:
    """Record that the user has seen the notice for *version*."""
    data = load_settings()
    data[ACK_KEY] = version
    return save_settings(data)


def reset_notice() -> bool:
    """Forget the acknowledgement, so the notice is shown again.

    Handy for testing and for a "show legal notice at startup again"
    menu entry.
    """
    data = load_settings()
    data.pop(ACK_KEY, None)
    return save_settings(data)


# ---------------------------------------------------------------------
# The dialog
# ---------------------------------------------------------------------

def show_startup_notice(
    text: str,
    parent=None,
    title: str = APP_NAME,
    checkbox_label: str = "Do not show this notice again",
    button_label: str = "OK",
    default_checked: bool = False,
    width: int = 78,
    height: int = 20,
) -> bool:
    """Show the notice modally. Return True if the box was ticked.

    The text sits in a read-only, scrollable widget, so a long licence
    notice stays readable on a small screen. The dialog cannot be
    dismissed without pressing the button: closing it with the window
    manager behaves exactly like pressing it, keeping whatever state the
    checkbox is in.

    *parent* should be the application's Tk root when there is one. If it
    is None a temporary root is created and destroyed again. If tkinter
    is unavailable the text is printed to stdout and False is returned,
    so the notice is shown again on the next start.
    """
    try:
        import tkinter as tk
        from tkinter import ttk
    except Exception:
        print(text, flush=True)
        return False

    own_root = None
    if parent is None:
        try:
            own_root = tk.Tk()
            own_root.withdraw()
            parent = own_root
        except Exception:
            print(text, flush=True)
            return False

    result = {"suppress": bool(default_checked)}

    try:
        dialog = tk.Toplevel(parent)
        dialog.title(title)
        dialog.resizable(True, True)

        frame = ttk.Frame(dialog, padding=12)
        frame.pack(fill="both", expand=True)

        body = tk.Text(frame, wrap="word", width=width, height=height,
                       borderwidth=1, relief="solid")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=body.yview)
        body.configure(yscrollcommand=scroll.set)
        body.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        body.insert("1.0", text)
        body.configure(state="disabled")

        suppress_var = tk.BooleanVar(value=bool(default_checked))
        check = ttk.Checkbutton(frame, text=checkbox_label, variable=suppress_var)
        check.grid(row=1, column=0, columnspan=2, sticky="w", pady=(10, 0))

        def close() -> None:
            result["suppress"] = bool(suppress_var.get())
            try:
                dialog.grab_release()
            except Exception:
                pass
            dialog.destroy()

        button = ttk.Button(frame, text=button_label, command=close, default="active")
        button.grid(row=2, column=0, columnspan=2, pady=(10, 0))

        dialog.protocol("WM_DELETE_WINDOW", close)
        dialog.bind("<Return>", lambda _event: close())

        # centre on the parent window, or on the screen when it is hidden
        dialog.update_idletasks()
        w, h = dialog.winfo_width(), dialog.winfo_height()
        try:
            px, py = parent.winfo_rootx(), parent.winfo_rooty()
            pw, ph = parent.winfo_width(), parent.winfo_height()
            if pw <= 1 or ph <= 1:
                raise ValueError
            x = px + (pw - w) // 2
            y = py + (ph - h) // 3
        except Exception:
            x = (dialog.winfo_screenwidth() - w) // 2
            y = (dialog.winfo_screenheight() - h) // 3
        dialog.geometry(f"+{max(0, x)}+{max(0, y)}")

        dialog.transient(parent)
        button.focus_set()
        dialog.grab_set()
        parent.wait_window(dialog)
    except Exception:
        # never let a display problem stop the program from starting
        print(text, flush=True)
        return False
    finally:
        if own_root is not None:
            try:
                own_root.destroy()
            except Exception:
                pass

    return result["suppress"]


def run_startup_notice(
    text: str,
    version: str,
    parent=None,
    title: str | None = None,
    **kwargs,
) -> None:
    """Show the notice if it has not been acknowledged, and remember the
    user's choice.

    Does nothing when the user has already ticked the box for exactly
    this *version*.
    """
    if not should_show_startup_notice(version):
        return
    if show_startup_notice(text, parent=parent,
                           title=title or f"{APP_NAME} {version}", **kwargs):
        mark_notice_shown(version)