"""Plain data classes shared by the backend client and the GTK4 screens.

Naming convention used across the whole project:

* Classes are ``PascalCase`` nouns      (``MediaAnalysis``, ``DownloadJob``)
* Functions/methods are ``snake_case`` verbs (``analyze_link``, ``save_file``)
* Constants are ``UPPER_SNAKE_CASE``    (``VIDEO_CONTAINER_ORDER``)
* Widget attributes end with their kind (``download_button``, ``url_entry``)
* Booleans read as a yes/no question    (``is_playlist``, ``can_download``)
"""

from __future__ import annotations

from dataclasses import dataclass, field


# The order formats are shown in the UI, exactly like the original app.
VIDEO_CONTAINER_ORDER = ("mp4", "mkv", "webm")
AUDIO_CONTAINER_ORDER = ("mp3", "m4a", "flac")
ALL_CONTAINERS = ("mp4", "webm", "mkv", "mp3", "m4a", "flac")

# Job statuses after which nothing changes any more.
TERMINAL_JOB_STATUSES = frozenset({"completed", "failed", "cancelled"})


@dataclass
class DownloadCapabilities:
    """What one analysed video/playlist can actually be downloaded as."""

    video_containers: list[str] = field(default_factory=list)
    resolutions: list[int] = field(default_factory=list)       # heights, e.g. 1080
    frame_rates: list[int] = field(default_factory=list)       # e.g. 30, 60
    max_height: int | None = None
    max_frame_rate: int | None = None
    has_hdr: bool = False
    audio_containers: list[str] = field(default_factory=list)
    audio_bitrates: list[int] = field(default_factory=list)    # kbps, m4a
    mp3_bitrates: list[int] = field(default_factory=list)      # kbps, mp3
    source_max_bitrate: int | None = None
    ffmpeg_available: bool = False


@dataclass
class VideoSizeEstimate:
    """Approximate file size for one container + resolution + fps choice."""

    container: str
    height: int
    frame_rate: int | None
    size_bytes: int | None


@dataclass
class AudioSizeEstimate:
    """Approximate file size for one audio bitrate choice."""

    bitrate_kbps: int
    size_bytes: int | None


@dataclass
class DownloadSizeEstimates:
    """Every per-option size shown under the chips on the options screen."""

    video_sizes: list[VideoSizeEstimate] = field(default_factory=list)
    audio_sizes: list[AudioSizeEstimate] = field(default_factory=list)
    flac_size_bytes: int | None = None


@dataclass
class PlaylistEntry:
    """One video inside an analysed playlist."""

    position: int
    title: str
    duration_seconds: float | None = None
    url: str | None = None


@dataclass
class MediaAnalysis:
    """Everything the options screen needs about a video or a playlist."""

    kind: str                                    # "video" or "playlist"
    media_id: str
    url: str
    title: str
    channel_name: str | None = None
    duration_seconds: float | None = None
    view_count: int | None = None
    thumbnail_url: str | None = None
    upload_date: str | None = None               # "YYYY-MM-DD"
    is_live: bool = False
    playlist_id: str | None = None
    playlist_url: str | None = None
    entry_count: int | None = None
    entries: list[PlaylistEntry] = field(default_factory=list)
    total_duration_seconds: float | None = None
    sample_duration_seconds: float | None = None
    size_estimates: DownloadSizeEstimates = field(default_factory=DownloadSizeEstimates)
    capabilities: DownloadCapabilities | None = None
    formats_error: str | None = None

    @property
    def is_playlist(self) -> bool:
        return self.kind == "playlist"


@dataclass
class DownloadSelection:
    """The user's current choices on the options screen."""

    active_tab: str = "video"                    # "video" or "audio"
    video_container: str | None = None
    resolution_height: int | None = None
    frame_rate: int | None = None
    audio_container: str | None = None
    audio_bitrate_kbps: int | None = None
    convert_video_to_audio: bool = True


@dataclass
class DownloadJob:
    """One download, from queued to completed/failed/cancelled."""

    job_id: str
    status: str
    title: str
    kind: str = "video"                          # "video" or "audio"
    mode: str = "video"                          # "video" or "playlist"
    container: str = "mp4"
    quality_label: str = ""
    thumbnail_url: str | None = None
    percent_complete: float | None = None
    downloaded_bytes: int | None = None
    total_bytes: int | None = None
    speed_bytes_per_second: float | None = None
    eta_seconds: float | None = None
    error_message: str | None = None
    file_name: str | None = None
    file_size_bytes: int | None = None
    file_id: str | None = None
    playlist_total_count: int | None = None
    playlist_completed_count: int | None = None
    archive_available: bool = False

    @property
    def is_finished(self) -> bool:
        return self.status in TERMINAL_JOB_STATUSES

    @property
    def is_playlist(self) -> bool:
        return self.mode == "playlist"

    @property
    def can_be_saved(self) -> bool:
        if self.status != "completed":
            return False
        return self.archive_available if self.is_playlist else self.file_id is not None


@dataclass
class BackendHealth:
    """Whether the bundled local backend answered its health check."""

    is_online: bool
    ytdlp_version: str | None = None
    ffmpeg_version: str | None = None
    error_message: str | None = None
