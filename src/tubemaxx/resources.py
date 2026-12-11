"""Locating bundled data files (hero artwork, icons) in every layout.

The same code runs from a source checkout, a Meson install under
``/usr`` and the bundled ``.deb``, so asset lookup checks each layout
in turn instead of hard-coding one path.
"""

from __future__ import annotations

import os
from pathlib import Path


def _candidate_asset_directories() -> list[Path]:
    package_directory = Path(__file__).resolve().parent
    candidates = []
    configured_directory = os.environ.get("TUBEMAXX_ASSETS_DIR")
    if configured_directory:
        candidates.append(Path(configured_directory))
    candidates.extend(
        [
            package_directory.parent.parent / "data",        # source checkout: src/ + data/
            package_directory.parent / "data",               # flat bundle
            Path("/usr/share/tubemaxx"),                     # Meson / .deb install
            Path("/usr/local/share/tubemaxx"),
            Path.home() / ".local" / "share" / "tubemaxx",
        ]
    )
    return candidates


def find_asset_file(file_name: str) -> Path | None:
    """Return the first existing bundled file with this name, if any."""
    for asset_directory in _candidate_asset_directories():
        candidate_path = asset_directory / file_name
        if candidate_path.is_file():
            return candidate_path
    return None


def hero_image_path() -> Path | None:
    """The big illustration on the home screen (original ``hero.svg``)."""
    return find_asset_file("hero.svg")
