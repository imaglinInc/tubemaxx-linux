"""Main window: header, screen navigation and application state.

This is the GTK4 counterpart of the original ``App`` component.  It
owns the state (current screen, analysis, selection, jobs, settings)
and the actions (analyse, download, cancel, save); the screens in
this package only render that state and call back into here.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402

from tubemaxx.backend_client import BackendApiError, TubeMaxxBackendClient  # noqa: E402
from tubemaxx.download_jobs import (  # noqa: E402
    cancel_download_job,
    merge_job_snapshot,
    refresh_download_job,
    start_download_job,
)
from tubemaxx.formatting import format_file_size, resolution_labels  # noqa: E402
from tubemaxx.media_analysis import (  # noqa: E402
    analyze_link,
    bitrate_options_for,
    initial_download_selection,
)
from tubemaxx.models import (  # noqa: E402
    BackendHealth,
    DownloadJob,
    DownloadSelection,
    MediaAnalysis,
)
from tubemaxx.resources import find_asset_file  # noqa: E402
from tubemaxx.settings_store import (  # noqa: E402
    SAVE_MODE_ASK,
    SAVE_MODE_FOLDER,
    UserSettings,
    default_download_directory,
    save_user_settings,
)
from tubemaxx.themes import find_theme  # noqa: E402
from tubemaxx.ui.common_widgets import (  # noqa: E402
    clear_box_children,
    make_banner,
    make_icon,
    make_icon_button,
    make_label,
    open_external_url,
    run_in_background,
)
from tubemaxx.ui.home_screen import HomeScreen  # noqa: E402
from tubemaxx.ui.options_screen import OptionsScreen  # noqa: E402
from tubemaxx.ui.settings_screen import SettingsScreen  # noqa: E402

SCREEN_HOME = "home"
SCREEN_OPTIONS = "options"
SCREEN_SETTINGS = "settings"

WIDE_LAYOUT_MIN_WIDTH = 1024


class TubeMaxxMainWindow(Gtk.ApplicationWindow):
    """The one window of the app, with home/options/settings screens."""

    def __init__(
        self,
        application: Gtk.Application,
        backend_client: TubeMaxxBackendClient | None,
        backend_error_message: str | None,
        user_settings: UserSettings,
    ) -> None:
        super().__init__(application=application, title="TubeMaxx")
        self.add_css_class("tubemaxx-window")
        # TUBEMAXX_WINDOW_SIZE=480x900 is handy for testing narrow layouts.
        window_size = os.environ.get("TUBEMAXX_WINDOW_SIZE", "1280x860")
        try:
            window_width, window_height = (int(part) for part in window_size.split("x"))
        except ValueError:
            window_width, window_height = 1280, 860
        self.set_default_size(window_width, window_height)
        self.set_size_request(420, 560)

        self.backend_client = backend_client
        self.user_settings = user_settings

        # --- application state (mirrors the original App component) ---
        self.current_screen = SCREEN_HOME
        self.screen_before_settings = SCREEN_HOME
        self.home_mode = "video"
        self.video_analysis: MediaAnalysis | None = None
        self.playlist_analysis: MediaAnalysis | None = None
        self.scope = "video"                       # "video" or "playlist"
        self.show_playlist_paste_form = False
        self.playlist_error_message: str | None = None
        self.selection: DownloadSelection | None = None
        self.download_error_message: str | None = None
        self.active_job: DownloadJob | None = None
        self.history_jobs: list[DownloadJob] = []
        self.location_message: tuple[str, str] | None = None
        self.save_notice: tuple[str, str] | None = None
        self.saving_job_id: str | None = None
        self.saved_job_ids: set[str] = set()
        self.backend_health: BackendHealth | None = (
            BackendHealth(is_online=False, error_message=backend_error_message)
            if backend_error_message
            else None
        )
        self.is_analyzing = False
        self.is_analyzing_playlist = False
        self.is_analyzing_video_entry = False
        self.is_starting_download = False
        self.is_cancelling_download = False
        self.is_choosing_folder = False
        self._is_polling_active_job = False
        self._save_notice_timeout_id: int | None = None
        self._last_window_width = 0

        self._build_window_layout()
        self._refresh_header()
        self._refresh_banners()
        self.home_screen.refresh_download_history([], None, set())

        GLib.timeout_add(1200, self._poll_active_job)
        GLib.timeout_add(30000, self._check_backend_health_periodically)
        self._check_backend_health()

    # ------------------------------------------------------------------
    # Window layout
    # ------------------------------------------------------------------

    def _build_window_layout(self) -> None:
        page_scrolled_window = Gtk.ScrolledWindow()
        page_scrolled_window.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.page_scrolled_window = page_scrolled_window
        self.set_child(page_scrolled_window)

        self.page_content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.page_content_box.set_margin_start(40)
        self.page_content_box.set_margin_end(40)
        page_scrolled_window.set_child(self.page_content_box)

        self.page_content_box.append(self._build_header())

        self.banner_container_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.page_content_box.append(self.banner_container_box)

        self.screen_stack = Gtk.Stack()
        # Without this the stack reserves the tallest screen's height
        # (home + FAQ) on every screen, leaving a huge blank scroll
        # area under options/settings.
        self.screen_stack.set_hhomogeneous(False)
        self.screen_stack.set_vhomogeneous(False)
        self.screen_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.screen_stack.set_transition_duration(250)
        self.home_screen = HomeScreen(self)
        self.options_screen = OptionsScreen(self)
        self.settings_screen = SettingsScreen(self)
        self.screen_stack.add_named(self.home_screen, SCREEN_HOME)
        self.screen_stack.add_named(self.options_screen, SCREEN_OPTIONS)
        self.screen_stack.add_named(self.settings_screen, SCREEN_SETTINGS)
        self.screen_stack.set_visible_child_name(SCREEN_HOME)
        self.page_content_box.append(self.screen_stack)

        self.page_content_box.append(self._build_footer())

    def _build_header(self) -> Gtk.Box:
        header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        header_box.set_margin_top(16)
        header_box.set_margin_bottom(16)

        self.back_button = make_icon_button(
            "go-previous-symbolic",
            "Back",
            self._handle_back_clicked,
            css_class="back-button",
            pixel_size=20,
        )
        self.back_button.set_visible(False)
        header_box.append(self.back_button)

        logo_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        bolt_image_path = find_asset_file("bolt.svg")
        if bolt_image_path is not None:
            bolt_picture = Gtk.Picture.new_for_filename(str(bolt_image_path))
            bolt_picture.set_size_request(26, 26)
            bolt_picture.set_content_fit(Gtk.ContentFit.CONTAIN)
            logo_box.append(bolt_picture)
        else:
            logo_box.append(make_label("⚡", "logo-bolt"))
        logo_box.append(make_label("TubeMaxx", "logo-text"))
        header_box.append(logo_box)

        header_spacer_box = Gtk.Box()
        header_spacer_box.set_hexpand(True)
        header_box.append(header_spacer_box)

        self.settings_button = make_icon_button(
            "emblem-system-symbolic", "Settings", self.open_settings, pixel_size=24
        )
        header_box.append(self.settings_button)
        self.theme_toggle_button = Gtk.Button()
        self.theme_toggle_button.add_css_class("icon-button")
        self.theme_toggle_button.connect(
            "clicked", lambda _button: self.toggle_light_dark_theme()
        )
        header_box.append(self.theme_toggle_button)
        return header_box

    def _build_footer(self) -> Gtk.Box:
        footer_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        footer_box.set_halign(Gtk.Align.CENTER)
        footer_box.set_margin_top(40)
        footer_box.set_margin_bottom(24)
        footer_box.append(make_label("Made by", "footer-label"))
        imaglin_link_button = Gtk.Button(label="IMAGLIN")
        imaglin_link_button.add_css_class("imaglin-link")
        imaglin_link_button.connect(
            "clicked", lambda _button: open_external_url("https://imaglin.me/")
        )
        footer_box.append(imaglin_link_button)
        return footer_box

    def do_size_allocate(self, width: int, height: int, baseline: int) -> None:
        Gtk.ApplicationWindow.do_size_allocate(self, width, height, baseline)
        if width == self._last_window_width or width <= 0:
            return
        self._last_window_width = width
        use_wide_layout = width >= WIDE_LAYOUT_MIN_WIDTH
        # Same container as the site:
        # max-w-md px-5, sm:max-w-2xl, lg:max-w-[1440px] lg:px-10,
        # xl:max-w-[1680px] xl:px-14, 2xl:max-w-[1920px] 2xl:px-20.
        if width >= 1536:
            container_max_width, page_padding = 1920, 80
        elif width >= 1280:
            container_max_width, page_padding = 1680, 56
        elif width >= 1024:
            container_max_width, page_padding = 1440, 40
        elif width >= 640:
            container_max_width, page_padding = 672, 20
        else:
            container_max_width, page_padding = 448, 20
        content_width = min(width, container_max_width) - 2 * page_padding
        page_margin = max(page_padding, (width - content_width) // 2)
        self.page_content_box.set_margin_start(page_margin)
        self.page_content_box.set_margin_end(page_margin)
        self.home_screen.set_wide_layout(use_wide_layout)
        self.home_screen.set_content_width(content_width)
        self.options_screen.set_wide_layout(use_wide_layout)
        if width >= 1280:
            theme_grid_columns = 6
        elif width >= 1024:
            theme_grid_columns = 4
        elif width >= 640:
            theme_grid_columns = 3
        else:
            theme_grid_columns = 2
        self.settings_screen.set_theme_grid_columns(theme_grid_columns)

    # ------------------------------------------------------------------
    # Navigation, header, banners
    # ------------------------------------------------------------------

    def go_to_screen(self, screen_name: str) -> None:
        if screen_name != SCREEN_OPTIONS and self.save_notice is not None:
            self._clear_save_notice()
        self.current_screen = screen_name
        self.screen_stack.set_visible_child_name(screen_name)
        self._refresh_header()
        self._refresh_banners()
        adjustment = self.page_scrolled_window.get_vadjustment()
        if adjustment is not None:
            adjustment.set_value(0)

    def _handle_back_clicked(self) -> None:
        if self.current_screen == SCREEN_OPTIONS:
            self.go_to_screen(SCREEN_HOME)
        elif self.current_screen == SCREEN_SETTINGS:
            self.go_to_screen(self.screen_before_settings)

    def open_settings(self) -> None:
        if self.current_screen != SCREEN_SETTINGS:
            self.screen_before_settings = self.current_screen
        self.settings_screen.refresh()
        self.go_to_screen(SCREEN_SETTINGS)

    def _refresh_header(self) -> None:
        self.back_button.set_visible(self.current_screen in (SCREEN_OPTIONS, SCREEN_SETTINGS))
        current_theme = find_theme(self.user_settings.theme_id)
        is_dark_theme = current_theme.mode == "dark"
        self.theme_toggle_button.set_child(
            make_icon(
                "weather-clear-symbolic" if is_dark_theme else "weather-clear-night-symbolic",
                24,
            )
        )
        toggle_label = "Switch to light mode" if is_dark_theme else "Switch to dark mode"
        self.theme_toggle_button.set_tooltip_text(toggle_label)
        self.theme_toggle_button.update_property(
            [Gtk.AccessibleProperty.LABEL], [toggle_label]
        )

    def _refresh_banners(self) -> None:
        clear_box_children(self.banner_container_box)
        if self.save_notice is not None:
            notice_kind, notice_text = self.save_notice
            save_notice_banner = make_banner(
                notice_text, notice_kind, on_dismiss=self._clear_save_notice
            )
            save_notice_banner.set_margin_bottom(16)
            self.banner_container_box.append(save_notice_banner)
        if self.backend_health is not None and not self.backend_health.is_online:
            offline_banner = make_banner(
                self.backend_health.error_message or "Download backend is offline.",
                "warning",
                icon_name="network-offline-symbolic",
            )
            offline_banner.set_margin_bottom(16)
            self.banner_container_box.append(offline_banner)

    def _show_save_notice(self, notice_kind: str, notice_text: str) -> None:
        self.save_notice = (notice_kind, notice_text)
        self._refresh_banners()
        if self._save_notice_timeout_id is not None:
            GLib.source_remove(self._save_notice_timeout_id)
        self._save_notice_timeout_id = GLib.timeout_add_seconds(
            6, self._expire_save_notice
        )

    def _expire_save_notice(self) -> bool:
        self._save_notice_timeout_id = None
        self.save_notice = None
        self._refresh_banners()
        return False

    def _clear_save_notice(self) -> None:
        if self._save_notice_timeout_id is not None:
            GLib.source_remove(self._save_notice_timeout_id)
            self._save_notice_timeout_id = None
        self.save_notice = None
        self._refresh_banners()

    # ------------------------------------------------------------------
    # Theme and settings
    # ------------------------------------------------------------------

    def select_theme(self, theme_id: str) -> None:
        self.user_settings.theme_id = find_theme(theme_id).theme_id
        save_user_settings(self.user_settings)
        application = self.get_application()
        if application is not None and hasattr(application, "apply_theme"):
            application.apply_theme(self.user_settings.theme_id)
        self._refresh_header()
        self.settings_screen.refresh()

    def toggle_light_dark_theme(self) -> None:
        current_theme = find_theme(self.user_settings.theme_id)
        self.select_theme(current_theme.paired_theme_id)

    def select_save_mode(self, save_mode: str) -> None:
        self.location_message = None
        if save_mode == SAVE_MODE_FOLDER:
            if self.user_settings.download_folder:
                self._apply_save_mode(SAVE_MODE_FOLDER)
                self.location_message = (
                    "info",
                    f"Downloads will be saved into “{self.user_settings.download_folder}”.",
                )
            else:
                self.choose_download_folder()
                return
        else:
            self._apply_save_mode(save_mode)
        self.settings_screen.refresh()

    def _apply_save_mode(self, save_mode: str) -> None:
        self.user_settings.save_mode = save_mode
        save_user_settings(self.user_settings)

    def choose_download_folder(self) -> None:
        self.is_choosing_folder = True
        self.settings_screen.refresh()
        folder_dialog = Gtk.FileDialog()
        folder_dialog.set_title("Choose download folder")
        folder_dialog.set_modal(True)
        if self.user_settings.download_folder:
            folder_dialog.set_initial_folder(
                Gio.File.new_for_path(self.user_settings.download_folder)
            )
        folder_dialog.select_folder(self, None, self._handle_folder_chosen)

    def _handle_folder_chosen(self, folder_dialog: Gtk.FileDialog, async_result) -> None:
        self.is_choosing_folder = False
        try:
            chosen_folder = folder_dialog.select_folder_finish(async_result)
        except GLib.Error:
            chosen_folder = None
        if chosen_folder is not None and chosen_folder.get_path():
            chosen_folder_path = chosen_folder.get_path()
            self.user_settings.download_folder = chosen_folder_path
            self._apply_save_mode(SAVE_MODE_FOLDER)
            self.location_message = (
                "info",
                f"Downloads will be saved into “{chosen_folder_path}”.",
            )
        self.settings_screen.refresh()

    def remove_download_folder(self) -> None:
        self.user_settings.download_folder = None
        if self.user_settings.save_mode == SAVE_MODE_FOLDER:
            self.user_settings.save_mode = "default"
        save_user_settings(self.user_settings)
        self.location_message = (
            "info",
            "Download folder removed. Files will save to your Downloads folder.",
        )
        self.settings_screen.refresh()

    def save_button_suffix(self) -> str:
        if self.user_settings.save_mode == SAVE_MODE_FOLDER and self.user_settings.download_folder:
            return f" to {Path(self.user_settings.download_folder).name}"
        if self.user_settings.save_mode == SAVE_MODE_ASK:
            return "…"
        return ""

    # ------------------------------------------------------------------
    # Backend health and job polling
    # ------------------------------------------------------------------

    def set_backend_client(self, backend_client: TubeMaxxBackendClient) -> None:
        """Called once the bundled backend has started successfully."""
        self.backend_client = backend_client
        self.backend_health = None
        self._refresh_banners()
        self._check_backend_health()

    def set_backend_error(self, error_message: str) -> None:
        """Called when the bundled backend could not be started."""
        self.backend_health = BackendHealth(
            is_online=False, error_message=error_message
        )
        self._refresh_banners()

    def _check_backend_health(self) -> None:
        if self.backend_client is None:
            return
        run_in_background(
            self.backend_client.get_backend_health,
            self._handle_backend_health_ready,
            lambda _error: None,
        )

    def _handle_backend_health_ready(self, backend_health: BackendHealth) -> None:
        self.backend_health = backend_health
        self._refresh_banners()

    def _check_backend_health_periodically(self) -> bool:
        self._check_backend_health()
        return True

    def _poll_active_job(self) -> bool:
        active_job = self.active_job
        if (
            active_job is None
            or active_job.is_finished
            or self.backend_client is None
            or self._is_polling_active_job
        ):
            return True
        self._is_polling_active_job = True
        backend_client = self.backend_client
        run_in_background(
            lambda: refresh_download_job(backend_client, active_job),
            self._handle_polled_job_ready,
            self._handle_polled_job_failed,
        )
        return True

    def _handle_polled_job_ready(self, refreshed_job: DownloadJob) -> None:
        self._is_polling_active_job = False
        self.active_job = merge_job_snapshot(self.active_job, refreshed_job)
        self.history_jobs = [
            merge_job_snapshot(history_job, refreshed_job)
            if history_job.job_id == refreshed_job.job_id
            else history_job
            for history_job in self.history_jobs
        ]
        self.options_screen.refresh_job_card()
        self._refresh_home_history()

    def _handle_polled_job_failed(self, _poll_error: Exception) -> None:
        self._is_polling_active_job = False

    def _refresh_home_history(self) -> None:
        self.home_screen.refresh_download_history(
            self.history_jobs, self.saving_job_id, self.saved_job_ids
        )

    # ------------------------------------------------------------------
    # Analysing links
    # ------------------------------------------------------------------

    @property
    def current_analysis(self) -> MediaAnalysis | None:
        if self.scope == "playlist":
            return self.playlist_analysis or self.video_analysis
        return self.video_analysis or self.playlist_analysis

    @property
    def is_playlist_scope(self) -> bool:
        analysis = self.current_analysis
        return self.scope == "playlist" and analysis is not None and analysis.is_playlist

    def analyze_pasted_link(self, pasted_link: str, requested_mode: str) -> None:
        if self.backend_client is None:
            self.home_screen.set_url_error(
                "TubeMaxx backend could not start. Restart the app and try again."
            )
            return
        self.is_analyzing = True
        self.home_screen.set_is_analyzing(True)
        backend_client = self.backend_client
        run_in_background(
            lambda: analyze_link(backend_client, pasted_link, requested_mode),
            self._handle_analysis_ready,
            self._handle_analysis_failed,
        )

    def _handle_analysis_ready(self, analysis: MediaAnalysis) -> None:
        self.is_analyzing = False
        self.home_screen.set_is_analyzing(False)
        if analysis.is_playlist:
            self.playlist_analysis = analysis
            self.video_analysis = None
            self.scope = "playlist"
        else:
            self.video_analysis = analysis
            self.playlist_analysis = None
            self.scope = "video"
        self.selection = initial_download_selection(analysis.capabilities)
        self.active_job = None
        self.download_error_message = None
        self.show_playlist_paste_form = False
        self.options_screen.playlist_link_text = ""
        self.playlist_error_message = None
        self.options_screen.refresh()
        self.go_to_screen(SCREEN_OPTIONS)

    def _handle_analysis_failed(self, analysis_error: Exception) -> None:
        self.is_analyzing = False
        self.home_screen.set_is_analyzing(False)
        self.home_screen.set_url_error(
            str(analysis_error) if isinstance(analysis_error, BackendApiError)
            else "Could not analyze that link."
        )

    def switch_scope(self, next_scope: str) -> None:
        if next_scope == self.scope or self.backend_client is None:
            self.options_screen.refresh()
            return
        self.download_error_message = None
        self.playlist_error_message = None
        if next_scope == "video":
            if self.video_analysis is not None:
                self.scope = "video"
                self.selection = initial_download_selection(
                    self.video_analysis.capabilities,
                    active_tab=self.selection.active_tab if self.selection else "video",
                )
                self.options_screen.refresh()
            elif self.playlist_analysis is not None and self.playlist_analysis.entries:
                first_entry_url = self.playlist_analysis.entries[0].url
                if first_entry_url:
                    self._analyze_video_entry(first_entry_url)
            return
        # Switching to the whole playlist.
        if self.playlist_analysis is not None:
            self.scope = "playlist"
            self.selection = initial_download_selection(
                self.playlist_analysis.capabilities,
                active_tab=self.selection.active_tab if self.selection else "video",
            )
            self.options_screen.refresh()
        elif self.video_analysis is not None and self.video_analysis.playlist_url:
            self._analyze_playlist(self.video_analysis.playlist_url)
        else:
            self.show_playlist_paste_form = True
            self.options_screen.refresh()

    def load_playlist_from_link(self, playlist_link: str) -> None:
        clean_playlist_link = playlist_link.strip()
        if not clean_playlist_link:
            self.playlist_error_message = "Paste the playlist link first."
            self.options_screen.refresh()
            return
        self.playlist_error_message = None
        self._analyze_playlist(clean_playlist_link)

    def _analyze_playlist(self, playlist_link: str) -> None:
        if self.backend_client is None:
            return
        self.is_analyzing_playlist = True
        self.options_screen.refresh()
        backend_client = self.backend_client
        run_in_background(
            lambda: analyze_link(backend_client, playlist_link, "playlist"),
            self._handle_playlist_analysis_ready,
            self._handle_playlist_analysis_failed,
        )

    def _handle_playlist_analysis_ready(self, analysis: MediaAnalysis) -> None:
        self.is_analyzing_playlist = False
        self.playlist_analysis = analysis
        self.scope = "playlist"
        self.selection = initial_download_selection(
            analysis.capabilities,
            active_tab=self.selection.active_tab if self.selection else "video",
        )
        self.active_job = None
        self.download_error_message = None
        self.show_playlist_paste_form = False
        self.options_screen.playlist_link_text = ""
        self.playlist_error_message = None
        self.options_screen.refresh()

    def _handle_playlist_analysis_failed(self, analysis_error: Exception) -> None:
        self.is_analyzing_playlist = False
        self.playlist_error_message = (
            str(analysis_error) if isinstance(analysis_error, BackendApiError)
            else "Could not load that playlist."
        )
        self.show_playlist_paste_form = True
        self.options_screen.refresh()

    def _analyze_video_entry(self, video_entry_url: str) -> None:
        if self.backend_client is None:
            return
        self.is_analyzing_video_entry = True
        self.options_screen.refresh()
        backend_client = self.backend_client
        run_in_background(
            lambda: analyze_link(backend_client, video_entry_url, "video"),
            self._handle_video_entry_analysis_ready,
            self._handle_video_entry_analysis_failed,
        )

    def _handle_video_entry_analysis_ready(self, analysis: MediaAnalysis) -> None:
        self.is_analyzing_video_entry = False
        self.video_analysis = analysis
        self.scope = "video"
        self.selection = initial_download_selection(
            analysis.capabilities,
            active_tab=self.selection.active_tab if self.selection else "video",
        )
        self.active_job = None
        self.download_error_message = None
        self.options_screen.refresh()

    def _handle_video_entry_analysis_failed(self, analysis_error: Exception) -> None:
        self.is_analyzing_video_entry = False
        self.download_error_message = (
            str(analysis_error) if isinstance(analysis_error, BackendApiError)
            else "Could not load that video."
        )
        self.options_screen.refresh()

    # ------------------------------------------------------------------
    # Selection, sizes and summary
    # ------------------------------------------------------------------

    def update_selection(self, **selection_changes) -> None:
        if self.selection is None:
            return
        for field_name, field_value in selection_changes.items():
            setattr(self.selection, field_name, field_value)
        self.options_screen.refresh()

    def select_audio_container(self, audio_container: str) -> None:
        analysis = self.current_analysis
        if self.selection is None or analysis is None or analysis.capabilities is None:
            return
        available_bitrates = bitrate_options_for(analysis.capabilities, audio_container)
        current_bitrate = self.selection.audio_bitrate_kbps
        self.selection.audio_container = audio_container
        self.selection.audio_bitrate_kbps = (
            current_bitrate
            if current_bitrate in available_bitrates
            else (available_bitrates[0] if available_bitrates else None)
        )
        self.options_screen.refresh()

    def _size_scale_factor(self) -> float:
        analysis = self.current_analysis
        if not self.is_playlist_scope or analysis is None:
            return 1.0
        if (
            analysis.total_duration_seconds is not None
            and analysis.sample_duration_seconds
        ):
            return analysis.total_duration_seconds / analysis.sample_duration_seconds
        return float(analysis.entry_count or 1)

    def _scaled_size_text(self, size_bytes: int | None) -> str | None:
        if size_bytes is None:
            return None
        formatted_size = format_file_size(round(size_bytes * self._size_scale_factor()))
        return f"~{formatted_size}" if formatted_size else None

    def video_size_text(
        self, container: str | None, height: int | None, frame_rate: int | None
    ) -> str | None:
        analysis = self.current_analysis
        if analysis is None or container is None or height is None:
            return None
        video_sizes = analysis.size_estimates.video_sizes
        exact_match = next(
            (
                size
                for size in video_sizes
                if size.container == container
                and size.height == height
                and size.frame_rate == frame_rate
            ),
            None,
        )
        fallback_match = next(
            (
                size
                for size in video_sizes
                if size.container == container and size.height == height
            ),
            None,
        )
        chosen_size = exact_match or fallback_match
        return self._scaled_size_text(chosen_size.size_bytes if chosen_size else None)

    def audio_size_text(self, container: str | None, bitrate_kbps: int | None) -> str | None:
        analysis = self.current_analysis
        if analysis is None or container is None:
            return None
        if container == "flac":
            return self._scaled_size_text(analysis.size_estimates.flac_size_bytes)
        if bitrate_kbps is None:
            return None
        matching_size = next(
            (
                size
                for size in analysis.size_estimates.audio_sizes
                if size.bitrate_kbps == bitrate_kbps
            ),
            None,
        )
        return self._scaled_size_text(matching_size.size_bytes if matching_size else None)

    def audio_format_size_text(self, container: str) -> str | None:
        analysis = self.current_analysis
        if analysis is None or analysis.capabilities is None or self.selection is None:
            return None
        if container == "flac":
            return self.audio_size_text("flac", None)
        available_bitrates = bitrate_options_for(analysis.capabilities, container)
        chosen_bitrate = (
            self.selection.audio_bitrate_kbps
            if self.selection.audio_bitrate_kbps in available_bitrates
            else (available_bitrates[0] if available_bitrates else None)
        )
        return self.audio_size_text(container, chosen_bitrate)

    def selected_size_text(self) -> str | None:
        if self.selection is None:
            return None
        if self.selection.active_tab == "video":
            return self.video_size_text(
                self.selection.video_container,
                self.selection.resolution_height,
                self.selection.frame_rate,
            )
        return self.audio_size_text(
            self.selection.audio_container, self.selection.audio_bitrate_kbps
        )

    def selection_summary_text(self) -> str:
        selection = self.selection
        analysis = self.current_analysis
        if selection is None:
            return ""
        if selection.active_tab == "video":
            summary_parts = [
                selection.video_container.upper() if selection.video_container else None,
                (
                    resolution_labels(selection.resolution_height)[2]
                    if selection.resolution_height is not None
                    else None
                ),
                f"{selection.frame_rate} fps" if selection.frame_rate is not None else None,
            ]
        else:
            summary_parts = [
                selection.audio_container.upper() if selection.audio_container else None,
                (
                    "Lossless"
                    if selection.audio_container == "flac"
                    else (
                        f"{selection.audio_bitrate_kbps} kbps"
                        if selection.audio_bitrate_kbps is not None
                        else None
                    )
                ),
            ]
        if self.is_playlist_scope and analysis is not None and analysis.entry_count is not None:
            summary_parts.append(f"{analysis.entry_count} videos")
        summary_parts.append(self.selected_size_text())
        return " • ".join(part for part in summary_parts if part)

    # ------------------------------------------------------------------
    # Downloading, cancelling, deleting, saving
    # ------------------------------------------------------------------

    def start_download(self) -> None:
        analysis = self.current_analysis
        selection = self.selection
        if analysis is None or selection is None or self.backend_client is None:
            return
        self.download_error_message = None
        self.is_starting_download = True
        self.options_screen.refresh()

        is_audio_tab = selection.active_tab == "audio"
        if is_audio_tab:
            quality_label = (
                "Lossless"
                if selection.audio_container == "flac"
                else f"{selection.audio_bitrate_kbps or ''} kbps"
            )
            chosen_container = selection.audio_container or "mp3"
        else:
            quality_label = f"{selection.resolution_height or ''}p"
            if selection.frame_rate is not None and selection.frame_rate > 30:
                quality_label += f" · {selection.frame_rate} fps"
            chosen_container = selection.video_container or "mp4"

        backend_client = self.backend_client
        download_arguments = {
            "media_url": analysis.url,
            "mode": "playlist" if self.is_playlist_scope else "video",
            "kind": selection.active_tab,
            "container": chosen_container,
            "max_height": (
                min(4320, max(144, selection.resolution_height))
                if not is_audio_tab and selection.resolution_height is not None
                else None
            ),
            "max_frame_rate": (
                min(120, max(1, selection.frame_rate))
                if not is_audio_tab and selection.frame_rate is not None
                else None
            ),
            "audio_bitrate_kbps": (
                selection.audio_bitrate_kbps
                if is_audio_tab and selection.audio_container != "flac"
                else None
            ),
            "convert_video_to_audio": selection.convert_video_to_audio,
            "title": analysis.title[:500],
            "thumbnail_url": (
                analysis.thumbnail_url
                if analysis.thumbnail_url and len(analysis.thumbnail_url) <= 2048
                else None
            ),
            "quality_label": quality_label,
        }
        run_in_background(
            lambda: start_download_job(backend_client, **download_arguments),
            self._handle_download_started,
            self._handle_download_start_failed,
        )

    def _handle_download_started(self, started_job: DownloadJob) -> None:
        self.is_starting_download = False
        self.active_job = started_job
        self.history_jobs = [
            started_job,
            *[job for job in self.history_jobs if job.job_id != started_job.job_id],
        ]
        self.download_error_message = None
        self.options_screen.refresh()
        self._refresh_home_history()

    def _handle_download_start_failed(self, download_error: Exception) -> None:
        self.is_starting_download = False
        self.download_error_message = (
            str(download_error) if isinstance(download_error, BackendApiError)
            else "Could not start the download."
        )
        self.options_screen.refresh()

    def cancel_active_job(self) -> None:
        if self.active_job is None or self.backend_client is None:
            return
        self.is_cancelling_download = True
        self.options_screen.refresh_job_card()
        backend_client = self.backend_client
        job_to_cancel = self.active_job
        run_in_background(
            lambda: cancel_download_job(backend_client, job_to_cancel),
            self._handle_download_cancelled,
            self._handle_download_cancel_failed,
        )

    def _handle_download_cancelled(self, cancelled_job: DownloadJob) -> None:
        self.is_cancelling_download = False
        self.active_job = merge_job_snapshot(self.active_job, cancelled_job)
        self.history_jobs = [
            merge_job_snapshot(history_job, cancelled_job)
            if history_job.job_id == cancelled_job.job_id
            else history_job
            for history_job in self.history_jobs
        ]
        self.options_screen.refresh_job_card()
        self._refresh_home_history()

    def _handle_download_cancel_failed(self, cancel_error: Exception) -> None:
        self.is_cancelling_download = False
        self.download_error_message = (
            str(cancel_error) if isinstance(cancel_error, BackendApiError)
            else "Could not cancel the download."
        )
        self.options_screen.refresh()

    def delete_history_job(self, job_to_delete: DownloadJob) -> None:
        self.history_jobs = [
            job for job in self.history_jobs if job.job_id != job_to_delete.job_id
        ]
        if self.active_job is not None and self.active_job.job_id == job_to_delete.job_id:
            self.active_job = None
            self.options_screen.refresh_job_card()
        self._refresh_home_history()

    def save_completed_job(self, job_to_save: DownloadJob) -> None:
        if (
            not job_to_save.can_be_saved
            or self.saving_job_id is not None
            or job_to_save.job_id in self.saved_job_ids
            or self.backend_client is None
        ):
            return
        suggested_file_name = _safe_file_name(
            job_to_save.file_name or f"{job_to_save.title}.{job_to_save.container}"
        )
        if job_to_save.is_playlist and not suggested_file_name.lower().endswith(".zip"):
            suggested_file_name += ".zip"

        if self.user_settings.save_mode == SAVE_MODE_ASK:
            save_dialog = Gtk.FileDialog()
            save_dialog.set_title("Save file")
            save_dialog.set_modal(True)
            save_dialog.set_initial_name(suggested_file_name)
            save_dialog.set_initial_folder(
                Gio.File.new_for_path(str(default_download_directory()))
            )
            save_dialog.save(
                self,
                None,
                lambda dialog, result: self._handle_save_destination_chosen(
                    dialog, result, job_to_save
                ),
            )
            return

        if (
            self.user_settings.save_mode == SAVE_MODE_FOLDER
            and self.user_settings.download_folder
        ):
            destination_directory = Path(self.user_settings.download_folder)
        else:
            destination_directory = default_download_directory()
        destination_path = _unique_destination_path(
            destination_directory / suggested_file_name
        )
        self._download_job_file_to(job_to_save, destination_path, rename_to_suggested=True)

    def _handle_save_destination_chosen(
        self, save_dialog: Gtk.FileDialog, async_result, job_to_save: DownloadJob
    ) -> None:
        try:
            chosen_file = save_dialog.save_finish(async_result)
        except GLib.Error:
            return  # user cancelled the dialog; nothing to do
        if chosen_file is None or not chosen_file.get_path():
            return
        self._download_job_file_to(
            job_to_save, Path(chosen_file.get_path()), rename_to_suggested=False
        )

    def _download_job_file_to(
        self, job_to_save: DownloadJob, destination_path: Path, rename_to_suggested: bool
    ) -> None:
        if self.backend_client is None:
            return
        self._clear_save_notice()
        self.saving_job_id = job_to_save.job_id
        self.options_screen.refresh_job_card()
        self._refresh_home_history()
        backend_client = self.backend_client

        def download_and_maybe_rename() -> tuple[Path, str]:
            suggested_file_name = backend_client.download_completed_file(
                job_to_save.job_id,
                None if job_to_save.is_playlist else job_to_save.file_id,
                destination_path,
            )
            final_path = destination_path
            safe_suggested_name = _safe_file_name(suggested_file_name)
            if rename_to_suggested and safe_suggested_name != destination_path.name:
                renamed_path = _unique_destination_path(
                    destination_path.parent / safe_suggested_name
                )
                destination_path.rename(renamed_path)
                final_path = renamed_path
            return final_path, final_path.name

        run_in_background(
            download_and_maybe_rename,
            lambda result: self._handle_job_file_saved(job_to_save, result),
            lambda error: self._handle_job_file_save_failed(job_to_save, error),
        )

    def _handle_job_file_saved(
        self, saved_job: DownloadJob, download_result: tuple[Path, str]
    ) -> None:
        saved_file_path, saved_file_name = download_result
        self.saving_job_id = None
        self.saved_job_ids.add(saved_job.job_id)
        self._show_save_notice(
            "success",
            f"Saved “{saved_file_name}” to {saved_file_path.parent.name}.",
        )
        self.options_screen.refresh_job_card()
        self._refresh_home_history()

    def _handle_job_file_save_failed(
        self, _failed_job: DownloadJob, _save_error: Exception
    ) -> None:
        self.saving_job_id = None
        self._show_save_notice("error", "The file could not be saved. Try again.")
        self.options_screen.refresh_job_card()
        self._refresh_home_history()


def _safe_file_name(file_name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "_", file_name).strip() or "tubemaxx-download"


def _unique_destination_path(destination_path: Path) -> Path:
    """``video.mp4`` -> ``video (1).mp4`` when the name is taken."""
    if not destination_path.exists():
        return destination_path
    for copy_number in range(1, 1000):
        candidate_path = destination_path.with_name(
            f"{destination_path.stem} ({copy_number}){destination_path.suffix}"
        )
        if not candidate_path.exists():
            return candidate_path
    return destination_path
