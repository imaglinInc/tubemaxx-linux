"""Options screen: pick format/quality, then download.

Left column (wide layout): thumbnail with duration badge, title,
channel/views/age line, playlist entries.  Right column: scope switch
(This video | Whole playlist), Video/Audio tabs, format/quality/frame
rate/bitrate chips with size estimates, convert switch, the big
gradient download button and the live progress card.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from tubemaxx.formatting import (  # noqa: E402
    bitrate_description,
    format_duration,
    format_file_size,
    format_upload_age,
    format_view_count,
    resolution_labels,
)
from tubemaxx.media_analysis import (  # noqa: E402
    bitrate_options_for,
    ordered_containers,
)
from tubemaxx.models import (  # noqa: E402
    ALL_CONTAINERS,
    AUDIO_CONTAINER_ORDER,
    VIDEO_CONTAINER_ORDER,
    MediaAnalysis,
)
from tubemaxx.ui.common_widgets import (  # noqa: E402
    AspectRatioBox,
    SegmentedControl,
    clear_box_children,
    load_remote_picture,
    make_banner,
    make_chip_button,
    make_chip_flow_box,
    make_icon,
    make_label,
    make_loading_button_content,
    make_primary_button,
    make_section_label,
)
from tubemaxx.ui.job_widgets import make_download_job_card  # noqa: E402

if TYPE_CHECKING:
    from tubemaxx.ui.main_window import TubeMaxxMainWindow


class OptionsScreen(Gtk.Box):
    """Everything shown after a link has been analysed."""

    def __init__(self, main_window: "TubeMaxxMainWindow") -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.main_window = main_window
        self.is_wide_layout: bool | None = None
        self.playlist_link_text = ""

        self.content_grid = Gtk.Grid()
        self.content_grid.set_column_spacing(56)
        self.content_grid.set_row_spacing(24)
        self.append(self.content_grid)

        self.media_column_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.controls_column_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.job_card_container_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

    # -- layout ---------------------------------------------------------

    def set_wide_layout(self, use_wide_layout: bool) -> None:
        if use_wide_layout == self.is_wide_layout:
            return
        self.is_wide_layout = use_wide_layout
        for child_widget in (self.media_column_box, self.controls_column_box):
            if child_widget.get_parent() is self.content_grid:
                self.content_grid.remove(child_widget)
        if use_wide_layout:
            self.content_grid.set_column_homogeneous(True)
            self.content_grid.attach(self.media_column_box, 0, 0, 1, 1)
            self.content_grid.attach(self.controls_column_box, 1, 0, 1, 1)
        else:
            self.content_grid.set_column_homogeneous(False)
            self.content_grid.attach(self.media_column_box, 0, 0, 1, 1)
            self.content_grid.attach(self.controls_column_box, 0, 1, 1, 1)

    # -- refresh ----------------------------------------------------------

    def refresh(self) -> None:
        """Rebuild both columns from the main window's current state."""
        self.set_wide_layout(self.is_wide_layout is not False)
        clear_box_children(self.media_column_box)
        clear_box_children(self.controls_column_box)
        analysis = self.main_window.current_analysis
        if analysis is None or self.main_window.selection is None:
            return
        self._build_media_column(analysis)
        self._build_controls_column(analysis)
        self.refresh_job_card()

    def refresh_job_card(self) -> None:
        """Rebuild only the progress card (called on every poll)."""
        clear_box_children(self.job_card_container_box)
        active_job = self.main_window.active_job
        if active_job is None:
            return
        self.job_card_container_box.append(
            make_download_job_card(
                job=active_job,
                on_cancel_clicked=self.main_window.cancel_active_job,
                is_cancelling=self.main_window.is_cancelling_download,
                on_save_clicked=lambda: self.main_window.save_completed_job(active_job),
                is_saving=self.main_window.saving_job_id == active_job.job_id,
                is_saved=active_job.job_id in self.main_window.saved_job_ids,
                save_button_suffix=self.main_window.save_button_suffix(),
            )
        )

    # -- left column: media info -------------------------------------------

    def _build_media_column(self, analysis: MediaAnalysis) -> None:
        main_window = self.main_window
        is_playlist = main_window.is_playlist_scope

        thumbnail_overlay = Gtk.Overlay()
        placeholder_box = Gtk.Box()
        placeholder_box.add_css_class("thumbnail-placeholder")
        placeholder_box.add_css_class("thumbnail-placeholder-large")
        placeholder_icon = make_icon("video-x-generic-symbolic", 56)
        placeholder_icon.set_halign(Gtk.Align.CENTER)
        placeholder_icon.set_valign(Gtk.Align.CENTER)
        placeholder_icon.set_hexpand(True)
        placeholder_box.append(placeholder_icon)
        thumbnail_overlay.set_child(placeholder_box)

        thumbnail_picture = Gtk.Picture()
        thumbnail_picture.add_css_class("thumbnail-picture")
        thumbnail_picture.set_content_fit(Gtk.ContentFit.COVER)
        thumbnail_picture.set_can_shrink(True)
        thumbnail_picture.set_hexpand(True)
        thumbnail_picture.set_vexpand(True)
        thumbnail_picture.set_visible(False)
        thumbnail_overlay.add_overlay(thumbnail_picture)
        load_remote_picture(thumbnail_picture, analysis.thumbnail_url, placeholder_box)

        duration_text = (
            f"{analysis.entry_count} videos"
            if is_playlist and analysis.entry_count is not None
            else format_duration(analysis.duration_seconds)
        )
        if duration_text:
            duration_badge_box = Gtk.Box()
            duration_badge_box.add_css_class("duration-badge")
            duration_badge_box.set_halign(Gtk.Align.END)
            duration_badge_box.set_valign(Gtk.Align.END)
            duration_badge_box.set_margin_end(12)
            duration_badge_box.set_margin_bottom(12)
            duration_badge_box.append(make_label(duration_text))
            thumbnail_overlay.add_overlay(duration_badge_box)
        # aspect-video: the frame keeps 16:9 at any column width, so the
        # title below it can never be overlapped by the picture.
        thumbnail_frame = AspectRatioBox(16, 9)
        thumbnail_frame.add_css_class("thumbnail-frame")
        thumbnail_frame.set_hexpand(True)
        thumbnail_frame.set_vexpand(False)
        thumbnail_overlay.set_hexpand(True)
        thumbnail_overlay.set_vexpand(True)
        placeholder_box.set_hexpand(True)
        placeholder_box.set_vexpand(True)
        thumbnail_frame.set_child(thumbnail_overlay)
        self.media_column_box.append(thumbnail_frame)

        title_label = make_label(analysis.title, "media-title", wrap=True)
        title_label.set_margin_top(16)
        self.media_column_box.append(title_label)

        if is_playlist:
            meta_parts = [
                analysis.channel_name,
                f"{analysis.entry_count} videos" if analysis.entry_count is not None else None,
                (
                    f"{format_duration(analysis.total_duration_seconds)} total"
                    if analysis.total_duration_seconds is not None
                    else None
                ),
            ]
        else:
            meta_parts = [
                analysis.channel_name,
                format_view_count(analysis.view_count),
                format_upload_age(analysis.upload_date),
            ]
        meta_line_text = " • ".join(part for part in meta_parts if part)
        if meta_line_text:
            meta_label = make_label(meta_line_text, "muted-label", wrap=True)
            meta_label.set_margin_top(4)
            self.media_column_box.append(meta_label)

        if analysis.is_live:
            live_badge_box = Gtk.Box()
            live_badge_box.add_css_class("live-badge")
            live_badge_box.set_halign(Gtk.Align.START)
            live_badge_box.set_margin_top(8)
            live_badge_box.append(make_label("Live stream"))
            self.media_column_box.append(live_badge_box)

        if is_playlist and analysis.entries:
            self._build_playlist_entries(analysis)

    def _build_playlist_entries(self, analysis: MediaAnalysis) -> None:
        entries_title_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        entries_title_box.set_margin_top(16)
        entries_title_box.set_margin_bottom(8)
        entries_title_box.append(make_icon("view-list-symbolic", 20, "pill-icon"))
        entries_title_box.append(make_label("Playlist videos", "section-label"))
        self.media_column_box.append(entries_title_box)

        entries_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        entries_list_box.add_css_class("playlist-list-card")
        for playlist_entry in analysis.entries:
            entry_row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            entry_row_box.set_margin_top(6)
            entry_row_box.set_margin_bottom(6)
            entry_row_box.set_margin_start(10)
            entry_row_box.set_margin_end(10)
            position_label = make_label(
                str(playlist_entry.position), "playlist-entry-index", x_alignment=0.5
            )
            position_label.set_size_request(24, -1)
            entry_row_box.append(position_label)
            entry_title_label = make_label(
                playlist_entry.title, "playlist-entry-title"
            )
            entry_title_label.set_ellipsize(3)
            entry_title_label.set_hexpand(True)
            entry_row_box.append(entry_title_label)
            entry_duration_text = format_duration(playlist_entry.duration_seconds)
            if entry_duration_text:
                entry_row_box.append(
                    make_label(entry_duration_text, "small-muted-label")
                )
            entries_list_box.append(entry_row_box)

        entries_scrolled_window = Gtk.ScrolledWindow()
        entries_scrolled_window.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        entries_scrolled_window.set_max_content_height(288)
        entries_scrolled_window.set_propagate_natural_height(True)
        entries_scrolled_window.set_child(entries_list_box)
        self.media_column_box.append(entries_scrolled_window)

        if analysis.entry_count is not None and analysis.entry_count > len(analysis.entries):
            showing_label = make_label(
                f"Showing {len(analysis.entries)} of {analysis.entry_count} videos",
                "small-muted-label",
            )
            showing_label.set_margin_top(6)
            self.media_column_box.append(showing_label)

    # -- right column: download controls ------------------------------------

    def _build_controls_column(self, analysis: MediaAnalysis) -> None:
        main_window = self.main_window
        selection = main_window.selection
        assert selection is not None

        playlist_entry_count = (
            main_window.playlist_analysis.entry_count
            if main_window.playlist_analysis is not None
            else None
        )
        scope_segmented_control = SegmentedControl(
            options=[
                ("video", "This video", "video-x-generic-symbolic"),
                (
                    "playlist",
                    "Whole playlist"
                    + (f" ({playlist_entry_count})" if playlist_entry_count is not None else ""),
                    "view-list-symbolic",
                ),
            ],
            selected_value=main_window.scope,
            selected_style="plain",
            on_selection_changed=main_window.switch_scope,
        )
        if main_window.is_analyzing_video_entry:
            scope_segmented_control.set_option_loading("video", True)
        if main_window.is_analyzing_playlist:
            scope_segmented_control.set_option_loading("playlist", True)
        self.controls_column_box.append(scope_segmented_control)

        if main_window.show_playlist_paste_form and main_window.scope == "video":
            self.controls_column_box.append(self._build_playlist_paste_form())

        media_type_segmented_control = SegmentedControl(
            options=[
                ("video", "Video", "video-x-generic-symbolic"),
                ("audio", "Audio", "audio-x-generic-symbolic"),
            ],
            selected_value=selection.active_tab,
            selected_style=selection.active_tab,
            on_selection_changed=lambda tab_name: main_window.update_selection(
                active_tab=tab_name
            ),
        )
        media_type_segmented_control.set_margin_top(16)
        self.controls_column_box.append(media_type_segmented_control)

        capabilities = analysis.capabilities
        if capabilities is None:
            formats_error_banner = make_banner(
                analysis.formats_error
                or "No download options are available for this video.",
                "error",
            )
            formats_error_banner.set_margin_top(16)
            self.controls_column_box.append(formats_error_banner)
        elif selection.active_tab == "video":
            self._build_video_option_sections(analysis)
        else:
            self._build_audio_option_sections(analysis)

        if main_window.download_error_message:
            download_error_label = make_label(
                main_window.download_error_message, "error-label", wrap=True
            )
            download_error_label.set_margin_top(16)
            self.controls_column_box.append(download_error_label)

        download_button = self._build_download_button(analysis)
        download_button.set_margin_top(24)
        self.controls_column_box.append(download_button)
        self.controls_column_box.append(self.job_card_container_box)

    def _build_playlist_paste_form(self) -> Gtk.Box:
        main_window = self.main_window
        paste_form_card_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        paste_form_card_box.add_css_class("card")
        paste_form_card_box.set_margin_top(16)
        paste_form_content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        paste_form_content_box.set_margin_top(16)
        paste_form_content_box.set_margin_bottom(16)
        paste_form_content_box.set_margin_start(16)
        paste_form_content_box.set_margin_end(16)
        paste_form_card_box.append(paste_form_content_box)

        paste_form_content_box.append(
            make_label("This link has no playlist in it.", "section-label")
        )
        paste_hint_label = make_label(
            "Paste the playlist link (the one with list= in it) to download "
            "the whole playlist.",
            "muted-label",
            wrap=True,
        )
        paste_hint_label.set_margin_top(4)
        paste_form_content_box.append(paste_hint_label)

        playlist_entry_row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        playlist_entry_row_box.add_css_class("url-entry-box")
        playlist_entry_row_box.set_margin_top(12)
        playlist_entry_row_box.append(
            make_icon("insert-link-symbolic", 20, "url-entry-icon")
        )
        playlist_link_entry = Gtk.Entry()
        playlist_link_entry.add_css_class("url-entry")
        playlist_link_entry.set_placeholder_text("Paste the playlist link...")
        playlist_link_entry.set_text(self.playlist_link_text)
        playlist_link_entry.set_hexpand(True)
        playlist_link_entry.connect(
            "changed",
            lambda entry: setattr(self, "playlist_link_text", entry.get_text()),
        )
        playlist_link_entry.connect(
            "activate",
            lambda _entry: main_window.load_playlist_from_link(self.playlist_link_text),
        )
        playlist_entry_row_box.append(playlist_link_entry)
        paste_form_content_box.append(playlist_entry_row_box)

        if main_window.playlist_error_message:
            playlist_error_label = make_label(
                main_window.playlist_error_message, "error-label", wrap=True
            )
            playlist_error_label.set_margin_top(10)
            paste_form_content_box.append(playlist_error_label)

        load_playlist_button = make_primary_button(
            "Loading playlist…" if main_window.is_analyzing_playlist else "Load whole playlist",
            "video",
            lambda: main_window.load_playlist_from_link(self.playlist_link_text),
            icon_name="view-list-symbolic",
        )
        if main_window.is_analyzing_playlist:
            load_playlist_button.set_child(
                make_loading_button_content("Loading playlist…")
            )
            load_playlist_button.set_sensitive(False)
        load_playlist_button.set_margin_top(12)
        paste_form_content_box.append(load_playlist_button)
        return paste_form_card_box

    def _build_video_option_sections(self, analysis: MediaAnalysis) -> None:
        main_window = self.main_window
        selection = main_window.selection
        capabilities = analysis.capabilities
        assert selection is not None and capabilities is not None

        video_containers = ordered_containers(
            capabilities.video_containers, VIDEO_CONTAINER_ORDER
        )
        resolutions = sorted(capabilities.resolutions, reverse=True)
        frame_rates = sorted(capabilities.frame_rates, reverse=True)

        format_section_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        format_section_box.set_margin_top(24)
        format_section_box.append(make_section_label("Format"))
        format_section_box.append(
            make_chip_flow_box(
                [
                    make_chip_button(
                        main_text=container.upper(),
                        sub_text=None,
                        size_text=main_window.video_size_text(
                            container, selection.resolution_height, selection.frame_rate
                        ),
                        is_selected=selection.video_container == container,
                        tone="video",
                        on_clicked=(
                            lambda chosen=container: main_window.update_selection(
                                video_container=chosen
                            )
                        ),
                    )
                    for container in video_containers
                ],
                chips_per_row=3,
            )
        )
        self.controls_column_box.append(format_section_box)

        quality_section_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        quality_section_box.set_margin_top(24)
        quality_section_box.append(make_section_label("Quality"))
        quality_chip_buttons = []
        for resolution_height in resolutions:
            main_label_text, sub_label_text, _short_label_text = resolution_labels(
                resolution_height
            )
            quality_chip_buttons.append(
                make_chip_button(
                    main_text=main_label_text,
                    sub_text=sub_label_text,
                    size_text=main_window.video_size_text(
                        selection.video_container, resolution_height, selection.frame_rate
                    ),
                    is_selected=selection.resolution_height == resolution_height,
                    tone="video",
                    on_clicked=(
                        lambda chosen=resolution_height: main_window.update_selection(
                            resolution_height=chosen
                        )
                    ),
                )
            )
        quality_section_box.append(make_chip_flow_box(quality_chip_buttons, chips_per_row=4))
        self.controls_column_box.append(quality_section_box)

        if frame_rates:
            frame_rate_section_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            frame_rate_section_box.set_margin_top(24)
            frame_rate_section_box.append(make_section_label("Frame rate"))
            frame_rate_section_box.append(
                make_chip_flow_box(
                    [
                        make_chip_button(
                            main_text=f"{frame_rate} fps",
                            sub_text=None,
                            size_text=main_window.video_size_text(
                                selection.video_container,
                                selection.resolution_height,
                                frame_rate,
                            ),
                            is_selected=selection.frame_rate == frame_rate,
                            tone="video",
                            on_clicked=(
                                lambda chosen=frame_rate: main_window.update_selection(
                                    frame_rate=chosen
                                )
                            ),
                        )
                        for frame_rate in frame_rates
                    ],
                    chips_per_row=4,
                )
            )
            self.controls_column_box.append(frame_rate_section_box)

    def _build_audio_option_sections(self, analysis: MediaAnalysis) -> None:
        main_window = self.main_window
        selection = main_window.selection
        capabilities = analysis.capabilities
        assert selection is not None and capabilities is not None

        audio_containers = ordered_containers(
            capabilities.audio_containers, AUDIO_CONTAINER_ORDER
        )
        available_bitrates = bitrate_options_for(capabilities, selection.audio_container)

        format_section_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        format_section_box.set_margin_top(24)
        format_section_box.append(make_section_label("Format"))
        format_section_box.append(
            make_chip_flow_box(
                [
                    make_chip_button(
                        main_text=container.upper(),
                        sub_text=None,
                        size_text=main_window.audio_format_size_text(container),
                        is_selected=selection.audio_container == container,
                        tone="audio",
                        on_clicked=(
                            lambda chosen=container: main_window.select_audio_container(
                                chosen
                            )
                        ),
                    )
                    for container in audio_containers
                ],
                chips_per_row=3,
            )
        )
        self.controls_column_box.append(format_section_box)

        quality_section_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        quality_section_box.set_margin_top(24)
        quality_section_box.append(make_section_label("Quality"))
        if selection.audio_container == "flac":
            selected_size_text = main_window.selected_size_text()
            lossless_banner_box = Gtk.Box()
            lossless_banner_box.add_css_class("lossless-banner")
            lossless_banner_box.append(
                make_label(
                    "Lossless — full source quality, larger file."
                    + (f" {selected_size_text}" if selected_size_text else ""),
                    wrap=True,
                )
            )
            quality_section_box.append(lossless_banner_box)
        else:
            quality_section_box.append(
                make_chip_flow_box(
                    [
                        make_chip_button(
                            main_text=f"{bitrate_kbps} kbps",
                            sub_text=bitrate_description(bitrate_kbps),
                            size_text=main_window.audio_size_text(
                                selection.audio_container, bitrate_kbps
                            ),
                            is_selected=selection.audio_bitrate_kbps == bitrate_kbps,
                            tone="audio",
                            on_clicked=(
                                lambda chosen=bitrate_kbps: main_window.update_selection(
                                    audio_bitrate_kbps=chosen
                                )
                            ),
                        )
                        for bitrate_kbps in available_bitrates
                    ],
                    chips_per_row=4,
                )
            )
        self.controls_column_box.append(quality_section_box)

        convert_card_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        convert_card_box.add_css_class("convert-card")
        convert_card_box.set_margin_top(24)
        convert_icon_box = Gtk.Box()
        convert_icon_box.add_css_class("convert-icon-box")
        convert_icon_box.set_hexpand(False)
        convert_icon_box.set_size_request(44, 44)
        convert_icon = make_icon("audio-x-generic-symbolic", 24)
        convert_icon.set_halign(Gtk.Align.CENTER)
        convert_icon.set_valign(Gtk.Align.CENTER)
        convert_icon.set_hexpand(True)
        convert_icon_box.append(convert_icon)
        convert_card_box.append(convert_icon_box)

        convert_text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        convert_text_box.set_hexpand(True)
        convert_text_box.set_valign(Gtk.Align.CENTER)
        convert_text_box.append(make_label("Convert video to audio", "section-label"))
        convert_text_box.append(
            make_label("Extract high quality audio from video", "muted-label")
        )
        convert_card_box.append(convert_text_box)

        convert_switch = Gtk.Switch()
        convert_switch.add_css_class("convert-switch-audio")
        convert_switch.set_active(selection.convert_video_to_audio)
        convert_switch.set_valign(Gtk.Align.CENTER)
        convert_switch.update_property(
            [Gtk.AccessibleProperty.LABEL], ["Convert video to audio"]
        )
        convert_switch.connect(
            "notify::active",
            lambda switch, _property: main_window.update_selection(
                convert_video_to_audio=switch.get_active()
            ),
        )
        convert_card_box.append(convert_switch)
        self.controls_column_box.append(convert_card_box)

    def _build_download_button(self, analysis: MediaAnalysis) -> Gtk.Button:
        main_window = self.main_window
        selection = main_window.selection
        assert selection is not None
        is_audio_tab = selection.active_tab == "audio"
        if main_window.is_starting_download:
            button_text = "Starting…"
        elif main_window.is_playlist_scope:
            button_text = "Download Playlist Audio" if is_audio_tab else "Download Whole Playlist"
        else:
            button_text = "Download Audio" if is_audio_tab else "Download Video"

        download_button = make_primary_button(
            button_text,
            "audio" if is_audio_tab else "video",
            main_window.start_download,
            summary_text=main_window.selection_summary_text() or None,
        )
        if main_window.is_starting_download:
            download_button.set_child(make_loading_button_content("Starting…"))
        can_download = (
            analysis.capabilities is not None
            and (
                selection.video_container in ALL_CONTAINERS
                and selection.resolution_height is not None
                if not is_audio_tab
                else selection.audio_container in ALL_CONTAINERS
                and (
                    selection.audio_container == "flac"
                    or selection.audio_bitrate_kbps is not None
                )
            )
        )
        download_button.set_sensitive(can_download and not main_window.is_starting_download)
        return download_button
