"""Turning a pasted link into everything the options screen shows.

Ported from the original ``frontend/src/lib/spaceApi.js``:

* :func:`extract_youtube_link` / :func:`parse_link_ids` — link parsing
* :func:`normalize_media_analysis` — backend response -> ``MediaAnalysis``
* :func:`estimate_download_sizes` — the ``~52.8 MB`` under every chip
* :func:`analyze_link` — scope checks + playlist sampling fallback
"""

from __future__ import annotations

import re
import urllib.parse
from typing import Any

from tubemaxx.backend_client import BackendApiError, TubeMaxxBackendClient
from tubemaxx.models import (
    AUDIO_CONTAINER_ORDER,
    VIDEO_CONTAINER_ORDER,
    AudioSizeEstimate,
    DownloadCapabilities,
    DownloadSelection,
    DownloadSizeEstimates,
    MediaAnalysis,
    PlaylistEntry,
    VideoSizeEstimate,
)

PLAYLIST_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{10,100}$")
VIDEO_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{11}$")
_LINK_WITH_SCHEME_PATTERN = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
_BARE_YOUTUBE_LINK_PATTERN = re.compile(
    r"(?:www\.|m\.|music\.)?(?:youtube\.com|youtube-nocookie\.com|youtu\.be)/[^\s<>\"']+",
    re.IGNORECASE,
)


# ----------------------------------------------------------------------
# Link parsing
# ----------------------------------------------------------------------

def extract_youtube_link(raw_text: str) -> str:
    """Pull a clean YouTube URL out of whatever the user pasted."""
    pasted_text = (raw_text or "").strip()
    link_match = _LINK_WITH_SCHEME_PATTERN.search(pasted_text) or (
        _BARE_YOUTUBE_LINK_PATTERN.search(pasted_text)
    )
    if not link_match:
        return pasted_text
    cleaned_link = re.sub(r"[)\].,;]+$", "", link_match.group(0))
    if re.match(r"https?://", cleaned_link, re.IGNORECASE):
        return cleaned_link
    return f"https://{cleaned_link}"


def parse_link_ids(raw_link: str) -> tuple[bool, str | None]:
    """Return ``(link_contains_a_video, playlist_id_or_None)``."""
    try:
        parsed_url = urllib.parse.urlparse(extract_youtube_link(raw_link))
    except ValueError:
        return False, None
    query_parameters = urllib.parse.parse_qs(parsed_url.query)
    playlist_id_candidate = (query_parameters.get("list") or [None])[0]
    playlist_id = (
        playlist_id_candidate.strip()
        if playlist_id_candidate and PLAYLIST_ID_PATTERN.match(playlist_id_candidate.strip())
        else None
    )
    path_segments = [segment for segment in parsed_url.path.split("/") if segment]
    host_name = parsed_url.hostname.lower() if parsed_url.hostname else ""
    video_id: str | None = None
    if host_name in {"youtu.be", "www.youtu.be"}:
        video_id = path_segments[0] if path_segments else None
    elif path_segments and path_segments[0] == "watch":
        video_id = (query_parameters.get("v") or [None])[0]
    elif path_segments and path_segments[0] in {"shorts", "embed", "live", "v"}:
        video_id = path_segments[1] if len(path_segments) > 1 else None
    link_contains_a_video = video_id is not None and bool(VIDEO_ID_PATTERN.match(video_id))
    return link_contains_a_video, playlist_id


# ----------------------------------------------------------------------
# Small typed accessors for untrusted backend JSON
# ----------------------------------------------------------------------

def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _as_number(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _as_int_list(value: Any) -> list[int]:
    if not isinstance(value, list):
        return []
    return [int(item) for item in value if isinstance(item, (int, float)) and not isinstance(item, bool)]


def _as_text_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


# ----------------------------------------------------------------------
# Capabilities and size estimates
# ----------------------------------------------------------------------

def normalize_capabilities(formats_payload: dict[str, Any]) -> DownloadCapabilities | None:
    """Backend ``formats.capabilities`` -> ``DownloadCapabilities``."""
    capabilities_payload = _as_dict(formats_payload.get("capabilities"))
    if not capabilities_payload.get("video") and not capabilities_payload.get("audio"):
        return None
    video_capabilities = _as_dict(capabilities_payload.get("video"))
    audio_capabilities = _as_dict(capabilities_payload.get("audio"))
    max_height = _as_number(video_capabilities.get("max_height"))
    max_frame_rate = _as_number(video_capabilities.get("max_fps"))
    source_max_bitrate = _as_number(audio_capabilities.get("source_max_bitrate"))
    return DownloadCapabilities(
        video_containers=_as_text_list(video_capabilities.get("containers")),
        resolutions=_as_int_list(video_capabilities.get("resolutions")),
        frame_rates=_as_int_list(video_capabilities.get("frame_rates")),
        max_height=int(max_height) if max_height is not None else None,
        max_frame_rate=int(max_frame_rate) if max_frame_rate is not None else None,
        has_hdr=video_capabilities.get("has_hdr") is True,
        audio_containers=_as_text_list(audio_capabilities.get("containers")),
        audio_bitrates=_as_int_list(audio_capabilities.get("bitrates")),
        mp3_bitrates=_as_int_list(audio_capabilities.get("mp3_bitrates")),
        source_max_bitrate=int(source_max_bitrate) if source_max_bitrate is not None else None,
        ffmpeg_available=capabilities_payload.get("ffmpeg_available") is True,
    )


# Which source codecs can be copied into each container without re-encoding.
# ``None`` means the container accepts everything (MKV).
_VIDEO_COPY_CODECS: dict[str, set[str] | None] = {
    "mp4": {"avc1", "avc3", "h264", "hev1", "hvc1", "hevc", "h265", "av01", "av1"},
    "webm": {"vp8", "vp9", "vp09", "av01", "av1"},
    "mkv": None,
}
_AUDIO_COPY_CODECS: dict[str, set[str] | None] = {
    "mp4": {"mp4a", "aac", "mp3"},
    "webm": {"opus", "vorbis"},
    "mkv": None,
}


def _codec_family(codec_name: Any) -> str:
    return (_as_text(codec_name) or "").split(".")[0].strip().lower().replace("-", "")


def _can_copy_codec(
    copy_table: dict[str, set[str] | None], codec_name: Any, container: str
) -> bool:
    allowed_codecs = copy_table.get(container)
    return allowed_codecs is None or _codec_family(codec_name) in allowed_codecs


def _format_size_estimate(format_info: dict[str, Any], duration_seconds: float | None) -> int | None:
    exact_size = _as_number(format_info.get("filesize")) or _as_number(
        format_info.get("filesize_approx")
    )
    if exact_size is not None:
        return int(exact_size)
    bitrate_kbps = (
        _as_number(format_info.get("tbr"))
        or _as_number(format_info.get("vbr"))
        or _as_number(format_info.get("abr"))
    )
    if bitrate_kbps is not None and duration_seconds is not None:
        return round(bitrate_kbps * 1000 * duration_seconds / 8)
    return None


def _is_hls_format(format_info: dict[str, Any]) -> bool:
    return (_as_text(format_info.get("protocol")) or "").startswith("m3u8")


def _prefer_direct_formats(formats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop HLS variants when a direct https twin exists.

    HLS ``tbr`` is peak bandwidth, not average, and sizing from it
    inflates the estimate roughly 2x.
    """
    direct_formats = [item for item in formats if not _is_hls_format(item)]
    return direct_formats or formats


def estimate_download_sizes(
    formats_payload: dict[str, Any],
    capabilities: DownloadCapabilities | None,
    duration_seconds: float | None,
) -> DownloadSizeEstimates:
    """Approximate size for every option the UI can offer.

    Mirrors the backend's stream choice per container so the size under
    a chip matches the file that will actually be downloaded.
    """
    if capabilities is None:
        return DownloadSizeEstimates()

    video_formats = [
        _as_dict(item)
        for item in formats_payload.get("video", [])
        if isinstance(item, dict) and item.get("has_video") is True
    ] if isinstance(formats_payload.get("video"), list) else []
    audio_formats = _prefer_direct_formats(
        [
            _as_dict(item)
            for item in formats_payload.get("audio", [])
            if isinstance(item, dict)
            and item.get("has_audio") is True
            and item.get("has_video") is not True
        ]
        if isinstance(formats_payload.get("audio"), list)
        else []
    )
    best_audio_format = max(
        audio_formats,
        key=lambda item: _as_number(item.get("abr")) or _as_number(item.get("tbr")) or 0,
        default=None,
    )
    best_audio_size = (
        _format_size_estimate(best_audio_format, duration_seconds) if best_audio_format else None
    )

    def paired_audio_size_bytes(container: str) -> int | None:
        ranked_audio_formats = sorted(
            audio_formats,
            key=lambda item: (
                _can_copy_codec(_AUDIO_COPY_CODECS, item.get("acodec"), container),
                _as_number(item.get("abr")) or _as_number(item.get("tbr")) or 0,
                _as_number(item.get("filesize")) or _as_number(item.get("filesize_approx")) or 0,
                (_as_text(item.get("ext")) or "").lower() == container,
            ),
            reverse=True,
        )
        for candidate in ranked_audio_formats:
            estimate = _format_size_estimate(candidate, duration_seconds)
            if estimate is not None:
                return estimate
        return None

    frame_rate_options: list[int | None] = list(capabilities.frame_rates) or [None]
    container_options = capabilities.video_containers or ["mp4"]
    video_size_estimates: list[VideoSizeEstimate] = []
    for container in container_options:
        audio_size_bytes = paired_audio_size_bytes(container)
        for height in capabilities.resolutions:
            for frame_rate in frame_rate_options:
                candidate_formats = [
                    item
                    for item in video_formats
                    if (_as_number(item.get("height")) or float("inf")) <= height
                    and (
                        frame_rate is None
                        or (_as_number(item.get("fps")) or float("inf")) <= frame_rate
                    )
                ]
                if not candidate_formats and frame_rate is not None:
                    candidate_formats = [
                        item
                        for item in video_formats
                        if (_as_number(item.get("height")) or float("inf")) <= height
                    ]
                ranked_candidates = sorted(
                    _prefer_direct_formats(candidate_formats),
                    key=lambda item: (
                        _as_number(item.get("height")) or 0,
                        _as_number(item.get("fps")) or 0,
                        _can_copy_codec(_VIDEO_COPY_CODECS, item.get("vcodec"), container),
                        _as_number(item.get("tbr"))
                        or _as_number(item.get("vbr"))
                        or _as_number(item.get("abr"))
                        or 0,
                        _as_number(item.get("filesize"))
                        or _as_number(item.get("filesize_approx"))
                        or 0,
                        (_as_text(item.get("ext")) or "").lower() == container,
                    ),
                    reverse=True,
                )
                chosen_format: dict[str, Any] | None = None
                chosen_size_bytes: int | None = None
                for candidate in ranked_candidates:
                    estimate = _format_size_estimate(candidate, duration_seconds)
                    if estimate is not None:
                        chosen_format = candidate
                        chosen_size_bytes = estimate
                        break
                if (
                    chosen_size_bytes is not None
                    and chosen_format is not None
                    and chosen_format.get("has_audio") is not True
                    and audio_size_bytes is not None
                ):
                    chosen_size_bytes += audio_size_bytes
                video_size_estimates.append(
                    VideoSizeEstimate(
                        container=container,
                        height=height,
                        frame_rate=frame_rate,
                        size_bytes=chosen_size_bytes,
                    )
                )

    all_bitrates = sorted(set(capabilities.audio_bitrates) | set(capabilities.mp3_bitrates))
    best_audio_bitrate = (
        (_as_number(best_audio_format.get("abr")) or _as_number(best_audio_format.get("tbr")))
        if best_audio_format
        else None
    )

    def scaled_audio_size(bitrate_kbps: int) -> int | None:
        if duration_seconds is not None:
            return round(bitrate_kbps * 1000 * duration_seconds / 8)
        if best_audio_size is not None and best_audio_bitrate:
            return round(best_audio_size * (bitrate_kbps / best_audio_bitrate))
        return None

    audio_size_estimates = [
        AudioSizeEstimate(bitrate_kbps=bitrate, size_bytes=scaled_audio_size(bitrate))
        for bitrate in all_bitrates
    ]
    # FLAC is estimated at roughly 847 kbps, like the original app.
    if duration_seconds is not None:
        flac_size_bytes: int | None = round(847_000 * duration_seconds / 8)
    elif best_audio_size is not None and best_audio_bitrate:
        flac_size_bytes = round(best_audio_size * (847 / best_audio_bitrate))
    else:
        flac_size_bytes = None

    return DownloadSizeEstimates(
        video_sizes=video_size_estimates,
        audio_sizes=audio_size_estimates,
        flac_size_bytes=flac_size_bytes,
    )


# ----------------------------------------------------------------------
# Analysis normalisation
# ----------------------------------------------------------------------

def normalize_media_analysis(raw_analysis: dict[str, Any], pasted_link: str) -> MediaAnalysis:
    """Backend analysis JSON -> the ``MediaAnalysis`` the UI renders."""
    is_playlist = raw_analysis.get("kind") == "playlist"
    formats_payload = _as_dict(raw_analysis.get("formats"))
    capabilities = normalize_capabilities(formats_payload)

    playlist_entries: list[PlaylistEntry] = []
    raw_entries = raw_analysis.get("entries")
    if isinstance(raw_entries, list):
        for entry_index, raw_entry in enumerate(raw_entries):
            entry = _as_dict(raw_entry)
            entry_position = _as_number(entry.get("index"))
            playlist_entries.append(
                PlaylistEntry(
                    position=int(entry_position) if entry_position is not None else entry_index + 1,
                    title=_as_text(entry.get("title")) or "Untitled",
                    duration_seconds=_as_number(entry.get("duration_seconds")),
                    url=_as_text(entry.get("url")),
                )
            )

    entry_durations = [
        entry.duration_seconds for entry in playlist_entries if entry.duration_seconds is not None
    ]
    if is_playlist:
        total_duration_seconds = sum(entry_durations) if entry_durations else None
        sample_duration_seconds = (
            playlist_entries[0].duration_seconds if playlist_entries else None
        )
    else:
        total_duration_seconds = _as_number(raw_analysis.get("duration_seconds"))
        sample_duration_seconds = total_duration_seconds

    _, playlist_id_from_link = parse_link_ids(pasted_link)
    resolved_playlist_id = (
        (_as_text(raw_analysis.get("id")) or playlist_id_from_link)
        if is_playlist
        else playlist_id_from_link
    )
    entry_count_value = _as_number(raw_analysis.get("entry_count"))

    return MediaAnalysis(
        kind="playlist" if is_playlist else "video",
        media_id=_as_text(raw_analysis.get("id")) or "",
        url=_as_text(raw_analysis.get("url")) or pasted_link,
        title=_as_text(raw_analysis.get("title")) or "Untitled",
        channel_name=_as_text(raw_analysis.get("channel")),
        duration_seconds=_as_number(raw_analysis.get("duration_seconds")),
        view_count=(
            int(view_count) if (view_count := _as_number(raw_analysis.get("view_count"))) is not None else None
        ),
        thumbnail_url=_as_text(raw_analysis.get("thumbnail")),
        upload_date=_as_text(raw_analysis.get("upload_date")),
        is_live=raw_analysis.get("is_live") is True,
        playlist_id=resolved_playlist_id,
        playlist_url=(
            f"https://www.youtube.com/playlist?list={resolved_playlist_id}"
            if resolved_playlist_id
            else None
        ),
        entry_count=(
            int(entry_count_value)
            if is_playlist and entry_count_value is not None
            else (len(playlist_entries) if is_playlist else None)
        ),
        entries=playlist_entries,
        total_duration_seconds=total_duration_seconds,
        sample_duration_seconds=sample_duration_seconds,
        size_estimates=estimate_download_sizes(
            formats_payload, capabilities, sample_duration_seconds
        ),
        capabilities=capabilities,
        formats_error=_as_text(raw_analysis.get("formats_error")),
    )


def analyze_link(
    backend_client: TubeMaxxBackendClient, pasted_link: str, requested_mode: str
) -> MediaAnalysis:
    """Analyse a link exactly like the original app.

    ``requested_mode`` is ``"video"``, ``"playlist"`` or ``"auto"``.
    When a playlist's sampled first entry yields no format options, the
    next entries are sampled instead.
    """
    clean_link = extract_youtube_link(pasted_link)
    link_contains_a_video, playlist_id = parse_link_ids(clean_link)
    if requested_mode == "playlist" and not playlist_id:
        raise BackendApiError(
            "That link doesn't contain a playlist. Paste a playlist link "
            "(the one with list= in it), or switch to Single video."
        )
    if requested_mode == "video" and not link_contains_a_video:
        raise BackendApiError(
            "That link doesn't contain a single video. "
            "Switch to Whole playlist for playlist links."
        )
    resolved_mode = (
        ("playlist" if not link_contains_a_video and playlist_id else "video")
        if requested_mode == "auto"
        else requested_mode
    )

    raw_analysis = backend_client.analyze_media(clean_link, resolved_mode)
    analysis = normalize_media_analysis(raw_analysis, clean_link)

    if analysis.is_playlist and analysis.capabilities is None:
        for sampled_entry in analysis.entries[1:4]:
            if not sampled_entry.url:
                continue
            try:
                sample_analysis = backend_client.analyze_media(sampled_entry.url, "video")
            except BackendApiError:
                continue
            sample_formats = _as_dict(sample_analysis.get("formats"))
            sample_capabilities = normalize_capabilities(sample_formats)
            if sample_capabilities is None:
                continue
            analysis = normalize_media_analysis(
                {**raw_analysis, "formats": sample_formats}, clean_link
            )
            analysis.sample_duration_seconds = (
                sampled_entry.duration_seconds
                or _as_number(sample_analysis.get("duration_seconds"))
                or analysis.sample_duration_seconds
            )
            analysis.size_estimates = estimate_download_sizes(
                sample_formats, sample_capabilities, analysis.sample_duration_seconds
            )
            analysis.formats_error = None
            break

    if analysis.formats_error and analysis.capabilities is None:
        analysis.formats_error = (
            "No download options could be loaded for this playlist. "
            "Try again, or open one of its videos instead."
        )
    return analysis


# ----------------------------------------------------------------------
# Selection defaults (ported from App.jsx: initSelection and friends)
# ----------------------------------------------------------------------

def ordered_containers(available_containers: list[str], preferred_order: tuple[str, ...]) -> list[str]:
    known_containers = [name for name in preferred_order if name in available_containers]
    remaining_containers = [name for name in available_containers if name not in preferred_order]
    return known_containers + remaining_containers


def bitrate_options_for(
    capabilities: DownloadCapabilities, audio_container: str | None
) -> list[int]:
    """Bitrates offered for one audio container, highest first."""
    if audio_container == "flac":
        return []
    available_bitrates = (
        capabilities.mp3_bitrates if audio_container == "mp3" else capabilities.audio_bitrates
    )
    return sorted(available_bitrates, reverse=True)


def _pick_default_option(options: list, preferred_option):
    if not options:
        return None
    if preferred_option is not None and preferred_option in options:
        return preferred_option
    return options[0]


def initial_download_selection(
    capabilities: DownloadCapabilities | None, active_tab: str = "video"
) -> DownloadSelection:
    """The choices pre-selected when the options screen first opens."""
    if capabilities is None:
        return DownloadSelection(active_tab=active_tab)
    video_containers = ordered_containers(capabilities.video_containers, VIDEO_CONTAINER_ORDER)
    audio_containers = ordered_containers(capabilities.audio_containers, AUDIO_CONTAINER_ORDER)
    default_audio_container = _pick_default_option(audio_containers, "mp3")
    resolutions = sorted(capabilities.resolutions, reverse=True)
    frame_rates = sorted(capabilities.frame_rates, reverse=True)
    return DownloadSelection(
        active_tab=active_tab,
        video_container=_pick_default_option(video_containers, "mp4"),
        resolution_height=resolutions[0] if resolutions else None,
        frame_rate=frame_rates[0] if frame_rates else None,
        audio_container=default_audio_container,
        audio_bitrate_kbps=_pick_default_option(
            bitrate_options_for(capabilities, default_audio_container), None
        ),
        convert_video_to_audio=True,
    )
