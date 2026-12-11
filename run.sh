#!/usr/bin/env bash
# Run TubeMaxx from a source checkout.
#
# First run creates .venv (with access to the system GTK4 bindings)
# and installs the backend dependencies into it.  Later runs start
# immediately.
set -euo pipefail
cd "$(dirname "$0")"

if ! python3 -c "import gi; gi.require_version('Gtk', '4.0'); import cairo" 2>/dev/null; then
    echo "TubeMaxx needs the system GTK4 Python bindings. Install them with:" >&2
    echo "  sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 ffmpeg" >&2
    exit 1
fi

if [ ! -x .venv/bin/python ]; then
    python3 -m venv --system-site-packages .venv
fi
if ! .venv/bin/python -c "import uvicorn, yt_dlp" 2>/dev/null; then
    .venv/bin/pip install -r backend-requirements.txt
fi

export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export TUBEMAXX_ASSETS_DIR="$PWD/data"
exec .venv/bin/python -m tubemaxx.main "$@"
