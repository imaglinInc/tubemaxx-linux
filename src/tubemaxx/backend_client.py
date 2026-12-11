"""HTTP client for the bundled TubeMaxx backend.

This is the Python port of the original ``frontend/src/api/client.js``.
Only the standard library is used.  The backend issues a path-scoped
HttpOnly capability cookie when a download job is created, so every
request goes through one cookie-aware opener — that cookie is what
authorises polling, cancelling and finally saving the finished file.
"""

from __future__ import annotations

import json
import re
import shutil
import urllib.error
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar
from pathlib import Path
from typing import Any

from tubemaxx.models import BackendHealth

# Long enough for a playlist analysis, short enough to fail visibly.
REQUEST_TIMEOUT_SECONDS = 180


class BackendApiError(Exception):
    """An error reported by the backend, or a failed request to it."""

    def __init__(self, message: str, error_code: str = "unknown_error", http_status: int = 0):
        super().__init__(message)
        self.error_code = error_code
        self.http_status = http_status


class TubeMaxxBackendClient:
    """Talks to the local backend started by :mod:`tubemaxx.backend_process`."""

    def __init__(self, backend_base_url: str):
        self.backend_base_url = backend_base_url.rstrip("/")
        self._cookie_jar = CookieJar()
        self._url_opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self._cookie_jar)
        )

    # -- low-level request helpers -------------------------------------

    def _send_json_request(
        self, request_path: str, method: str = "GET", request_body: dict | None = None
    ) -> dict[str, Any]:
        request = urllib.request.Request(
            f"{self.backend_base_url}{request_path}",
            method=method,
            headers={
                "Accept": "application/json",
                **({"Content-Type": "application/json"} if request_body is not None else {}),
            },
            data=json.dumps(request_body).encode("utf-8") if request_body is not None else None,
        )
        try:
            with self._url_opener.open(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                response_payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as http_error:
            raise self._error_from_http_response(http_error) from http_error
        except (urllib.error.URLError, TimeoutError, OSError) as network_error:
            raise BackendApiError(
                "Could not reach the TubeMaxx backend. Is it running?",
                error_code="network_error",
            ) from network_error
        except ValueError as decode_error:
            raise BackendApiError(
                "The backend returned an unexpected response.",
                error_code="invalid_response",
            ) from decode_error
        if not isinstance(response_payload, dict):
            raise BackendApiError(
                "The backend returned an unexpected response.",
                error_code="invalid_response",
            )
        return response_payload

    @staticmethod
    def _error_from_http_response(http_error: urllib.error.HTTPError) -> BackendApiError:
        error_details: dict[str, Any] = {}
        try:
            error_payload = json.loads(http_error.read().decode("utf-8"))
            if isinstance(error_payload, dict) and isinstance(error_payload.get("error"), dict):
                error_details = error_payload["error"]
        except (ValueError, OSError):
            pass
        return BackendApiError(
            error_details.get("message") or f"The request failed (HTTP {http_error.code}).",
            error_code=error_details.get("code") or "request_failed",
            http_status=http_error.code,
        )

    # -- API endpoints ---------------------------------------------------

    def analyze_media(self, media_url: str, mode: str) -> dict[str, Any]:
        """``POST /api/analyze`` — mode is ``"video"`` or ``"playlist"``."""
        return self._send_json_request(
            "/api/analyze", method="POST", request_body={"url": media_url, "mode": mode}
        )

    def create_video_download(
        self,
        media_url: str,
        container: str,
        max_height: int | None,
        max_frame_rate: int | None,
        mode: str = "video",
    ) -> dict[str, Any]:
        """``POST /api/downloads`` for a video (mp4/mkv/webm) job."""
        return self._send_json_request(
            "/api/downloads",
            method="POST",
            request_body={
                "url": media_url,
                "mode": mode,
                "container": container,
                "max_height": max_height,
                "max_fps": max_frame_rate,
            },
        )

    def create_audio_download(
        self,
        media_url: str,
        container: str,
        bitrate_kbps: int | None,
        convert_video_to_audio: bool = True,
        mode: str = "video",
    ) -> dict[str, Any]:
        """``POST /api/downloads`` for an audio-only (mp3/m4a/flac) job."""
        return self._send_json_request(
            "/api/downloads",
            method="POST",
            request_body={
                "url": media_url,
                "mode": mode,
                "kind": "audio",
                "container": container,
                "audio_bitrate": bitrate_kbps,
                "convert": convert_video_to_audio,
            },
        )

    def get_download_job(self, job_id: str) -> dict[str, Any]:
        """``GET /api/downloads/{job_id}`` — the authoritative job snapshot."""
        return self._send_json_request(f"/api/downloads/{urllib.parse.quote(job_id)}")

    def cancel_download_job(self, job_id: str) -> dict[str, Any]:
        """``DELETE /api/downloads/{job_id}`` — stops the media subprocess."""
        return self._send_json_request(
            f"/api/downloads/{urllib.parse.quote(job_id)}", method="DELETE"
        )

    def get_backend_health(self) -> BackendHealth:
        """``GET /api/health`` — never raises; offline is a normal state."""
        try:
            health_payload = self._send_json_request("/api/health")
        except BackendApiError as api_error:
            return BackendHealth(is_online=False, error_message=str(api_error))
        tools = health_payload.get("tools") if isinstance(health_payload.get("tools"), dict) else {}

        def tool_version(tool_name: str) -> str | None:
            tool_info = tools.get(tool_name)
            if isinstance(tool_info, dict) and isinstance(tool_info.get("version"), str):
                return tool_info["version"]
            return None

        return BackendHealth(
            is_online=health_payload.get("status") == "ok",
            ytdlp_version=tool_version("ytdlp"),
            ffmpeg_version=tool_version("ffmpeg"),
        )

    # -- saving finished files -------------------------------------------

    def download_completed_file(
        self, job_id: str, file_id: str | None, destination_path: Path
    ) -> str:
        """Stream a finished file (or playlist ZIP) to ``destination_path``.

        Returns the file name the backend suggested, so the caller can
        show ``Saved “name.mp4” to Downloads.``
        """
        if file_id is None:
            download_path = f"/api/downloads/{urllib.parse.quote(job_id)}/archive"
        else:
            download_path = (
                f"/api/downloads/{urllib.parse.quote(job_id)}"
                f"/files/{urllib.parse.quote(file_id)}"
            )
        request = urllib.request.Request(
            f"{self.backend_base_url}{download_path}",
            headers={"Accept": "*/*"},
        )
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self._url_opener.open(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                suggested_file_name = _file_name_from_content_disposition(
                    response.headers.get("Content-Disposition", "")
                )
                with destination_path.open("wb") as destination_file:
                    shutil.copyfileobj(response, destination_file, length=1024 * 256)
        except urllib.error.HTTPError as http_error:
            destination_path.unlink(missing_ok=True)
            raise self._error_from_http_response(http_error) from http_error
        except (urllib.error.URLError, TimeoutError, OSError) as network_error:
            destination_path.unlink(missing_ok=True)
            raise BackendApiError(
                "Could not reach the TubeMaxx backend. Is it running?",
                error_code="network_error",
            ) from network_error
        return suggested_file_name or destination_path.name


def _file_name_from_content_disposition(content_disposition: str) -> str | None:
    match = re.search(
        r"filename\*=UTF-8''([^;]+)|filename=\"([^\"]+)\"", content_disposition, re.IGNORECASE
    )
    if not match:
        return None
    return urllib.parse.unquote(match.group(1) or match.group(2))
