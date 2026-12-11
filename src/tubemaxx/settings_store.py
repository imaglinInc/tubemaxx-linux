"""Persisting the user's theme and download-folder choices.

The web version kept these in ``localStorage`` and the old desktop shell
kept them behind native commands.  The GTK4 app simply stores one small
JSON file in the standard XDG config directory::

    ~/.config/tubemaxx/settings.json
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from tubemaxx.themes import DEFAULT_DARK_THEME_ID, DEFAULT_LIGHT_THEME_ID, find_theme

# The three ways a finished file can be saved (Settings screen).
SAVE_MODE_DEFAULT = "default"    # straight into ~/Downloads
SAVE_MODE_FOLDER = "folder"      # straight into a folder the user picked
SAVE_MODE_ASK = "ask"            # a save dialog opens on every save
ALL_SAVE_MODES = (SAVE_MODE_DEFAULT, SAVE_MODE_FOLDER, SAVE_MODE_ASK)


@dataclass
class UserSettings:
    """Everything remembered between launches."""

    theme_id: str = DEFAULT_LIGHT_THEME_ID
    save_mode: str = SAVE_MODE_DEFAULT
    download_folder: str | None = None


def settings_file_path() -> Path:
    """Where the settings JSON lives (honours ``XDG_CONFIG_HOME``)."""
    config_home = os.environ.get("XDG_CONFIG_HOME")
    config_directory = Path(config_home) if config_home else Path.home() / ".config"
    return config_directory / "tubemaxx" / "settings.json"


def default_download_directory() -> Path:
    """The user's Downloads folder (honours ``XDG_DOWNLOAD_DIR``)."""
    configured = os.environ.get("XDG_DOWNLOAD_DIR")
    return Path(configured) if configured else Path.home() / "Downloads"


def load_user_settings(system_prefers_dark: bool = False) -> UserSettings:
    """Read saved settings, falling back to sensible defaults."""
    settings = UserSettings(
        theme_id=DEFAULT_DARK_THEME_ID if system_prefers_dark else DEFAULT_LIGHT_THEME_ID
    )
    try:
        saved_values = json.loads(settings_file_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return settings
    if not isinstance(saved_values, dict):
        return settings

    saved_theme_id = saved_values.get("theme_id")
    if isinstance(saved_theme_id, str):
        settings.theme_id = find_theme(saved_theme_id).theme_id
    if saved_values.get("save_mode") in ALL_SAVE_MODES:
        settings.save_mode = saved_values["save_mode"]
    saved_folder = saved_values.get("download_folder")
    if isinstance(saved_folder, str) and saved_folder:
        settings.download_folder = saved_folder
    return settings


def save_user_settings(settings: UserSettings) -> None:
    """Write settings to disk; a failure here must never crash the app."""
    file_path = settings_file_path()
    try:
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(
            json.dumps(
                {
                    "theme_id": settings.theme_id,
                    "save_mode": settings.save_mode,
                    "download_folder": settings.download_folder,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    except OSError:
        pass
