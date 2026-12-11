"""Unit tests for the non-UI core (no display or network needed).

Run from the project root with::

    PYTHONPATH=src python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tubemaxx.download_jobs import merge_job_snapshot, normalize_download_job
from tubemaxx.formatting import (
    format_duration,
    format_file_size,
    format_time_remaining,
    format_view_count,
    job_status_text,
    resolution_labels,
)
from tubemaxx.media_analysis import (
    analyze_link,
    extract_youtube_link,
    initial_download_selection,
    normalize_media_analysis,
    parse_link_ids,
)
from tubemaxx.models import DownloadJob
from tubemaxx.settings_store import load_user_settings, save_user_settings, UserSettings
from tubemaxx.themes import ALL_THEMES, build_theme_css, find_theme, mix_colours


class FormattingTests(unittest.TestCase):
    def test_format_duration(self) -> None:
        self.assertEqual(format_duration(65), "1:05")
        self.assertEqual(format_duration(3725), "1:02:05")
        self.assertIsNone(format_duration(None))

    def test_format_view_count(self) -> None:
        self.assertEqual(format_view_count(999), "999 views")
        self.assertEqual(format_view_count(12_345), "12.3K views")
        self.assertEqual(format_view_count(1_234_567), "1.2M views")

    def test_format_file_size(self) -> None:
        self.assertEqual(format_file_size(512), "512 B")
        self.assertEqual(format_file_size(52_800_000), "50.4 MB")
        self.assertEqual(format_file_size(2 * 1024**3), "2.00 GB")

    def test_format_time_remaining(self) -> None:
        self.assertEqual(format_time_remaining(45), "45s left")
        self.assertEqual(format_time_remaining(200), "3m 20s left")

    def test_resolution_and_status_labels(self) -> None:
        self.assertEqual(resolution_labels(2160), ("2160p", "4K", "4K"))
        self.assertEqual(resolution_labels(360), ("360p", None, "360p"))
        self.assertEqual(job_status_text("completed", can_be_saved=True), "Ready to save")
        self.assertEqual(job_status_text("downloading"), "Downloading…")


class LinkParsingTests(unittest.TestCase):
    def test_extract_youtube_link_from_pasted_text(self) -> None:
        self.assertEqual(
            extract_youtube_link("watch this https://youtu.be/dQw4w9WgXcQ?t=4."),
            "https://youtu.be/dQw4w9WgXcQ?t=4",
        )
        self.assertEqual(
            extract_youtube_link("youtube.com/watch?v=dQw4w9WgXcQ"),
            "https://youtube.com/watch?v=dQw4w9WgXcQ",
        )

    def test_parse_link_ids(self) -> None:
        self.assertEqual(
            parse_link_ids("https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PL1234567890abc"),
            (True, "PL1234567890abc"),
        )
        self.assertEqual(
            parse_link_ids("https://www.youtube.com/playlist?list=PL1234567890abc"),
            (False, "PL1234567890abc"),
        )
        self.assertEqual(parse_link_ids("https://example.com/nope"), (False, None))


class FakeBackendClient:
    """Stands in for TubeMaxxBackendClient in analysis tests."""

    def __init__(self, analysis_payload: dict) -> None:
        self.analysis_payload = analysis_payload
        self.analyze_calls: list[tuple[str, str]] = []

    def analyze_media(self, media_url: str, mode: str) -> dict:
        self.analyze_calls.append((media_url, mode))
        return self.analysis_payload


def sample_video_payload() -> dict:
    return {
        "kind": "video",
        "id": "dQw4w9WgXcQ",
        "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "title": "Sample video",
        "channel": "Sample channel",
        "duration_seconds": 212,
        "view_count": 1_000_000,
        "thumbnail": "https://example.com/thumb.jpg",
        "upload_date": "2026-01-01",
        "formats": {
            "capabilities": {
                "video": {
                    "containers": ["webm", "mp4", "mkv"],
                    "resolutions": [720, 1080, 360],
                    "frame_rates": [30, 60],
                },
                "audio": {
                    "containers": ["m4a", "mp3", "flac"],
                    "bitrates": [128, 256],
                    "mp3_bitrates": [128, 320],
                },
                "ffmpeg_available": True,
            },
            "video": [
                {
                    "has_video": True, "has_audio": False, "height": 1080, "fps": 30,
                    "ext": "mp4", "vcodec": "avc1.640028", "filesize": 40_000_000,
                    "protocol": "https",
                }
            ],
            "audio": [
                {
                    "has_audio": True, "has_video": False, "ext": "m4a",
                    "acodec": "mp4a.40.2", "abr": 128, "filesize": 3_400_000,
                    "protocol": "https",
                }
            ],
        },
    }


class MediaAnalysisTests(unittest.TestCase):
    def test_normalize_media_analysis(self) -> None:
        analysis = normalize_media_analysis(
            sample_video_payload(), "https://youtu.be/dQw4w9WgXcQ"
        )
        self.assertEqual(analysis.title, "Sample video")
        self.assertFalse(analysis.is_playlist)
        self.assertIsNotNone(analysis.capabilities)
        # 1080p video (40 MB) + paired audio (3.4 MB).
        size_1080p = next(
            size
            for size in analysis.size_estimates.video_sizes
            if size.container == "mp4" and size.height == 1080 and size.frame_rate == 30
        )
        self.assertEqual(size_1080p.size_bytes, 43_400_000)

    def test_initial_download_selection_defaults(self) -> None:
        analysis = normalize_media_analysis(
            sample_video_payload(), "https://youtu.be/dQw4w9WgXcQ"
        )
        selection = initial_download_selection(analysis.capabilities)
        self.assertEqual(selection.video_container, "mp4")
        self.assertEqual(selection.resolution_height, 1080)
        self.assertEqual(selection.frame_rate, 60)
        self.assertEqual(selection.audio_container, "mp3")
        self.assertEqual(selection.audio_bitrate_kbps, 320)

    def test_analyze_link_rejects_wrong_scope(self) -> None:
        fake_client = FakeBackendClient(sample_video_payload())
        with self.assertRaises(Exception) as raised_error:
            analyze_link(
                fake_client,  # type: ignore[arg-type]
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "playlist",
            )
        self.assertIn("doesn't contain a playlist", str(raised_error.exception))


class DownloadJobTests(unittest.TestCase):
    def test_normalize_and_merge_job_snapshot(self) -> None:
        current_job = DownloadJob(
            job_id="job-1", status="downloading", title="Song",
            quality_label="320 kbps", percent_complete=41,
        )
        refreshed_job = normalize_download_job(
            {
                "job_id": "job-1",
                "status": "processing",
                "progress": {"percent": None},
                "options": {"kind": "audio", "container": "mp3", "mode": "video"},
            },
            current_job,
        )
        merged_job = merge_job_snapshot(current_job, refreshed_job)
        # Percentage-less phases keep the last known percentage.
        self.assertEqual(merged_job.percent_complete, 41)
        self.assertEqual(merged_job.quality_label, "320 kbps")

        finished_job = DownloadJob(job_id="job-1", status="completed", title="Song")
        stale_job = DownloadJob(job_id="job-1", status="downloading", title="Song")
        self.assertEqual(merge_job_snapshot(finished_job, stale_job).status, "completed")


class ThemeTests(unittest.TestCase):
    def test_twelve_themes_with_light_dark_pairs(self) -> None:
        self.assertEqual(len(ALL_THEMES), 12)
        for theme in ALL_THEMES:
            paired_theme = find_theme(theme.paired_theme_id)
            self.assertNotEqual(paired_theme.mode, theme.mode)
            self.assertEqual(paired_theme.paired_theme_id, theme.theme_id)

    def test_mix_colours_and_css_generation(self) -> None:
        self.assertEqual(mix_colours("#000000", 50, "#ffffff"), "#808080")
        generated_css = build_theme_css(find_theme("violet-dark"))
        self.assertIn("#100c24", generated_css)
        self.assertIn(".primary-button-video", generated_css)


class SettingsStoreTests(unittest.TestCase):
    def test_settings_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": temporary_directory}):
                save_user_settings(
                    UserSettings(
                        theme_id="ocean-dark",
                        save_mode="folder",
                        download_folder="/home/user/Videos",
                    )
                )
                loaded_settings = load_user_settings()
                self.assertEqual(loaded_settings.theme_id, "ocean-dark")
                self.assertEqual(loaded_settings.save_mode, "folder")
                self.assertEqual(loaded_settings.download_folder, "/home/user/Videos")
                self.assertTrue(
                    (Path(temporary_directory) / "tubemaxx" / "settings.json").is_file()
                )


if __name__ == "__main__":
    unittest.main()
