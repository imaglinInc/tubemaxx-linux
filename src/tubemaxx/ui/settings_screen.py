"""Settings screen: download location and the 12 theme cards.

Same structure as the original ``SettingsScreen``: three radio cards
for where finished files are saved, then a grid of theme previews
that apply instantly when tapped.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import cairo  # noqa: F401  (registers the cairo.Context converter for DrawingArea)
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from tubemaxx.settings_store import (  # noqa: E402
    SAVE_MODE_ASK,
    SAVE_MODE_DEFAULT,
    SAVE_MODE_FOLDER,
)
from tubemaxx.themes import ALL_THEMES, ThemePalette  # noqa: E402
from tubemaxx.ui.common_widgets import (  # noqa: E402
    clear_box_children,
    make_banner,
    make_icon,
    make_label,
    make_loading_button_content,
)

if TYPE_CHECKING:
    from tubemaxx.ui.main_window import TubeMaxxMainWindow


class SettingsScreen(Gtk.Box):
    """Download-location choices plus theme picker."""

    def __init__(self, main_window: "TubeMaxxMainWindow") -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.main_window = main_window
        self.theme_grid_columns = 6
        self.refresh()

    def set_theme_grid_columns(self, column_count: int) -> None:
        if column_count != self.theme_grid_columns:
            self.theme_grid_columns = column_count
            self.refresh()

    def refresh(self) -> None:
        clear_box_children(self)
        settings = self.main_window.user_settings

        self.append(make_label("Settings", "screen-title"))

        location_title_label = make_label("Download location", "section-title")
        location_title_label.set_margin_top(28)
        self.append(location_title_label)
        location_hint_label = make_label(
            "Where finished files are saved when you tap Save file.", "muted-label", wrap=True
        )
        location_hint_label.set_margin_top(4)
        self.append(location_hint_label)

        location_options_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        location_options_box.set_margin_top(14)
        self.append(location_options_box)

        first_radio_button: Gtk.CheckButton | None = None
        location_option_definitions = [
            (
                SAVE_MODE_DEFAULT,
                "Downloads folder",
                "Saves to your Downloads folder.",
            ),
            (
                SAVE_MODE_FOLDER,
                "Choose a folder",
                "Every file is saved straight into the folder you pick.",
            ),
            (
                SAVE_MODE_ASK,
                "Ask every time",
                "A save dialog opens on every save, so you pick the folder "
                "and file name each time.",
            ),
        ]
        for save_mode, option_title, option_description in location_option_definitions:
            location_card, radio_button = self._build_location_option_card(
                save_mode=save_mode,
                option_title=option_title,
                option_description=option_description,
                is_selected=settings.save_mode == save_mode,
                radio_group_leader=first_radio_button,
            )
            if first_radio_button is None:
                first_radio_button = radio_button
            location_options_box.append(location_card)

        if self.main_window.location_message is not None:
            message_kind, message_text = self.main_window.location_message
            location_message_banner = make_banner(message_text, message_kind)
            location_message_banner.set_margin_top(12)
            self.append(location_message_banner)

        theme_title_label = make_label("Theme", "section-title")
        theme_title_label.set_margin_top(40)
        self.append(theme_title_label)
        theme_hint_label = make_label(
            f"{len(ALL_THEMES)} themes — tap one to apply it everywhere.",
            "muted-label",
            wrap=True,
        )
        theme_hint_label.set_margin_top(4)
        self.append(theme_hint_label)

        theme_grid = Gtk.Grid()
        theme_grid.set_column_spacing(10)
        theme_grid.set_row_spacing(10)
        theme_grid.set_column_homogeneous(True)
        theme_grid.set_margin_top(14)
        for theme_index, theme in enumerate(ALL_THEMES):
            theme_card_button = self._build_theme_card(
                theme, is_selected=theme.theme_id == settings.theme_id
            )
            theme_grid.attach(
                theme_card_button,
                theme_index % self.theme_grid_columns,
                theme_index // self.theme_grid_columns,
                1,
                1,
            )
        self.append(theme_grid)

    # -- download location cards -------------------------------------------

    def _build_location_option_card(
        self,
        save_mode: str,
        option_title: str,
        option_description: str,
        is_selected: bool,
        radio_group_leader: Gtk.CheckButton | None,
    ) -> tuple[Gtk.Box, Gtk.CheckButton]:
        location_card_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        location_card_box.add_css_class("location-card")
        if is_selected:
            location_card_box.add_css_class("location-card-selected")

        radio_text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        radio_text_box.append(make_label(option_title, "location-title"))
        radio_text_box.append(
            make_label(option_description, "location-description", wrap=True)
        )

        radio_button = Gtk.CheckButton()
        radio_button.add_css_class("location-radio")
        radio_button.set_child(radio_text_box)
        if radio_group_leader is not None:
            radio_button.set_group(radio_group_leader)
        radio_button.set_active(is_selected)
        radio_button.update_property([Gtk.AccessibleProperty.LABEL], [option_title])
        radio_button.connect(
            "toggled",
            lambda button, mode=save_mode: (
                self.main_window.select_save_mode(mode) if button.get_active() else None
            ),
        )
        location_card_box.append(radio_button)

        if save_mode == SAVE_MODE_FOLDER:
            location_card_box.append(self._build_folder_picker_row())
        return location_card_box, radio_button

    def _build_folder_picker_row(self) -> Gtk.Box:
        settings = self.main_window.user_settings
        folder_picker_row_box = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL, spacing=10
        )
        folder_picker_row_box.set_margin_top(14)
        folder_picker_row_box.set_margin_start(36)

        folder_name_pill_box = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL, spacing=6
        )
        folder_name_pill_box.add_css_class("folder-name-pill")
        folder_name_pill_box.append(
            make_icon("folder-open-symbolic", 16, "folder-name-icon")
        )
        folder_display_name = (
            Path(settings.download_folder).name
            if settings.download_folder
            else "No folder chosen yet"
        )
        folder_name_label = make_label(folder_display_name)
        folder_name_label.set_ellipsize(3)
        folder_name_pill_box.append(folder_name_label)
        folder_picker_row_box.append(folder_name_pill_box)

        choose_folder_button = Gtk.Button()
        choose_folder_button.add_css_class("folder-button")
        if self.main_window.is_choosing_folder:
            choose_folder_button.set_child(make_loading_button_content("Choosing…"))
            choose_folder_button.set_sensitive(False)
        else:
            choose_folder_button.set_label(
                "Change folder" if settings.download_folder else "Choose folder"
            )
        choose_folder_button.connect(
            "clicked", lambda _button: self.main_window.choose_download_folder()
        )
        folder_picker_row_box.append(choose_folder_button)

        if settings.download_folder:
            remove_folder_button = Gtk.Button(label="Remove")
            remove_folder_button.add_css_class("remove-folder-button")
            remove_folder_button.connect(
                "clicked", lambda _button: self.main_window.remove_download_folder()
            )
            folder_picker_row_box.append(remove_folder_button)
        return folder_picker_row_box

    # -- theme cards ----------------------------------------------------------

    def _build_theme_card(self, theme: ThemePalette, is_selected: bool) -> Gtk.Button:
        theme_card_content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        theme_preview_area = Gtk.DrawingArea()
        theme_preview_area.set_content_height(92)
        theme_preview_area.set_draw_func(
            lambda _area, cairo_context, width, height: _draw_theme_preview(
                cairo_context, width, height, theme, is_selected
            )
        )
        theme_card_content_box.append(theme_preview_area)

        theme_name_row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        theme_name_row_box.set_margin_top(10)
        theme_name_row_box.set_margin_bottom(10)
        theme_name_row_box.set_margin_start(14)
        theme_name_row_box.set_margin_end(14)
        theme_name_label = make_label(theme.display_name, "theme-card-name")
        theme_name_label.set_ellipsize(3)
        theme_name_label.set_hexpand(True)
        theme_name_row_box.append(theme_name_label)
        theme_name_row_box.append(make_label(theme.mode.upper(), "theme-card-mode"))
        theme_card_content_box.append(theme_name_row_box)

        theme_card_button = Gtk.Button()
        theme_card_button.set_child(theme_card_content_box)
        theme_card_button.add_css_class("theme-card")
        if is_selected:
            theme_card_button.add_css_class("theme-card-selected")
        theme_card_button.set_tooltip_text(f"Use {theme.display_name} theme")
        theme_card_button.update_property(
            [Gtk.AccessibleProperty.LABEL], [f"Use {theme.display_name} theme"]
        )
        theme_card_button.connect(
            "clicked",
            lambda _button, theme_id=theme.theme_id: self.main_window.select_theme(theme_id),
        )
        return theme_card_button


def _set_cairo_colour(cairo_context, hex_colour: str) -> None:
    value = hex_colour.lstrip("#")
    cairo_context.set_source_rgb(
        int(value[0:2], 16) / 255,
        int(value[2:4], 16) / 255,
        int(value[4:6], 16) / 255,
    )


def _fill_rounded_rectangle(cairo_context, x, y, width, height, radius) -> None:
    cairo_context.new_sub_path()
    cairo_context.arc(x + width - radius, y + radius, radius, -1.5708, 0)
    cairo_context.arc(x + width - radius, y + height - radius, radius, 0, 1.5708)
    cairo_context.arc(x + radius, y + height - radius, radius, 1.5708, 3.1416)
    cairo_context.arc(x + radius, y + radius, radius, 3.1416, 4.7124)
    cairo_context.close_path()
    cairo_context.fill()


def _draw_theme_preview(cairo_context, width, height, theme: ThemePalette, is_selected: bool) -> None:
    """Miniature of the app in this theme, like the original preview."""
    _set_cairo_colour(cairo_context, theme.background)
    cairo_context.rectangle(0, 0, width, height)
    cairo_context.fill()

    padding = 12
    # Header row: accent dot + title bar (+ check badge when selected).
    _set_cairo_colour(cairo_context, theme.accent)
    cairo_context.arc(padding + 7, padding + 7, 7, 0, 6.2832)
    cairo_context.fill()
    _set_cairo_colour(cairo_context, theme.text)
    _fill_rounded_rectangle(cairo_context, padding + 20, padding + 3, 40, 8, 4)
    if is_selected:
        _set_cairo_colour(cairo_context, theme.accent)
        cairo_context.arc(width - padding - 10, padding + 10, 10, 0, 6.2832)
        cairo_context.fill()
        _set_cairo_colour(cairo_context, theme.on_accent)
        cairo_context.set_line_width(2.4)
        cairo_context.move_to(width - padding - 15, padding + 10)
        cairo_context.line_to(width - padding - 11, padding + 14)
        cairo_context.line_to(width - padding - 5, padding + 6)
        cairo_context.stroke()

    # Surface card with track bars and the two gradient-button colours.
    card_y = padding + 24
    card_height = height - card_y - padding
    _set_cairo_colour(cairo_context, theme.surface)
    _fill_rounded_rectangle(
        cairo_context, padding, card_y, width - padding * 2, card_height, 12
    )
    _set_cairo_colour(cairo_context, theme.border)
    cairo_context.set_line_width(1)
    cairo_context.rectangle(padding, card_y, width - padding * 2, card_height)
    cairo_context.stroke()

    inner_x = padding + 8
    inner_width = width - padding * 2 - 16
    _set_cairo_colour(cairo_context, theme.track)
    _fill_rounded_rectangle(cairo_context, inner_x, card_y + 8, inner_width * 0.75, 8, 4)
    _fill_rounded_rectangle(cairo_context, inner_x, card_y + 22, inner_width * 0.5, 8, 4)
    button_y = card_y + card_height - 24
    button_width = (inner_width - 6) / 2
    _set_cairo_colour(cairo_context, theme.accent)
    _fill_rounded_rectangle(cairo_context, inner_x, button_y, button_width, 16, 6)
    _set_cairo_colour(cairo_context, theme.secondary)
    _fill_rounded_rectangle(
        cairo_context, inner_x + button_width + 6, button_y, button_width, 16, 6
    )
