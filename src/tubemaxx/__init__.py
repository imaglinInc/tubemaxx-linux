"""TubeMaxx — native GTK4 Linux application.

Package layout (read this first if you are new to the codebase):

    tubemaxx/
        main.py             Application entry point (Gtk.Application)
        models.py           Plain data classes shared by every layer
        formatting.py       Human-readable text (sizes, durations, views…)
        themes.py           The 12 colour themes + generated GTK CSS
        settings_store.py   Theme / download-folder choices on disk
        backend_process.py  Starts and stops the bundled local backend
        backend_client.py   HTTP client for that backend
        media_analysis.py   Link parsing + analysis/size normalisation
        download_jobs.py    Download-job normalisation
        ui/                 Every GTK4 widget and screen
"""

APPLICATION_ID = "me.imaglin.TubeMaxx"
APPLICATION_NAME = "TubeMaxx"
APPLICATION_VERSION = "1.0.3"
