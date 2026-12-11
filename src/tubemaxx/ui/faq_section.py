"""Frequently-asked-questions section shown under the home screen.

Text is copied 1:1 from the original ``Faq.jsx``.  The Telegram/Reddit
feedback buttons stay disabled with a "Soon" pill until real community
links exist — do not invent URLs here.
"""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from tubemaxx.ui.common_widgets import MaxWidthBox, make_icon, make_label  # noqa: E402

TELEGRAM_URL: str | None = None
REDDIT_URL: str | None = None


def _make_format_row(badge_text: str, is_audio: bool, answer_markup: str) -> Gtk.Box:
    format_row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    badge_box = Gtk.Box()
    badge_box.add_css_class("format-badge")
    badge_box.add_css_class("format-badge-audio" if is_audio else "format-badge-video")
    badge_box.set_valign(Gtk.Align.START)
    badge_box.set_hexpand(False)
    badge_box.set_size_request(56, -1)
    badge_label = make_label(badge_text, x_alignment=0.5)
    badge_label.set_hexpand(True)
    badge_box.append(badge_label)
    format_row_box.append(badge_box)
    answer_label = make_label(answer_markup, "faq-answer-text", wrap=True, use_markup=True)
    answer_label.set_hexpand(True)
    answer_label.set_max_width_chars(88)
    format_row_box.append(answer_label)
    return format_row_box


def _make_answer_box(answer_widgets: list[Gtk.Widget]) -> Gtk.Box:
    answer_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    answer_box.add_css_class("faq-answer")
    for answer_widget in answer_widgets:
        if isinstance(answer_widget, Gtk.Label):
            answer_widget.add_css_class("faq-answer-text")
            answer_widget.set_max_width_chars(96)
        answer_box.append(answer_widget)
    return answer_box


def _faq_items() -> list[tuple[str, Gtk.Box]]:
    """(question, answer widget) pairs, first one open by default."""
    return [
        (
            "Which video format should I choose?",
            _make_answer_box(
                [
                    make_label(
                        "Not sure? Pick <b>MP4</b> — it plays almost everywhere.",
                        wrap=True,
                        use_markup=True,
                    ),
                    _make_format_row(
                        "MP4",
                        False,
                        "<b>Best for most people.</b> Plays on phones, TVs, WhatsApp and "
                        "social media, and works in every video editor. Choose this if you "
                        "just want to watch or share the video.",
                    ),
                    _make_format_row(
                        "MKV",
                        False,
                        "<b>Best for top quality on a computer.</b> Keeps the highest "
                        "quality and can hold multiple audio and subtitle tracks — play it "
                        "with an app like VLC. Some phones and TVs can't open MKV files.",
                    ),
                    _make_format_row(
                        "WEBM",
                        False,
                        "<b>Smallest file size, made for the web.</b> Great for browsers "
                        "and saving storage, but WhatsApp, some TVs and video editors may "
                        "not support it.",
                    ),
                ]
            ),
        ),
        (
            "Which audio format should I choose?",
            _make_answer_box(
                [
                    _make_format_row(
                        "MP3",
                        True,
                        "<b>Plays everywhere</b> — phones, cars and old music players. "
                        "320 kbps is the best quality; 128 kbps makes a much smaller file.",
                    ),
                    _make_format_row(
                        "M4A",
                        True,
                        "<b>Best for iPhone and iPad.</b> Works perfectly with Apple "
                        "Music and is slightly smaller than MP3 at similar quality.",
                    ),
                    _make_format_row(
                        "FLAC",
                        True,
                        "<b>Lossless, biggest files.</b> For archiving your collection or "
                        "listening on high-end headphones. It can't add quality the "
                        "original video didn't have, so only pick it if you really want "
                        "lossless.",
                    ),
                    make_label(
                        "Higher kbps means clearer sound and a bigger file. For everyday "
                        "listening, MP3 at 320 kbps is the sweet spot.",
                        wrap=True,
                    ),
                ]
            ),
        ),
        (
            "Which quality should I pick?",
            _make_answer_box(
                [
                    _make_format_row(
                        "720p",
                        False,
                        "<b>HD, small file.</b> Looks good on phones and saves data "
                        "and storage.",
                    ),
                    _make_format_row(
                        "1080p",
                        False,
                        "<b>Full HD — best balance.</b> Sharp on phones and laptops; "
                        "the right choice for most downloads.",
                    ),
                    _make_format_row(
                        "4K / 8K",
                        False,
                        "<b>For big TVs and editing.</b> Maximum detail, but files get "
                        "very large and you need a screen that supports it to see the "
                        "difference.",
                    ),
                    _make_format_row(
                        "FPS",
                        False,
                        "<b>Frame rate.</b> 30 fps is normal for most videos; 60 or "
                        "120 fps looks smoother for gaming and sports, when the "
                        "original video has it.",
                    ),
                    make_label(
                        "The options you see depend on the video itself — TubeMaxx only "
                        "shows the qualities the source actually offers.",
                        wrap=True,
                    ),
                ]
            ),
        ),
        (
            "How many videos can I download? Is there a limit?",
            _make_answer_box(
                [
                    make_label(
                        "TubeMaxx is free with generous limits: up to "
                        "<b>100 downloads per day</b> and up to "
                        "<b>5 downloads running at the same time</b>. A whole playlist "
                        "counts as a single download and can contain up to "
                        "<b>500 videos</b>. These limits keep TubeMaxx fast and free for "
                        "everyone — if you ever hit one, just wait a little and try again.",
                        wrap=True,
                        use_markup=True,
                    )
                ]
            ),
        ),
        (
            "Do I need an account? What about my privacy?",
            _make_answer_box(
                [
                    make_label(
                        "<b>No sign-up, no login, no account</b> — paste a link and "
                        "download. That's it.",
                        wrap=True,
                        use_markup=True,
                    ),
                    make_label(
                        "TubeMaxx does not track you: no ads, no analytics trackers, and "
                        "we never sell or share your data. The link you paste is used "
                        "only to fetch the file you asked for. Your theme and "
                        "download-folder choices stay on your own device.",
                        wrap=True,
                    ),
                ]
            ),
        ),
    ]


def _make_feedback_button(icon_name: str, button_title: str) -> Gtk.Button:
    feedback_content_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    feedback_content_box.set_halign(Gtk.Align.CENTER)
    feedback_content_box.append(make_icon(icon_name, 16))
    feedback_content_box.append(make_label(button_title))
    soon_pill_box = Gtk.Box()
    soon_pill_box.add_css_class("soon-pill")
    soon_pill_box.set_valign(Gtk.Align.CENTER)
    soon_pill_box.set_hexpand(False)
    soon_pill_box.append(make_label("Soon"))
    feedback_content_box.append(soon_pill_box)

    feedback_button = Gtk.Button()
    feedback_button.set_child(feedback_content_box)
    feedback_button.add_css_class("feedback-button")
    feedback_button.set_sensitive(False)
    feedback_button.set_tooltip_text(f"{button_title} link coming soon")
    feedback_button.set_hexpand(True)
    return feedback_button


def make_faq_section() -> Gtk.Box:
    """The complete FAQ + feedback block for the bottom of the home screen."""
    faq_section_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    faq_section_box.set_margin_top(64)

    # Centred, max-width column like the original (max-w-3xl = 768px).
    # The main window sets its exact width from the window size; it must
    # never stretch to the full page width.
    faq_column_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    faq_column_box.set_hexpand(True)
    faq_max_width_box = MaxWidthBox(768)
    faq_max_width_box.set_child(faq_column_box)
    faq_section_box.append(faq_max_width_box)
    faq_section_box.faq_column_box = faq_column_box  # type: ignore[attr-defined]

    faq_title_label = make_label("Frequently asked questions", "faq-title")
    faq_column_box.append(faq_title_label)
    faq_subtitle_label = make_label(
        "Which format to pick, download limits, and how your privacy is handled.",
        "muted-label",
        wrap=True,
    )
    faq_subtitle_label.set_margin_top(6)
    faq_column_box.append(faq_subtitle_label)

    faq_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    faq_list_box.set_margin_top(20)
    faq_column_box.append(faq_list_box)

    faq_items: list[tuple[Gtk.Box, Gtk.Image]] = []
    for item_index, (question_text, answer_box) in enumerate(_faq_items()):
        faq_card_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        faq_card_box.add_css_class("faq-card")

        question_button = Gtk.Button()
        question_button.add_css_class("faq-question-button")
        question_row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        question_label = make_label(question_text, "faq-question-label", wrap=True)
        question_label.set_hexpand(True)
        question_label.set_max_width_chars(80)
        question_row_box.append(question_label)
        chevron_circle_box = Gtk.Box()
        chevron_circle_box.add_css_class("faq-chevron-circle")
        chevron_circle_box.set_size_request(32, 32)
        chevron_circle_box.set_hexpand(False)
        chevron_circle_box.set_valign(Gtk.Align.CENTER)
        chevron_icon = make_icon("pan-down-symbolic", 20, "faq-chevron-icon")
        chevron_icon.set_halign(Gtk.Align.CENTER)
        chevron_icon.set_valign(Gtk.Align.CENTER)
        chevron_icon.set_hexpand(True)
        chevron_circle_box.append(chevron_icon)
        question_row_box.append(chevron_circle_box)
        question_button.set_child(question_row_box)
        faq_card_box.append(question_button)

        answer_box.set_visible(item_index == 0)
        chevron_icon.set_from_icon_name(
            "pan-up-symbolic" if item_index == 0 else "pan-down-symbolic"
        )
        faq_card_box.append(answer_box)
        faq_items.append((answer_box, chevron_icon))
        question_button.connect(
            "clicked",
            lambda _button, index=item_index: _toggle_faq_item(index, faq_items),
        )
        faq_list_box.append(faq_card_box)

    feedback_title_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    feedback_title_box.set_margin_top(36)
    feedback_title_box.append(make_icon("dialog-warning-symbolic", 20, "pill-icon"))
    feedback_title_box.append(make_label("Feedback & bug reports", "section-title"))
    faq_column_box.append(feedback_title_box)
    feedback_subtitle_label = make_label(
        "Found a bug or have an idea? Tell us on Telegram or Reddit — it helps "
        "make TubeMaxx better.",
        "muted-label",
        wrap=True,
    )
    feedback_subtitle_label.set_margin_top(6)
    faq_column_box.append(feedback_subtitle_label)

    feedback_buttons_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    feedback_buttons_box.set_margin_top(16)
    feedback_buttons_box.set_homogeneous(True)
    feedback_buttons_box.set_size_request(448, -1)
    feedback_buttons_box.set_halign(Gtk.Align.START)
    feedback_buttons_box.append(_make_feedback_button("mail-send-symbolic", "Telegram"))
    feedback_buttons_box.append(_make_feedback_button("chat-message-new-symbolic", "Reddit"))
    faq_column_box.append(feedback_buttons_box)

    return faq_section_box


def _toggle_faq_item(
    opened_index: int, faq_items: list[tuple[Gtk.Box, Gtk.Image]]
) -> None:
    """Accordion behaviour: opening one question closes the others."""
    was_open = faq_items[opened_index][0].get_visible()
    for item_index, (answer_box, chevron_icon) in enumerate(faq_items):
        is_open = item_index == opened_index and not was_open
        answer_box.set_visible(is_open)
        chevron_icon.set_from_icon_name(
            "pan-up-symbolic" if is_open else "pan-down-symbolic"
        )
