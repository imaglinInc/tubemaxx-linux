"""Detection of the external media tools (yt-dlp and FFmpeg)."""

import os
import re
import shutil
import subprocess

from pydantic import BaseModel

from tubemaxx_backend.config import Settings

_FFMPEG_VERSION = re.compile(r"ffmpeg version (\S+)", re.IGNORECASE)
_FFPROBE_VERSION = re.compile(r"ffprobe version (\S+)", re.IGNORECASE)
_MAX_VERSION_LENGTH = 100

# FFmpeg and FFprobe only accept the single-dash form; yt-dlp uses the double dash.
_VERSION_FLAGS = {
    "yt-dlp": "--version",
    "ffmpeg": "-version",
    "ffprobe": "-version",
}


class ToolStatus(BaseModel):
    """Availability of a single external tool.

    Only the version string is reported; executable paths and raw process
    output are intentionally never returned to clients.
    """

    available: bool
    version: str | None = None
    error: str | None = None


class ToolsStatus(BaseModel):
    """Availability of every tool required by the media pipeline."""

    ytdlp: ToolStatus
    ffmpeg: ToolStatus
    ffprobe: ToolStatus

    @property
    def ready(self) -> bool:
        """Whether the tools needed to download and convert media are present."""
        return self.ytdlp.available and self.ffmpeg.available


class MediaToolVerificationError(RuntimeError):
    """A production media tool is missing or is not an approved version."""


def _approved_version_set(values: list[str]) -> set[str]:
    return {value.strip() for value in values if value.strip()}


def validate_production_tools(settings: Settings, tools: ToolsStatus) -> None:
    """Fail production startup unless FFmpeg and FFprobe are explicitly approved.

    The repository does not ship a safe minimum or a default approved version.
    An operator must verify the exact detected version strings against the
    vendor/security advisories for the deployed build and place them in
    ``TUBEMAX_FFMPEG_APPROVED_VERSIONS`` / ``TUBEMAX_FFPROBE_APPROVED_VERSIONS``.
    See https://ffmpeg.org/security.html and the distribution's advisory tracker.
    Development and test retain the previous degraded-tool behavior.
    """
    if settings.environment != "production":
        return

    checks = (
        (
            "ffmpeg",
            tools.ffmpeg,
            settings.ffmpeg_approved_versions,
            "TUBEMAX_FFMPEG_APPROVED_VERSIONS",
        ),
        (
            "ffprobe",
            tools.ffprobe,
            settings.ffprobe_approved_versions,
            "TUBEMAX_FFPROBE_APPROVED_VERSIONS",
        ),
    )
    for name, status, approved_values, env_name in checks:
        approved = _approved_version_set(approved_values)
        if not approved:
            raise MediaToolVerificationError(
                f"production requires {env_name} with the exact verified "
                f"{name} version; no version is approved by default"
            )
        if not status.available or not status.version:
            detail = status.error or "no version detected"
            raise MediaToolVerificationError(
                f"production {name} is not available or its version could not "
                f"be verified ({detail})"
            )
        if status.version not in approved:
            raise MediaToolVerificationError(
                f"production {name} version {status.version!r} is not approved; "
                f"verify the deployed build and update {env_name}"
            )


def _parse_version(tool: str, output: str) -> str | None:
    """Extract a short version string from a tool's version output."""
    text = output.strip()
    if not text:
        return None

    pattern = {"ffmpeg": _FFMPEG_VERSION, "ffprobe": _FFPROBE_VERSION}.get(tool)
    if pattern is not None:
        match = pattern.search(text)
        if match is None:
            return None
        return match.group(1)[:_MAX_VERSION_LENGTH]

    first_line = text.splitlines()[0].strip()
    return first_line[:_MAX_VERSION_LENGTH] or None


def _probe(tool: str, executable: str, timeout: float) -> ToolStatus:
    """Run ``<tool> --version`` and return its availability and version."""
    resolved = shutil.which(executable)
    if resolved is None:
        return ToolStatus(available=False, error="not_found")

    kwargs: dict[str, object] = {}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

    try:
        completed = subprocess.run(
            [resolved, _VERSION_FLAGS[tool]],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            **kwargs,
        )
    except subprocess.TimeoutExpired:
        return ToolStatus(available=False, error="timeout")
    except PermissionError:
        return ToolStatus(available=False, error="permission_denied")
    except OSError:
        return ToolStatus(available=False, error="execution_failed")

    if completed.returncode != 0:
        return ToolStatus(available=False, error="execution_failed")

    version = _parse_version(tool, f"{completed.stdout}\n{completed.stderr}")
    if version is None:
        return ToolStatus(available=False, error="unrecognized_output")

    return ToolStatus(available=True, version=version)


def detect_tools(settings: Settings) -> ToolsStatus:
    """Detect all media tools using the configured executable names or paths."""
    return ToolsStatus(
        ytdlp=_probe("yt-dlp", settings.ytdlp_path, settings.tool_timeout_seconds),
        ffmpeg=_probe("ffmpeg", settings.ffmpeg_path, settings.tool_timeout_seconds),
        ffprobe=_probe("ffprobe", settings.ffprobe_path, settings.tool_timeout_seconds),
    )
