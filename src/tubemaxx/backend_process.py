"""Starting and stopping the bundled local backend.

TubeMaxx is one Linux app, but internally it is still two parts:

* this GTK4 interface, and
* the original Python/FastAPI download engine (``tubemaxx_backend``).

On launch the interface starts the engine as a child process bound to
``127.0.0.1`` on a free port, waits until it answers ``/api/health``,
and stops it again when the window closes.  Nothing is exposed to the
network and no separate server has to be running.

Developers can point the UI at an already-running backend instead by
setting ``TUBEMAXX_BACKEND_URL=http://127.0.0.1:8000``.
"""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BACKEND_STARTUP_TIMEOUT_SECONDS = 30


class BackendStartupError(Exception):
    """The bundled backend could not be started."""


def _find_free_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe_socket:
        probe_socket.bind(("127.0.0.1", 0))
        return int(probe_socket.getsockname()[1])


def _backend_data_directory() -> Path:
    data_home = os.environ.get("XDG_DATA_HOME")
    base_directory = Path(data_home) if data_home else Path.home() / ".local" / "share"
    return base_directory / "tubemaxx" / "backend-data"


def _backend_log_file_path() -> Path:
    state_home = os.environ.get("XDG_STATE_HOME")
    base_directory = Path(state_home) if state_home else Path.home() / ".local" / "state"
    log_directory = base_directory / "tubemaxx"
    log_directory.mkdir(parents=True, exist_ok=True)
    return log_directory / "backend.log"


def _find_tool_executable(tool_name: str, python_executable: str) -> str:
    """Prefer a tool bundled next to the backend Python, then PATH."""
    bundled_tool = Path(python_executable).parent / tool_name
    if bundled_tool.is_file() and os.access(bundled_tool, os.X_OK):
        return str(bundled_tool)
    return shutil.which(tool_name) or tool_name


def _python_can_run_backend(python_executable: str) -> bool:
    """True when this interpreter can import the backend dependencies."""
    try:
        check_result = subprocess.run(
            [python_executable, "-c", "import uvicorn, yt_dlp"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return check_result.returncode == 0


def find_backend_python_executable() -> str:
    """Find a Python that has FastAPI/uvicorn/yt-dlp installed.

    The .deb creates its private environment at install time for the
    system Python, so it normally lives at /usr/lib/tubemaxx/venv.
    ``sys.executable`` alone is not reliable here: a venv interpreter is
    a symlink to /usr/bin/python3, and if that system Python is a
    different version than the one the environment was built for, its
    site-packages are invisible and uvicorn "disappears".
    """
    candidate_executables = [
        os.environ.get("TUBEMAXX_BACKEND_PYTHON"),
        "/usr/lib/tubemaxx/venv/bin/python",
        sys.executable,
        shutil.which("python3"),
    ]
    seen_candidates: set[str] = set()
    for candidate_executable in candidate_executables:
        if not candidate_executable or candidate_executable in seen_candidates:
            continue
        seen_candidates.add(candidate_executable)
        if Path(candidate_executable).is_file() and _python_can_run_backend(
            candidate_executable
        ):
            return candidate_executable
    raise BackendStartupError(
        "TubeMaxx backend could not start: no Python with uvicorn and "
        "yt-dlp was found. Reinstalling the .deb rebuilds the private "
        "environment for your system Python "
        "(sudo apt install --reinstall ./tubemaxx_1.0.3_amd64.deb)."
    )


def _last_backend_log_line() -> str:
    """Last non-empty backend log line, for a useful error banner."""
    try:
        log_lines = _backend_log_file_path().read_text(
            encoding="utf-8", errors="replace"
        ).splitlines()
    except OSError:
        return ""
    for log_line in reversed(log_lines):
        if log_line.strip():
            return log_line.strip()[-200:]
    return ""


class LocalBackendProcess:
    """Owns the backend child process for the lifetime of the window."""

    def __init__(self) -> None:
        self.backend_base_url: str | None = None
        self._backend_process: subprocess.Popen | None = None
        self._backend_log_file = None

    def start(self) -> str:
        """Start the backend (or adopt an external one) and return its URL."""
        external_backend_url = os.environ.get("TUBEMAXX_BACKEND_URL")
        if external_backend_url:
            self.backend_base_url = external_backend_url.rstrip("/")
            return self.backend_base_url

        backend_port = _find_free_loopback_port()
        self.backend_base_url = f"http://127.0.0.1:{backend_port}"

        backend_python_executable = find_backend_python_executable()
        package_parent_directory = Path(__file__).resolve().parent.parent
        backend_environment = {
            **os.environ,
            "PYTHONPATH": os.pathsep.join(
                filter(None, [str(package_parent_directory), os.environ.get("PYTHONPATH", "")])
            ),
            "TUBEMAX_HOST": "127.0.0.1",
            "TUBEMAX_PORT": str(backend_port),
            "TUBEMAX_DATA_DIR": str(_backend_data_directory()),
            "TUBEMAX_YTDLP_PATH": _find_tool_executable("yt-dlp", backend_python_executable),
            "TUBEMAX_FFMPEG_PATH": _find_tool_executable("ffmpeg", backend_python_executable),
            "TUBEMAX_FFPROBE_PATH": _find_tool_executable("ffprobe", backend_python_executable),
            "TUBEMAX_LOG_LEVEL": "info",
        }
        _backend_data_directory().mkdir(parents=True, exist_ok=True)

        try:
            self._backend_log_file = _backend_log_file_path().open("ab")
            self._backend_process = subprocess.Popen(
                [
                    backend_python_executable,
                    "-m",
                    "uvicorn",
                    "tubemaxx_backend.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(backend_port),
                    "--no-proxy-headers",
                ],
                env=backend_environment,
                stdout=self._backend_log_file,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        except OSError as launch_error:
            raise BackendStartupError(
                f"TubeMaxx backend could not start. {launch_error}"
            ) from launch_error

        self._wait_until_healthy()
        return self.backend_base_url

    def _wait_until_healthy(self) -> None:
        health_url = f"{self.backend_base_url}/api/health"
        startup_deadline = time.monotonic() + BACKEND_STARTUP_TIMEOUT_SECONDS
        while time.monotonic() < startup_deadline:
            if self._backend_process is not None and self._backend_process.poll() is not None:
                last_log_line = _last_backend_log_line()
                raise BackendStartupError(
                    "TubeMaxx backend could not start"
                    + (f": {last_log_line}" if last_log_line else ".")
                    + f" See the log at {_backend_log_file_path()}."
                )
            try:
                with urllib.request.urlopen(health_url, timeout=2) as health_response:
                    if health_response.status == 200:
                        return
            except (urllib.error.URLError, TimeoutError, OSError):
                time.sleep(0.25)
        raise BackendStartupError(
            "TubeMaxx backend did not become ready in time. "
            f"See the log at {_backend_log_file_path()}."
        )

    def stop(self) -> None:
        """Stop the backend child process; safe to call more than once."""
        if self._backend_process is not None and self._backend_process.poll() is None:
            self._backend_process.terminate()
            try:
                self._backend_process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self._backend_process.kill()
                self._backend_process.wait(timeout=5)
        self._backend_process = None
        if self._backend_log_file is not None:
            self._backend_log_file.close()
            self._backend_log_file = None
