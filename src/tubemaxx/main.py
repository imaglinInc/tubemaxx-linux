"""TubeMaxx application entry point.

Starts the bundled local backend, applies the saved theme and opens
the main window.  Run it with::

    python3 -m tubemaxx.main
    # or, once installed:
    tubemaxx
"""

from __future__ import annotations

import signal
import sys
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from tubemaxx import APPLICATION_ID, APPLICATION_NAME, APPLICATION_VERSION  # noqa: E402
from tubemaxx.backend_client import TubeMaxxBackendClient  # noqa: E402
from tubemaxx.backend_process import BackendStartupError, LocalBackendProcess  # noqa: E402
from tubemaxx.resources import find_asset_file  # noqa: E402
from tubemaxx.settings_store import load_user_settings  # noqa: E402
from tubemaxx.themes import build_theme_css, find_theme  # noqa: E402
from tubemaxx.ui.main_window import TubeMaxxMainWindow  # noqa: E402


class TubeMaxxApplication(Gtk.Application):
    """The GTK4 application object (one instance, one window)."""

    def __init__(self) -> None:
        super().__init__(application_id=APPLICATION_ID)
        self.main_window: TubeMaxxMainWindow | None = None
        self.backend_process = LocalBackendProcess()
        self.theme_css_provider = Gtk.CssProvider()
        self.user_settings = load_user_settings(
            system_prefers_dark=self._system_prefers_dark_theme()
        )

    @staticmethod
    def _system_prefers_dark_theme() -> bool:
        gtk_settings = Gtk.Settings.get_default()
        return bool(
            gtk_settings is not None
            and gtk_settings.get_property("gtk-application-prefer-dark-theme")
        )

    def do_activate(self) -> None:
        if self.main_window is not None:
            self.main_window.present()
            return

        self._register_bundled_icons()
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display,
                self.theme_css_provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )
        self.apply_theme(self.user_settings.theme_id)

        self.main_window = TubeMaxxMainWindow(
            application=self,
            backend_client=None,
            backend_error_message=None,
            user_settings=self.user_settings,
        )
        self.main_window.present()
        # Start the download engine without freezing the first paint.
        threading.Thread(target=self._start_backend_in_background, daemon=True).start()

    def _register_bundled_icons(self) -> None:
        display = Gdk.Display.get_default()
        if display is None:
            return
        icon_theme = Gtk.IconTheme.get_for_display(display)
        hero_file_path = find_asset_file("hero.svg")
        if hero_file_path is not None:
            bundled_icons_directory = hero_file_path.parent / "icons"
            if bundled_icons_directory.is_dir():
                icon_theme.add_search_path(str(bundled_icons_directory))

    def _start_backend_in_background(self) -> None:
        try:
            backend_base_url = self.backend_process.start()
        except BackendStartupError as startup_error:
            GLib.idle_add(self._handle_backend_startup_failed, str(startup_error))
            return
        backend_client = TubeMaxxBackendClient(backend_base_url)
        GLib.idle_add(self._handle_backend_ready, backend_client)

    def _handle_backend_ready(self, backend_client: TubeMaxxBackendClient) -> bool:
        if self.main_window is not None:
            self.main_window.set_backend_client(backend_client)
        return False

    def _handle_backend_startup_failed(self, error_message: str) -> bool:
        if self.main_window is not None:
            self.main_window.set_backend_error(error_message)
        return False

    def apply_theme(self, theme_id: str) -> None:
        """Reload the stylesheet for the chosen theme (instant switch)."""
        theme = find_theme(theme_id)
        self.theme_css_provider.load_from_string(build_theme_css(theme))
        gtk_settings = Gtk.Settings.get_default()
        if gtk_settings is not None:
            gtk_settings.set_property(
                "gtk-application-prefer-dark-theme", theme.mode == "dark"
            )

    def do_shutdown(self) -> None:
        self.backend_process.stop()
        Gtk.Application.do_shutdown(self)


def main(argv: list[str] | None = None) -> int:
    command_line_arguments = list(sys.argv[1:] if argv is None else argv)
    if command_line_arguments in (["--version"], ["-V"]):
        print(f"{APPLICATION_NAME} {APPLICATION_VERSION}")
        return 0
    if command_line_arguments in (["--help"], ["-h"]):
        print(
            f"{APPLICATION_NAME} {APPLICATION_VERSION} — download videos from anywhere.\n"
            "Usage: tubemaxx [--version]\n"
            "Environment: TUBEMAXX_BACKEND_URL  use an already-running backend\n"
            "             TUBEMAXX_ASSETS_DIR   directory containing hero.svg"
        )
        return 0
    application = TubeMaxxApplication()
    # Ctrl+C / SIGTERM must also stop the backend child process,
    # which only happens through the normal Gtk shutdown path.
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, application.quit)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, application.quit)
    return application.run([sys.argv[0], *command_line_arguments])


if __name__ == "__main__":
    raise SystemExit(main())
