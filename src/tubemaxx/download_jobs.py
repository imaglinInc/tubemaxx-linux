"""Download-job normalisation and start/refresh/cancel helpers.

Ported from the job half of the original ``spaceApi.js`` plus the
``mergeJobSnapshot`` rule from ``jobStatus.js``: a stale poll response
must never move a finished job backwards.
"""

from __future__ import annotations

from typing import Any

from tubemaxx.backend_client import TubeMaxxBackendClient
from tubemaxx.models import TERMINAL_JOB_STATUSES, DownloadJob


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _as_number(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _as_int(value: Any) -> int | None:
    number = _as_number(value)
    return int(number) if number is not None else None


def normalize_download_job(
    raw_job: dict[str, Any], known_job_details: DownloadJob | None = None
) -> DownloadJob:
    """Backend job JSON -> ``DownloadJob``.

    ``known_job_details`` carries what the UI already knows (title,
    thumbnail, chosen quality…) for fields the backend may omit while
    a job is still queued.
    """
    progress = _as_dict(raw_job.get("progress"))
    error_info = _as_dict(raw_job.get("error"))
    job_options = _as_dict(raw_job.get("options"))
    playlist_info = _as_dict(raw_job.get("playlist"))
    playlist_counts = _as_dict(playlist_info.get("counts"))
    video_info = _as_dict(raw_job.get("video"))
    completed_files = raw_job.get("files") if isinstance(raw_job.get("files"), list) else []
    first_file = _as_dict(completed_files[0]) if completed_files else {}

    mode = job_options.get("mode") or (known_job_details.mode if known_job_details else "video")
    kind = job_options.get("kind") or (known_job_details.kind if known_job_details else "video")
    container = (
        job_options.get("container")
        or (known_job_details.container if known_job_details else "mp4")
    )
    title = (
        _as_text(playlist_info.get("title"))
        or _as_text(video_info.get("title"))
        or (known_job_details.title if known_job_details else "Untitled")
    )
    thumbnail_url = (
        _as_text(playlist_info.get("thumbnail"))
        or _as_text(video_info.get("thumbnail"))
        or (known_job_details.thumbnail_url if known_job_details else None)
    )

    return DownloadJob(
        job_id=str(raw_job.get("job_id", "")),
        status=str(raw_job.get("status", "queued")),
        title=title,
        kind=str(kind),
        mode="playlist" if mode == "playlist" else "video",
        container=str(container),
        quality_label=known_job_details.quality_label if known_job_details else "",
        thumbnail_url=thumbnail_url,
        percent_complete=_as_number(progress.get("percent")),
        downloaded_bytes=_as_int(progress.get("downloaded_bytes")),
        total_bytes=_as_int(progress.get("total_bytes")),
        speed_bytes_per_second=_as_number(progress.get("speed_bps")),
        eta_seconds=_as_number(progress.get("eta_seconds")),
        error_message=_as_text(error_info.get("message")),
        file_name=_as_text(first_file.get("display_name")),
        file_size_bytes=_as_int(first_file.get("size_bytes")),
        file_id=_as_text(first_file.get("file_id")),
        playlist_total_count=_as_int(playlist_counts.get("total")),
        playlist_completed_count=_as_int(playlist_counts.get("completed")),
        archive_available=playlist_info.get("archive_available") is True,
    )


def merge_job_snapshot(
    current_job: DownloadJob | None, refreshed_job: DownloadJob
) -> DownloadJob:
    """Keep the newest truth: never un-finish a finished job."""
    if current_job is None or current_job.job_id != refreshed_job.job_id:
        return refreshed_job
    if current_job.status in TERMINAL_JOB_STATUSES:
        return current_job
    # Preserve UI-only details the refresh may not carry.
    if not refreshed_job.quality_label:
        refreshed_job.quality_label = current_job.quality_label
    if refreshed_job.thumbnail_url is None:
        refreshed_job.thumbnail_url = current_job.thumbnail_url
    # Processing/finalizing phases report no percentage; carry the last
    # known percentage and byte counts across them instead of resetting.
    if refreshed_job.percent_complete is None and current_job.percent_complete is not None:
        refreshed_job.percent_complete = current_job.percent_complete
        if refreshed_job.downloaded_bytes is None:
            refreshed_job.downloaded_bytes = current_job.downloaded_bytes
        if refreshed_job.total_bytes is None:
            refreshed_job.total_bytes = current_job.total_bytes
    return refreshed_job


def start_download_job(
    backend_client: TubeMaxxBackendClient,
    media_url: str,
    mode: str,
    kind: str,
    container: str,
    max_height: int | None,
    max_frame_rate: int | None,
    audio_bitrate_kbps: int | None,
    convert_video_to_audio: bool,
    title: str,
    thumbnail_url: str | None,
    quality_label: str,
) -> DownloadJob:
    """Create a video or audio download job on the backend."""
    known_job_details = DownloadJob(
        job_id="",
        status="queued",
        title=title,
        kind=kind,
        mode=mode,
        container=container,
        quality_label=quality_label,
        thumbnail_url=thumbnail_url,
    )
    if kind == "video":
        raw_job = backend_client.create_video_download(
            media_url=media_url,
            container=container,
            max_height=max_height,
            max_frame_rate=max_frame_rate,
            mode=mode,
        )
    else:
        raw_job = backend_client.create_audio_download(
            media_url=media_url,
            container=container,
            bitrate_kbps=audio_bitrate_kbps,
            convert_video_to_audio=convert_video_to_audio,
            mode=mode,
        )
    return normalize_download_job(raw_job, known_job_details)


def refresh_download_job(
    backend_client: TubeMaxxBackendClient, current_job: DownloadJob
) -> DownloadJob:
    """Poll the backend for the latest snapshot of one job."""
    raw_job = backend_client.get_download_job(current_job.job_id)
    return merge_job_snapshot(current_job, normalize_download_job(raw_job, current_job))


def cancel_download_job(
    backend_client: TubeMaxxBackendClient, current_job: DownloadJob
) -> DownloadJob:
    """Ask the backend to cancel one job."""
    raw_job = backend_client.cancel_download_job(current_job.job_id)
    return merge_job_snapshot(current_job, normalize_download_job(raw_job, current_job))
