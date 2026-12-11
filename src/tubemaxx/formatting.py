"""Human-readable formatting helpers.

Every function here is a direct port of the formatting helpers that lived
at the top of the original ``App.jsx``, so the GTK4 UI shows exactly the
same text (``1:05``, ``1.2M views``, ``~52.8 MB``, ``3m 20s left``…).
"""

from __future__ import annotations

import math
from datetime import date


def format_duration(total_seconds: float | None) -> str | None:
    """``3725`` -> ``"1:02:05"``, ``65`` -> ``"1:05"``."""
    if total_seconds is None or not math.isfinite(total_seconds):
        return None
    whole_seconds = round(total_seconds)
    hours, remainder = divmod(whole_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


def _trim_number(value: float) -> str:
    if value >= 100:
        return str(round(value))
    return f"{value:.1f}".removesuffix(".0")


def format_view_count(view_count: int | None) -> str | None:
    """``1234567`` -> ``"1.2M views"``."""
    if view_count is None:
        return None
    if view_count >= 1_000_000_000:
        return f"{_trim_number(view_count / 1_000_000_000)}B views"
    if view_count >= 1_000_000:
        return f"{_trim_number(view_count / 1_000_000)}M views"
    if view_count >= 1_000:
        return f"{_trim_number(view_count / 1_000)}K views"
    return f"{view_count} views"


def format_upload_age(upload_date: str | None) -> str | None:
    """``"2026-11-01"`` -> ``"1 month ago"`` (relative to today)."""
    if not upload_date:
        return None
    try:
        uploaded_on = date.fromisoformat(upload_date)
    except ValueError:
        return None
    days_ago = (date.today() - uploaded_on).days
    if days_ago < 1:
        return "today"
    if days_ago < 30:
        return f"{days_ago} day{'s' if days_ago != 1 else ''} ago"
    if days_ago < 365:
        months_ago = max(1, days_ago // 30)
        return f"{months_ago} month{'s' if months_ago != 1 else ''} ago"
    years_ago = days_ago // 365
    return f"{years_ago} year{'s' if years_ago != 1 else ''} ago"


def format_file_size(size_bytes: float | None) -> str | None:
    """``55364813`` -> ``"52.8 MB"``."""
    if size_bytes is None or not math.isfinite(size_bytes):
        return None
    if size_bytes >= 1024 ** 3:
        return f"{size_bytes / 1024 ** 3:.2f} GB"
    if size_bytes >= 1024 ** 2:
        return f"{size_bytes / 1024 ** 2:.1f} MB"
    if size_bytes >= 1024:
        return f"{round(size_bytes / 1024)} KB"
    return f"{int(size_bytes)} B"


def format_download_speed(bytes_per_second: float | None) -> str | None:
    if bytes_per_second is None or bytes_per_second <= 0:
        return None
    return f"{format_file_size(bytes_per_second)}/s"


def format_time_remaining(eta_seconds: float | None) -> str | None:
    """``200`` -> ``"3m 20s left"``."""
    if eta_seconds is None or not math.isfinite(eta_seconds) or eta_seconds < 0:
        return None
    if eta_seconds < 60:
        return f"{math.ceil(eta_seconds)}s left"
    minutes = int(eta_seconds // 60)
    seconds = math.ceil(eta_seconds % 60)
    return f"{minutes}m {seconds}s left" if seconds > 0 else f"{minutes}m left"


def resolution_labels(height: int) -> tuple[str, str | None, str]:
    """Return ``(main, sub, short)`` labels, e.g. ``("2160p", "4K", "4K")``."""
    known_resolutions = {
        4320: ("4320p", "8K", "8K"),
        2160: ("2160p", "4K", "4K"),
        1440: ("1440p", "2K", "2K"),
        1080: ("1080p", "FHD", "1080p"),
        720: ("720p", "HD", "720p"),
        480: ("480p", "SD", "480p"),
    }
    return known_resolutions.get(height, (f"{height}p", None, f"{height}p"))


def bitrate_description(bitrate_kbps: int) -> str | None:
    """Small caption under an audio-quality chip, e.g. ``"Best Quality"``."""
    return {
        320: "Best Quality",
        256: "High",
        192: "Standard",
        128: "Small Size",
    }.get(bitrate_kbps)


def job_status_text(status: str, can_be_saved: bool = False) -> str:
    """Status line shown on a download card, e.g. ``"Downloading…"``."""
    if status == "completed":
        return "Ready to save" if can_be_saved else "Completed"
    return {
        "failed": "Failed",
        "cancelled": "Cancelled",
        "queued": "Queued…",
        "analyzing": "Analyzing…",
        "preparing": "Preparing…",
        "processing": "Processing…",
        "converting": "Processing…",
        "finalizing": "Finishing…",
        "downloading": "Downloading…",
    }.get(status, "Working…")
