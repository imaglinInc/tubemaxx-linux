"""Home screen: headline, hero artwork, link form, features, history, FAQ.

Layout mirrors the original responsive design: on a wide window the
headline + form sit in the left column and the hero artwork fills the
right column; on a narrow window everything stacks in one column
(headline, hero, form) exactly like the mobile web layout.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402

from tubemaxx.models import DownloadJob  # noqa: E402
from tubemaxx.resources import hero_image_path  # noqa: E402
from tubemaxx.ui.common_widgets import (  # noqa: E402
    SegmentedControl,
    clear_box_children,
    make_icon,
    make_label,
    make_loading_button_content,
    make_pill_label,
    make_primary_button,
)
from tubemaxx.ui.faq_section import make_faq_section  # noqa: E402
from tubemaxx.ui.job_widgets import make_download_history_row  # noqa: E402

if TYPE_CHECKING:
    from tubemaxx.ui.main_window import TubeMaxxMainWindow


class HomeScreen(Gtk.Box):
    """The first screen the user sees."""

    def __init__(self, main_window: "TubeMaxxMainWindow") -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.main_window = main_window
        self.home_mode = "video"           # "video" or "playlist"
        self.is_wide_layout: bool | None = None

        self.top_grid = Gtk.Grid()
        self.top_grid.set_column_spacing(64)
        self.top_grid.set_row_spacing(24)
        self.append(self.top_grid)

        self.headline_box = self._build_headline_box()
        self.hero_picture = self._build_hero_picture()
        self.form_and_features_box = self._build_form_and_features_box()

        self.history_section_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.history_section_box.set_margin_top(56)
        self.history_section_box.set_visible(False)
        self.append(self.history_section_box)

        self.faq_section_box = make_faq_section()
        self.append(self.faq_section_box)
        self._content_width = 0
        self._history_jobs: list[DownloadJob] = []
        self._history_saving_job_id: str | None = None
        self._history_saved_job_ids: set[str] = set()
        self.set_wide_layout(True)

    # -- layout ---------------------------------------------------------

    def set_wide_layout(self, use_wide_layout: bool) -> None:
        """Switch between the two-column desktop and stacked layouts."""
        if use_wide_layout == self.is_wide_layout:
            return
        self.is_wide_layout = use_wide_layout
        for child_widget in (
            self.headline_box,
            self.hero_picture,
            self.form_and_features_box,
        ):
            if child_widget.get_parent() is self.top_grid:
                self.top_grid.remove(child_widget)
        for headline_label in getattr(self, "headline_labels", []):
            if use_wide_layout:
                headline_label.remove_css_class("headline-narrow")
            else:
                headline_label.add_css_class("headline-narrow")
        if use_wide_layout:
            self.top_grid.set_column_homogeneous(True)
            self.top_grid.attach(self.headline_box, 0, 0, 1, 1)
            self.top_grid.attach(self.hero_picture, 1, 0, 1, 2)
            self.top_grid.attach(self.form_and_features_box, 0, 1, 1, 1)
            self.hero_picture.set_size_request(-1, 560)
        else:
            self.top_grid.set_column_homogeneous(False)
            self.top_grid.attach(self.headline_box, 0, 0, 1, 1)
            self.top_grid.attach(self.hero_picture, 0, 1, 1, 1)
            self.top_grid.attach(self.form_and_features_box, 0, 2, 1, 1)
            self.hero_picture.set_size_request(-1, 288)

    def set_content_width(self, content_width: int) -> None:
        """Match the site's responsive widths for this window size."""
        if content_width == self._content_width or content_width <= 0:
            return
        previous_history_columns = self._history_column_count()
        self._content_width = content_width
        # Headline: lg:text-6xl (60px), xl:text-7xl (72px).
        for headline_label in getattr(self, "headline_labels", []):
            if content_width >= 1280:
                headline_label.add_css_class("headline-extra-large")
            else:
                headline_label.remove_css_class("headline-extra-large")
        if self._history_column_count() != previous_history_columns:
            self.refresh_download_history(
                self._history_jobs,
                self._history_saving_job_id,
                self._history_saved_job_ids,
            )

    def _history_column_count(self) -> int:
        # lg:grid-cols-2, xl:grid-cols-3
        if self._content_width >= 1280:
            return 3
        if self._content_width >= 1024:
            return 2
        return 1

    # -- building blocks --------------------------------------------------

    def _build_headline_box(self) -> Gtk.Box:
        headline_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        headline_box.set_valign(Gtk.Align.END)
        headline_label = make_label("Download\nVideos from", "headline")
        headline_box.append(headline_label)
        headline_accent_label = make_label("Anywhere", "headline")
        headline_accent_label.add_css_class("headline-accent")
        headline_box.append(headline_accent_label)
        self.headline_labels = [headline_label, headline_accent_label]

        trust_pills_box = Gtk.FlowBox()
        trust_pills_box.set_selection_mode(Gtk.SelectionMode.NONE)
        trust_pills_box.set_column_spacing(8)
        trust_pills_box.set_row_spacing(8)
        trust_pills_box.set_margin_top(20)
        trust_pills_box.set_homogeneous(False)
        trust_pills_box.append(
            make_pill_label("No Login", "security-high-symbolic", "pill-violet")
        )
        trust_pills_box.append(
            make_pill_label("No Tracking", "view-conceal-symbolic", "pill-violet")
        )
        trust_pills_box.append(
            make_pill_label("Fast & Free", "weather-clear-symbolic", "pill-orange")
        )
        headline_box.append(trust_pills_box)
        return headline_box

    def _build_hero_picture(self) -> Gtk.Picture:
        hero_picture = Gtk.Picture()
        hero_picture.add_css_class("hero-picture")
        hero_picture.set_content_fit(Gtk.ContentFit.COVER)
        hero_picture.set_can_shrink(True)
        hero_file_path = hero_image_path()
        if hero_file_path is not None:
            hero_picture.set_filename(str(hero_file_path))
        return hero_picture

    def _build_form_and_features_box(self) -> Gtk.Box:
        form_and_features_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        form_and_features_box.append(self._build_link_form_card())
        form_and_features_box.append(self._build_feature_row())
        return form_and_features_box

    def _build_link_form_card(self) -> Gtk.Box:
        form_card_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        form_card_box.add_css_class("form-card")
        form_content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        form_content_box.set_margin_top(16)
        form_content_box.set_margin_bottom(16)
        form_content_box.set_margin_start(16)
        form_content_box.set_margin_end(16)
        form_card_box.append(form_content_box)

        self.scope_segmented_control = SegmentedControl(
            options=[
                ("video", "Single video", "video-x-generic-symbolic"),
                ("playlist", "Whole playlist", "view-list-symbolic"),
            ],
            selected_value=self.home_mode,
            selected_style="video",
            on_selection_changed=self._handle_home_mode_changed,
        )
        form_content_box.append(self.scope_segmented_control)

        url_entry_row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        url_entry_row_box.add_css_class("url-entry-box")
        url_entry_row_box.set_margin_top(14)
        url_entry_row_box.append(make_icon("insert-link-symbolic", 20, "url-entry-icon"))

        self.url_entry = Gtk.Entry()
        self.url_entry.add_css_class("url-entry")
        self.url_entry.set_placeholder_text("Paste any video link...")
        self.url_entry.set_hexpand(True)
        self.url_entry.connect("changed", self._handle_url_text_changed)
        self.url_entry.connect("activate", lambda _entry: self._handle_submit_clicked())
        url_entry_row_box.append(self.url_entry)

        self.url_action_button = Gtk.Button()
        self.url_action_button.add_css_class("entry-action-button")
        self.url_action_button.set_valign(Gtk.Align.CENTER)
        self.url_action_button.connect(
            "clicked", lambda _button: self._handle_url_action_clicked()
        )
        url_entry_row_box.append(self.url_action_button)
        form_content_box.append(url_entry_row_box)
        self._refresh_url_action_button()

        self.url_error_label = make_label("", "error-label", wrap=True)
        self.url_error_label.set_margin_top(10)
        self.url_error_label.set_margin_start(4)
        self.url_error_label.set_visible(False)
        form_content_box.append(self.url_error_label)

        self.submit_button = make_primary_button(
            "Get Download Options", "video", self._handle_submit_clicked
        )
        self.submit_button.set_margin_top(14)
        form_content_box.append(self.submit_button)
        return form_card_box

    def _build_feature_row(self) -> Gtk.Box:
        feature_row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        feature_row_box.set_homogeneous(True)
        feature_row_box.set_margin_top(28)

        feature_definitions = [
            ("8K", None, "feature-box-pink", "feature-badge-secondary", "Up to 8K Resolution"),
            ("120", None, "feature-box-emerald", "feature-badge-accent", "Up to 120 FPS"),
            (None, "media-playback-start-symbolic", "feature-box-blue",
             "feature-icon-accent", "MP4 / MKV Video"),
            (None, "audio-x-generic-symbolic", "feature-box-orange",
             "feature-icon-secondary", "320 kbps Audio"),
        ]
        for badge_text, icon_name, box_css_class, badge_css_class, feature_label_text in (
            feature_definitions
        ):
            feature_column_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            feature_icon_box = Gtk.Box()
            feature_icon_box.add_css_class("feature-box")
            feature_icon_box.add_css_class(box_css_class)
            feature_icon_box.set_halign(Gtk.Align.CENTER)
            if badge_text:
                badge_label = make_label(badge_text, "feature-badge", x_alignment=0.5)
                badge_label.add_css_class(badge_css_class)
                badge_label.set_halign(Gtk.Align.CENTER)
                badge_label.set_valign(Gtk.Align.CENTER)
                badge_label.set_hexpand(True)
                feature_icon_box.append(badge_label)
            else:
                feature_icon = make_icon(icon_name or "", 24, badge_css_class)
                feature_icon.set_halign(Gtk.Align.CENTER)
                feature_icon.set_valign(Gtk.Align.CENTER)
                feature_icon.set_hexpand(True)
                feature_icon_box.append(feature_icon)
            feature_column_box.append(feature_icon_box)
            feature_column_box.append(
                make_label(feature_label_text, "feature-label", wrap=True, x_alignment=0.5)
            )
            feature_row_box.append(feature_column_box)
        return feature_row_box

    # -- interactions -----------------------------------------------------

    def _handle_home_mode_changed(self, selected_mode: str) -> None:
        self.home_mode = selected_mode
        self.url_entry.set_placeholder_text(
            "Paste the playlist link..."
            if selected_mode == "playlist"
            else "Paste any video link..."
        )
        self.set_url_error(None)

    def _handle_url_text_changed(self, _url_entry: Gtk.Entry) -> None:
        self._refresh_url_action_button()
        if self.url_error_label.get_visible():
            self.set_url_error(None)

    def _refresh_url_action_button(self) -> None:
        has_url_text = bool(self.url_entry.get_text())
        icon_name = "edit-clear-symbolic" if has_url_text else "edit-paste-symbolic"
        self.url_action_button.set_child(make_icon(icon_name, 18))
        accessible_label = "Clear link" if has_url_text else "Paste link from clipboard"
        self.url_action_button.set_tooltip_text(accessible_label)
        self.url_action_button.update_property(
            [Gtk.AccessibleProperty.LABEL], [accessible_label]
        )

    def _handle_url_action_clicked(self) -> None:
        if self.url_entry.get_text():
            self.url_entry.set_text("")
            self.set_url_error(None)
            self.url_entry.grab_focus()
            return
        display = Gdk.Display.get_default()
        if display is None:
            self.url_entry.grab_focus()
            return
        display.get_clipboard().read_text_async(None, self._handle_clipboard_text_ready)

    def _handle_clipboard_text_ready(self, clipboard: Gdk.Clipboard, async_result) -> None:
        try:
            clipboard_text = clipboard.read_text_finish(async_result)
        except Exception:
            clipboard_text = None
        if clipboard_text and clipboard_text.strip():
            self.url_entry.set_text(clipboard_text.strip())
            self.set_url_error(None)
        else:
            self.url_entry.grab_focus()

    def _handle_submit_clicked(self) -> None:
        pasted_link = self.url_entry.get_text().strip()
        if not pasted_link:
            self.set_url_error(
                "Paste a playlist link first."
                if self.home_mode == "playlist"
                else "Paste a video link first."
            )
            self.url_entry.grab_focus()
            return
        self.set_url_error(None)
        self.main_window.analyze_pasted_link(pasted_link, self.home_mode)

    # -- state refresh (called by the main window) -------------------------

    def set_url_error(self, error_message: str | None) -> None:
        self.url_error_label.set_label(error_message or "")
        self.url_error_label.set_visible(bool(error_message))

    def set_is_analyzing(self, is_analyzing: bool) -> None:
        self.submit_button.set_sensitive(not is_analyzing)
        if is_analyzing:
            self.submit_button.set_child(make_loading_button_content("Getting options…"))
        else:
            self.submit_button.set_child(
                _make_submit_button_content("Get Download Options")
            )

    def refresh_download_history(
        self,
        history_jobs: list[DownloadJob],
        saving_job_id: str | None,
        saved_job_ids: set[str],
    ) -> None:
        self._history_jobs = history_jobs
        self._history_saving_job_id = saving_job_id
        self._history_saved_job_ids = saved_job_ids
        clear_box_children(self.history_section_box)
        self.history_section_box.set_visible(bool(history_jobs))
        if not history_jobs:
            return
        history_title_label = make_label("Downloads", "section-title")
        history_title_label.set_margin_bottom(12)
        self.history_section_box.append(history_title_label)
        history_grid = Gtk.Grid()
        history_grid.set_column_spacing(12)
        history_grid.set_row_spacing(10)
        history_grid.set_column_homogeneous(True)
        column_count = self._history_column_count()
        for job_index, history_job in enumerate(history_jobs):
            history_row = make_download_history_row(
                job=history_job,
                on_delete_clicked=(
                    lambda job=history_job: self.main_window.delete_history_job(job)
                ),
                on_save_clicked=(
                    lambda job=history_job: self.main_window.save_completed_job(job)
                ),
                is_saving=saving_job_id == history_job.job_id,
                is_saved=history_job.job_id in saved_job_ids,
            )
            history_grid.attach(
                history_row, job_index % column_count, job_index // column_count, 1, 1
            )
        # Invisible spacers keep empty grid columns at full width, so a
        # single history row does not stretch across the whole page.
        for spacer_column in range(column_count):
            spacer_box = Gtk.Box()
            spacer_box.set_hexpand(True)
            history_grid.attach(spacer_box, spacer_column, 0, 1, 1)
        self.history_section_box.append(history_grid)

def _make_submit_button_content(button_text: str) -> Gtk.Box:
    content_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    content_box.set_halign(Gtk.Align.CENTER)
    content_box.set_valign(Gtk.Align.CENTER)
    content_box.append(make_icon("folder-download-symbolic", 22))
    content_box.append(make_label(button_text))
    return content_box
