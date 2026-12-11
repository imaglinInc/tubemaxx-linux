# TubeMaxx — Native GTK4 Linux App

**Download Videos from Anywhere — up to 8K video, 320 kbps audio, no sign-up, no tracking.**

> Made by [IMAGLIN](https://imaglin.me/) — *Imagination Redefined.*

This is the complete Linux version of TubeMaxx. The Tauri shell, React,
Vite and Tailwind are **removed**. The exact same UI — home screen,
download options, settings with 12 themes, FAQ, download history — is
now built entirely from native **GTK4 components** (Python + PyGObject),
and the original Python/FastAPI download engine runs bundled inside the
app as a private local process.

---

## Install (Ubuntu / Debian)

```bash
sudo apt install ./tubemaxx_1.0.3_amd64.deb
tubemaxx            # or launch "TubeMaxx" from the app grid
```

The `.deb` is self-contained: it ships FastAPI + yt-dlp wheels for
Python 3.11-3.14 and creates its private environment
(`/usr/lib/tubemaxx/venv`) at install time for your system Python —
offline, no downloads needed. It only depends on system packages:
`python3 (>= 3.11)`, `python3-venv`, `python3-gi`,
`python3-gi-cairo`, `gir1.2-gtk-4.0` and `ffmpeg`.

> **Upgrading from 1.0.0?** That build shipped a pre-built environment
> for Python 3.12 only, so on other Python versions the backend failed
> with `No module named uvicorn`. Install 1.0.1 over it
> (`sudo apt install ./tubemaxx_1.0.3_amd64.deb`) and it is fixed.

## Run from source

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 ffmpeg
./run.sh
```

`run.sh` creates `.venv` on first run (with access to the system GTK4
bindings), installs `backend-requirements.txt` into it, and starts the
app. Later runs start immediately.

## Build the .deb yourself

```bash
sudo apt install meson ninja-build python3-venv dpkg-dev
./packaging/build-deb.sh
# -> build/tubemaxx_1.0.3_amd64.deb
```

Or install with Meson directly (backend deps then come from your
system Python / `TUBEMAXX_BACKEND_URL`):

```bash
meson setup build/meson --prefix=/usr
meson install -C build/meson
```

## Features (unchanged from the original)

- 🎬 **Video up to 8K (4320p)** — MP4, MKV and WEBM, up to 120 fps
- 🎵 **Audio up to 320 kbps** — MP3, M4A and FLAC, with convert switch
- 📃 **Playlists** — single video or the whole playlist, entry list,
  total size estimates, playlist ZIP saving
- 📏 **Real sizes** — approximate size under every format/quality/fps chip
- 🎨 **12 themes** — Violet, Midnight Violet, Ocean, Deep Ocean, Forest,
  Emerald Night, Sunset, Ember, Rose, Plum Noir, Paper Mono, AMOLED
- ⚙️ **Download location** — Downloads folder, a chosen folder, or ask
  every time (native GTK4 file dialogs)
- 📱 **Responsive** — two-column layout on wide windows, the original
  stacked mobile layout on narrow windows
- 🔒 **Private by design** — no sign-up, no tracking; the backend only
  ever listens on `127.0.0.1` and dies with the window

Settings live in `~/.config/tubemaxx/settings.json`; backend data in
`~/.local/share/tubemaxx/`; backend log in
`~/.local/state/tubemaxx/backend.log`.

---

## What was analysed, and what changed

The uploaded project had three parts:

| Original part | What it was | In this Linux app |
| --- | --- | --- |
| `frontend/` React + Vite + Tailwind | The whole UI (`App.jsx`, `Faq.jsx`, `space-theme.css`) | Rebuilt widget-by-widget in GTK4 (`src/tubemaxx/ui/`) with the same layout, text, colours and behaviour |
| `@tauri-apps/api` calls in `App.jsx` | `get_download_settings`, `set_download_settings`, `pick_download_folder`, injected API base URL | Replaced by `settings_store.py` (JSON in XDG config), `Gtk.FileDialog`, and `backend_process.py` |
| `backend/` FastAPI + yt-dlp + FFmpeg | Analyse/download engine with capability-cookie auth | Kept as-is, renamed from the generic `app` package to `tubemaxx_backend`, started/stopped by the GTK4 app on a free loopback port |
| `frontend/src/lib/spaceApi.js` | Link parsing, capability/size normalisation, job normalisation | Ported 1:1 to `media_analysis.py` + `download_jobs.py` |
| `frontend/src/api/client.js` | Cookie-aware API client | Ported to `backend_client.py` (stdlib `urllib` + cookie jar) |
| `frontend/src/space-theme.css` | 12 themes via CSS variables + `color-mix()` | Same palettes in `themes.py`; tints are mixed in Python because GTK CSS has no `color-mix()` |

Only three visible adaptations were unavoidable, and each keeps the
original meaning:

1. Settings said *"Browser default — saves to your browser's Downloads
   folder"*; a native app has no browser, so it now says
   *"Downloads folder — saves to your Downloads folder"*.
2. The word **Anywhere** in the headline was gradient-clipped text;
   GTK labels cannot clip a gradient to text, so it uses the theme's
   secondary colour (the gradient's end colour).
3. The Satoshi/Chillax webfonts were loaded from a CDN; the native app
   uses the system sans font instead of phoning home for fonts.

## Project structure

```
tubemaxx-linux/
├── run.sh                        # run from a source checkout
├── meson.build                   # system install layout
├── backend-requirements.txt      # FastAPI / yt-dlp pins (from original)
├── data/
│   ├── hero.svg                  # home-screen artwork (original)
│   ├── bolt.svg                  # header logo bolt
│   ├── me.imaglin.TubeMaxx.desktop
│   ├── me.imaglin.TubeMaxx.metainfo.xml
│   └── icons/…/me.imaglin.TubeMaxx.svg
├── packaging/
│   ├── build-deb.sh              # builds the .deb
│   └── tubemaxx-launcher.sh.in   # /usr/bin/tubemaxx
├── src/
│   ├── tubemaxx/                 # GTK4 interface
│   │   ├── main.py               # Gtk.Application entry point
│   │   ├── models.py             # MediaAnalysis, DownloadJob, …
│   │   ├── formatting.py         # "1:05", "~52.8 MB", "1.2M views"
│   │   ├── themes.py             # 12 palettes + generated GTK CSS
│   │   ├── settings_store.py     # theme/folder choices on disk
│   │   ├── backend_process.py    # starts/stops the bundled engine
│   │   ├── backend_client.py     # HTTP client (cookie-aware)
│   │   ├── media_analysis.py     # link parsing, sizes, selection
│   │   ├── download_jobs.py      # job normalisation, start/cancel
│   │   ├── resources.py          # finding bundled artwork
│   │   └── ui/
│   │       ├── main_window.py    # window, header, state, actions
│   │       ├── home_screen.py    # headline, link form, history, FAQ
│   │       ├── options_screen.py # thumbnail, chips, download button
│   │       ├── settings_screen.py# location cards + theme grid
│   │       ├── faq_section.py    # FAQ accordion + feedback buttons
│   │       ├── job_widgets.py    # progress card + history row
│   │       └── common_widgets.py # chips, pills, banners, switches
│   └── tubemaxx_backend/         # original FastAPI engine (renamed)
└── tests/
    └── test_tubemaxx_core.py     # unit tests (no display/network)
```

## Naming convention

The codebase follows one convention everywhere so a human developer can
read it without guessing:

- **Modules** are `snake_case` and say what they contain
  (`backend_client.py`, `settings_screen.py`) — no generic `app`, `utils`
  or `misc`.
- **Classes** are `PascalCase` nouns (`TubeMaxxMainWindow`,
  `DownloadJob`, `ThemePalette`).
- **Functions and methods** are `snake_case` verbs
  (`analyze_pasted_link`, `save_completed_job`, `make_chip_button`).
- **Constants** are `UPPER_SNAKE_CASE` (`VIDEO_CONTAINER_ORDER`,
  `TERMINAL_JOB_STATUSES`).
- **Widget variables end with their kind** (`url_entry`,
  `download_button`, `history_section_box`, `theme_toggle_button`), so
  you always know what you are holding.
- **Booleans read as a yes/no question** (`is_playlist_scope`,
  `can_be_saved`, `show_playlist_paste_form`).
- **Event handlers** are named `_handle_<thing>_<event>`
  (`_handle_folder_chosen`, `_handle_analysis_failed`).
- Screens render state and call back into the main window; they never
  talk to the backend directly. The main window owns state and actions,
  exactly like the original `App` component did.

## Development

```bash
# Unit tests (core logic only, no display needed)
PYTHONPATH=src python3 -m unittest discover -s tests -v

# Point the UI at an already-running backend instead of the bundled one
TUBEMAXX_BACKEND_URL=http://127.0.0.1:8000 ./run.sh

# Test the narrow (mobile) layout
TUBEMAXX_WINDOW_SIZE=480x950 ./run.sh
```

## License

MIT — same as the original TubeMaxx project.
