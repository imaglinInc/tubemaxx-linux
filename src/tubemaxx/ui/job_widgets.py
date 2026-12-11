"""Download progress card and history row widgets.

Ports of ``JobCard`` and ``HistoryRow`` from the original ``App.jsx``:
thumbnail, title, format/quality/size line, status line, gradient
progress bar with speed/ETA, Cancel, and the big Save button.
"""

from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from tubemaxx.formatting import (  # noqa: E402
    format_download_speed,
    format_file_size,
    format_time_remaining,
    job_status_text,
)
from tubemaxx.models import DownloadJob  # noqa: E402
from tubemaxx.ui.common_widgets import (  # noqa: E402
    load_remote_picture,
    make_icon,
    make_icon_button,
    make_label,
    make_loading_button_content,
)


def _job_meta_text(job: DownloadJob, include_done_word: bool = False) -> str:
    meta_parts = []
    if job.is_playlist:
        meta_parts.append("Playlist")
    meta_parts.append(job.container.upper())
    if job.quality_label:
        meta_parts.append(job.quality_label)
    if job.file_size_bytes is not None:
        meta_parts.append(format_file_size(job.file_size_bytes) or "")
    if job.is_playlist and job.playlist_total_count is not None:
        done_word = " done" if include_done_word else " videos done"
        meta_parts.append(
            f"{job.playlist_completed_count or 0}/{job.playlist_total_count}{done_word}"
        )
    return " · ".join(part for part in meta_parts if part)


def _status_css_class(job: DownloadJob) -> str:
    if job.status == "completed":
        return "success-label"
    if job.status == "failed":
        return "danger-label"
    return "accent-label"


def _make_job_thumbnail(job: DownloadJob) -> Gtk.Widget:
    thumbnail_overlay = Gtk.Overlay()
    thumbnail_overlay.set_size_request(80, 45)
    thumbnail_overlay.set_hexpand(False)
    thumbnail_overlay.set_vexpand(False)
    placeholder_box = Gtk.Box()
    placeholder_box.add_css_class("thumbnail-placeholder")
    placeholder_box.set_size_request(80, 45)
    placeholder_icon = make_icon(
        "audio-x-generic-symbolic" if job.kind == "audio" else "video-x-generic-symbolic",
        24,
    )
    placeholder_icon.set_halign(Gtk.Align.CENTER)
    placeholder_icon.set_valign(Gtk.Align.CENTER)
    placeholder_icon.set_hexpand(True)
    placeholder_box.append(placeholder_icon)
    thumbnail_overlay.set_child(placeholder_box)

    thumbnail_picture = Gtk.Picture()
    thumbnail_picture.set_content_fit(Gtk.ContentFit.COVER)
    thumbnail_picture.set_size_request(80, 45)
    thumbnail_picture.set_hexpand(True)
    thumbnail_picture.set_vexpand(True)
    thumbnail_picture.set_visible(False)
    thumbnail_overlay.add_overlay(thumbnail_picture)
    load_remote_picture(thumbnail_picture, job.thumbnail_url, placeholder_box)
    thumbnail_overlay.set_valign(Gtk.Align.START)
    return thumbnail_overlay


def _make_job_text_column(job: DownloadJob, include_done_word: bool = False) -> Gtk.Box:
    text_column_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    text_column_box.set_hexpand(True)
    title_label = make_label(job.title, "job-title", wrap=True)
    title_label.set_lines(2)
    title_label.set_ellipsize(3)  # Pango.EllipsizeMode.END
    text_column_box.append(title_label)
    text_column_box.append(
        make_label(_job_meta_text(job, include_done_word), "small-muted-label", wrap=True)
    )
    status_text = job_status_text(job.status, job.can_be_saved)
    if not job.is_finished and job.percent_complete is not None:
        status_text += f" {int(job.percent_complete)}%"
    status_row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
    if job.status == "completed":
        status_row_box.append(make_icon("object-select-symbolic", 14, "success-label"))
    status_row_box.append(make_label(status_text, _status_css_class(job)))
    text_column_box.append(status_row_box)
    return text_column_box


def make_download_job_card(
    job: DownloadJob,
    on_cancel_clicked: Callable[[], None],
    is_cancelling: bool,
    on_save_clicked: Callable[[], None],
    is_saving: bool,
    is_saved: bool,
    save_button_suffix: str,
) -> Gtk.Box:
    """The large progress card shown on the options screen."""
    job_card_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    job_card_box.add_css_class("card")
    job_card_box.set_margin_top(16)

    card_content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    card_content_box.set_margin_top(16)
    card_content_box.set_margin_bottom(16)
    card_content_box.set_margin_start(16)
    card_content_box.set_margin_end(16)
    job_card_box.append(card_content_box)

    header_row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    if job.thumbnail_url:
        header_row_box.append(_make_job_thumbnail(job))
    header_row_box.append(_make_job_text_column(job))
    card_content_box.append(header_row_box)

    if not job.is_finished:
        progress_bar = Gtk.ProgressBar()
        progress_bar.add_css_class(f"progress-{job.kind}")
        progress_bar.set_margin_top(12)
        if job.percent_complete is not None:
            progress_bar.set_fraction(min(100.0, max(0.0, job.percent_complete)) / 100.0)
        else:
            progress_bar.set_fraction(0.33)
            progress_bar.pulse()
        card_content_box.append(progress_bar)

        progress_meta_parts = [
            part
            for part in (
                format_download_speed(job.speed_bytes_per_second),
                format_time_remaining(job.eta_seconds),
                (
                    f"{format_file_size(job.downloaded_bytes)} of "
                    f"{format_file_size(job.total_bytes)}"
                    if job.downloaded_bytes is not None and job.total_bytes is not None
                    else None
                ),
            )
            if part
        ]
        progress_footer_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        progress_footer_box.set_margin_top(8)
        progress_meta_label = make_label(
            " · ".join(progress_meta_parts), "small-muted-label", wrap=True
        )
        progress_meta_label.set_hexpand(True)
        progress_footer_box.append(progress_meta_label)
        cancel_button = Gtk.Button(
            label="Cancelling…" if is_cancelling else "Cancel"
        )
        cancel_button.add_css_class("cancel-button")
        cancel_button.set_sensitive(not is_cancelling)
        cancel_button.connect("clicked", lambda _button: on_cancel_clicked())
        progress_footer_box.append(cancel_button)
        card_content_box.append(progress_footer_box)

    if job.error_message:
        error_label = make_label(job.error_message, "error-label", wrap=True)
        error_label.set_margin_top(8)
        card_content_box.append(error_label)

    if job.can_be_saved:
        if is_saving:
            save_button_content: Gtk.Widget = make_loading_button_content("Saving…")
        elif is_saved:
            save_button_content = _make_save_button_content("Saved")
        else:
            save_button_text = (
                f"Save playlist ZIP{save_button_suffix}"
                if job.is_playlist
                else f"Save file{save_button_suffix}"
            )
            save_button_content = _make_save_button_content(save_button_text)
        save_button = Gtk.Button()
        save_button.set_child(save_button_content)
        save_button.add_css_class(f"primary-button-{job.kind}")
        save_button.set_margin_top(12)
        save_button.set_sensitive(not is_saving and not is_saved)
        save_button.connect("clicked", lambda _button: on_save_clicked())
        card_content_box.append(save_button)

    return job_card_box


def _make_save_button_content(button_text: str) -> Gtk.Box:
    content_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    content_box.set_halign(Gtk.Align.CENTER)
    content_box.set_valign(Gtk.Align.CENTER)
    content_box.append(make_icon("folder-download-symbolic", 20))
    content_box.append(make_label(button_text))
    return content_box


def make_download_history_row(
    job: DownloadJob,
    on_delete_clicked: Callable[[], None],
    on_save_clicked: Callable[[], None],
    is_saving: bool,
    is_saved: bool,
) -> Gtk.Box:
    """One row in the Downloads history on the home screen."""
    history_row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    history_row_box.add_css_class("card")
    history_row_box.set_margin_top(6)
    history_row_box.set_margin_bottom(6)

    row_content_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    row_content_box.set_margin_top(12)
    row_content_box.set_margin_bottom(12)
    row_content_box.set_margin_start(12)
    row_content_box.set_margin_end(12)
    row_content_box.set_hexpand(True)
    history_row_box.append(row_content_box)

    row_content_box.append(_make_job_thumbnail(job))
    text_column_box = _make_job_text_column(job, include_done_word=True)
    if job.error_message and job.status != "completed":
        error_label = make_label(job.error_message, "error-label", wrap=True)
        error_label.set_lines(2)
        error_label.set_ellipsize(3)
        text_column_box.append(error_label)
    row_content_box.append(text_column_box)

    action_column_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    action_column_box.set_valign(Gtk.Align.CENTER)
    if job.can_be_saved:
        save_button = Gtk.Button()
        if is_saving:
            spinner = Gtk.Spinner()
            spinner.start()
            save_button.set_child(spinner)
        elif is_saved:
            save_button.set_child(make_icon("object-select-symbolic", 20))
        else:
            save_button.set_child(make_icon("folder-download-symbolic", 20))
        save_button.add_css_class(f"round-save-button-{job.kind}")
        save_button.set_sensitive(not is_saving and not is_saved)
        save_button.set_tooltip_text(f"Saved {job.title}" if is_saved else f"Save {job.title}")
        save_button.connect("clicked", lambda _button: on_save_clicked())
        action_column_box.append(save_button)
    delete_button = make_icon_button(
        "user-trash-symbolic",
        f"Delete {job.title}",
        on_delete_clicked,
        css_class="small-round-button",
        pixel_size=18,
    )
    action_column_box.append(delete_button)
    row_content_box.append(action_column_box)

    return history_row_box
