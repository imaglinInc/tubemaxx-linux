"""Small reusable GTK4 widgets shared by every screen.

Each ``make_*`` function builds one widget exactly as it appears in the
original design (same sizes, radii and labels) and returns it; screens
only arrange them.  Colours come from CSS classes in ``themes.py``.
"""

from __future__ import annotations

import hashlib
import threading
import urllib.request
from collections.abc import Callable
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402


def add_css_classes(widget: Gtk.Widget, *class_names: str) -> Gtk.Widget:
    for class_name in class_names:
        widget.add_css_class(class_name)
    return widget


def make_label(
    text: str,
    css_class: str | None = None,
    *,
    wrap: bool = False,
    x_alignment: float = 0.0,
    use_markup: bool = False,
) -> Gtk.Label:
    label = Gtk.Label(label=text, xalign=x_alignment, wrap=wrap, use_markup=use_markup)
    if css_class:
        label.add_css_class(css_class)
    return label


def make_icon(icon_name: str, pixel_size: int = 20, css_class: str | None = None) -> Gtk.Image:
    icon_image = Gtk.Image.new_from_icon_name(icon_name)
    icon_image.set_pixel_size(pixel_size)
    if css_class:
        icon_image.add_css_class(css_class)
    return icon_image


def make_icon_button(
    icon_name: str,
    accessible_label: str,
    on_clicked: Callable[[], None],
    css_class: str = "icon-button",
    pixel_size: int = 22,
) -> Gtk.Button:
    icon_button = Gtk.Button()
    icon_button.set_child(make_icon(icon_name, pixel_size))
    icon_button.add_css_class(css_class)
    icon_button.set_tooltip_text(accessible_label)
    icon_button.update_property([Gtk.AccessibleProperty.LABEL], [accessible_label])
    icon_button.connect("clicked", lambda _button: on_clicked())
    return icon_button


def make_pill_label(text: str, icon_name: str | None, pill_css_class: str) -> Gtk.Box:
    """Rounded badge like ``🛡 No Login`` under the home headline."""
    pill_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    pill_box.add_css_class("pill")
    pill_box.add_css_class(pill_css_class)
    if icon_name:
        icon_css_class = (
            "pill-icon-secondary" if pill_css_class == "pill-orange" else "pill-icon"
        )
        pill_box.append(make_icon(icon_name, 16, icon_css_class))
    pill_box.append(make_label(text))
    return pill_box


def make_section_label(text: str) -> Gtk.Label:
    """Bold 15px label above a chip group (``Format``, ``Quality``…)."""
    section_label = make_label(text, "section-label")
    section_label.set_margin_bottom(10)
    return section_label


def make_chip_button(
    main_text: str,
    sub_text: str | None,
    size_text: str | None,
    is_selected: bool,
    tone: str,
    on_clicked: Callable[[], None],
) -> Gtk.Button:
    """One selectable option chip (format / quality / frame rate / bitrate)."""
    chip_content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
    chip_content_box.set_halign(Gtk.Align.CENTER)
    chip_content_box.append(make_label(main_text, "chip-main-label", x_alignment=0.5))
    if sub_text:
        chip_content_box.append(make_label(sub_text, "chip-sub-label", x_alignment=0.5))
    if size_text:
        chip_content_box.append(make_label(size_text, "chip-sub-label", x_alignment=0.5))

    chip_button = Gtk.Button()
    chip_button.set_child(chip_content_box)
    chip_button.add_css_class("chip")
    if is_selected:
        chip_button.add_css_class(f"chip-selected-{tone}")
    chip_button.set_hexpand(True)
    chip_button.connect("clicked", lambda _button: on_clicked())
    return chip_button


def make_chip_flow_box(chip_buttons: list[Gtk.Button], chips_per_row: int) -> Gtk.FlowBox:
    """Grid of chips that wraps like the original responsive chip grids."""
    chip_flow_box = Gtk.FlowBox()
    chip_flow_box.set_selection_mode(Gtk.SelectionMode.NONE)
    chip_flow_box.set_homogeneous(True)
    chip_flow_box.set_min_children_per_line(2)
    chip_flow_box.set_max_children_per_line(max(2, chips_per_row))
    chip_flow_box.set_column_spacing(8)
    chip_flow_box.set_row_spacing(8)
    for chip_button in chip_buttons:
        chip_flow_box.append(chip_button)
    return chip_flow_box


class SegmentedControl(Gtk.Box):
    """Two-option pill switch, e.g. ``Single video | Whole playlist``.

    ``selected_style`` is ``"video"``/``"audio"`` for the gradient look
    or ``"plain"`` for the white-card look used by the scope switch.
    """

    def __init__(
        self,
        options: list[tuple[str, str, str]],  # (value, label, icon name)
        selected_value: str,
        selected_style: str,
        on_selection_changed: Callable[[str], None],
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.add_css_class("segmented-track")
        self.set_homogeneous(True)
        self._selected_style = selected_style
        self._on_selection_changed = on_selection_changed
        self._option_buttons: dict[str, Gtk.Button] = {}
        self._option_icons: dict[str, Gtk.Image] = {}
        self._option_labels: dict[str, Gtk.Label] = {}
        self._is_loading = False

        for option_value, option_label, option_icon_name in options:
            option_content_box = Gtk.Box(
                orientation=Gtk.Orientation.HORIZONTAL, spacing=8
            )
            option_content_box.set_halign(Gtk.Align.CENTER)
            option_icon = make_icon(option_icon_name, 20)
            option_text_label = make_label(option_label)
            option_content_box.append(option_icon)
            option_content_box.append(option_text_label)

            option_button = Gtk.Button()
            option_button.set_child(option_content_box)
            option_button.add_css_class("segment-button")
            option_button.connect(
                "clicked",
                lambda _button, value=option_value: self._handle_option_clicked(value),
            )
            self._option_buttons[option_value] = option_button
            self._option_icons[option_value] = option_icon
            self._option_labels[option_value] = option_text_label
            self.append(option_button)

        self.set_selected_value(selected_value)

    def _handle_option_clicked(self, option_value: str) -> None:
        self.set_selected_value(option_value)
        self._on_selection_changed(option_value)

    def set_selected_value(self, selected_value: str) -> None:
        for option_value, option_button in self._option_buttons.items():
            for style_name in ("video", "audio", "plain"):
                option_button.remove_css_class(f"segment-button-selected-{style_name}")
            if option_value == selected_value:
                option_button.add_css_class(
                    f"segment-button-selected-{self._selected_style}"
                )

    def set_selected_style(self, selected_style: str, selected_value: str) -> None:
        """Change the selected look (video gradient vs audio gradient)."""
        self._selected_style = selected_style
        self.set_selected_value(selected_value)

    def set_option_label(self, option_value: str, new_label: str) -> None:
        self._option_labels[option_value].set_label(new_label)

    def set_option_loading(self, option_value: str, is_loading: bool) -> None:
        """Swap one option's icon for a spinner while it loads."""
        option_button = self._option_buttons[option_value]
        option_button.set_sensitive(not is_loading)
        if is_loading == self._is_loading:
            return
        self._is_loading = is_loading
        content_box = option_button.get_child()
        if is_loading:
            spinner = Gtk.Spinner()
            spinner.start()
            content_box.remove(self._option_icons[option_value])
            content_box.prepend(spinner)
            self._loading_spinner = spinner
        else:
            content_box.remove(self._loading_spinner)
            content_box.prepend(self._option_icons[option_value])


def make_primary_button(
    button_text: str,
    tone: str,
    on_clicked: Callable[[], None],
    icon_name: str | None = "folder-download-symbolic",
    summary_text: str | None = None,
) -> Gtk.Button:
    """The big gradient call-to-action button (``Get Download Options``)."""
    button_content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
    button_content_box.set_halign(Gtk.Align.CENTER)
    button_content_box.set_valign(Gtk.Align.CENTER)
    title_row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    title_row_box.set_halign(Gtk.Align.CENTER)
    title_row_box.set_valign(Gtk.Align.CENTER)
    if icon_name:
        title_row_box.append(make_icon(icon_name, 22))
    title_row_box.append(make_label(button_text))
    button_content_box.append(title_row_box)
    if summary_text:
        button_content_box.append(
            make_label(summary_text, "button-summary-label", x_alignment=0.5)
        )

    primary_button = Gtk.Button()
    primary_button.set_child(button_content_box)
    primary_button.add_css_class(f"primary-button-{tone}")
    if summary_text:
        primary_button.add_css_class("primary-button-large")
    primary_button.set_hexpand(True)
    primary_button.connect("clicked", lambda _button: on_clicked())
    return primary_button


def make_loading_button_content(loading_text: str) -> Gtk.Box:
    """Spinner + text shown inside a primary button while it works."""
    loading_content_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    loading_content_box.set_halign(Gtk.Align.CENTER)
    spinner = Gtk.Spinner()
    spinner.start()
    loading_content_box.append(spinner)
    loading_content_box.append(make_label(loading_text))
    return loading_content_box


def make_banner(
    banner_text: str,
    banner_kind: str,
    on_dismiss: Callable[[], None] | None = None,
    icon_name: str | None = None,
) -> Gtk.Box:
    """Coloured message strip (error / success / info / warning)."""
    banner_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    banner_box.add_css_class("banner")
    banner_box.add_css_class(f"banner-{banner_kind}")
    if icon_name:
        banner_box.append(make_icon(icon_name, 20, f"banner-icon-{banner_kind}"))
    banner_label = make_label(banner_text, wrap=True)
    banner_label.set_hexpand(True)
    banner_box.append(banner_label)
    if on_dismiss is not None:
        dismiss_button = make_icon_button(
            "window-close-symbolic", "Dismiss message", on_dismiss, pixel_size=16
        )
        banner_box.append(dismiss_button)
    return banner_box


def clear_box_children(container_box: Gtk.Box) -> None:
    """Remove every child widget from a box (before rebuilding it)."""
    while True:
        child_widget = container_box.get_first_child()
        if child_widget is None:
            return
        container_box.remove(child_widget)


def run_in_background(
    background_work: Callable[[], object],
    on_finished: Callable[[object], None],
    on_failed: Callable[[Exception], None],
) -> None:
    """Run blocking work off the UI thread, report back on the UI thread."""

    def background_thread() -> None:
        try:
            work_result = background_work()
        except Exception as work_error:  # surfaced to the user by the caller
            GLib.idle_add(on_failed, work_error)
        else:
            GLib.idle_add(on_finished, work_result)

    threading.Thread(target=background_thread, daemon=True).start()


# ----------------------------------------------------------------------
# Remote thumbnails
# ----------------------------------------------------------------------

_thumbnail_cache_directory = Path(GLib.get_user_cache_dir()) / "tubemaxx" / "thumbnails"


def load_remote_picture(
    picture_widget: Gtk.Picture,
    image_url: str | None,
    placeholder_widget: Gtk.Widget | None = None,
) -> None:
    """Download a thumbnail into the cache and show it in ``picture_widget``."""
    if not image_url:
        return
    cache_file_name = hashlib.sha256(image_url.encode("utf-8")).hexdigest() + ".img"
    cache_file_path = _thumbnail_cache_directory / cache_file_name

    def show_cached_picture() -> None:
        if cache_file_path.is_file():
            picture_widget.set_filename(str(cache_file_path))
            picture_widget.set_visible(True)
            # The placeholder stays visible underneath: it is the
            # overlay's main child and gives the overlay its size.
            # Hiding it collapses the overlay and the picture then
            # overflows on top of the following text.

    if cache_file_path.is_file():
        show_cached_picture()
        return

    def download_thumbnail() -> None:
        _thumbnail_cache_directory.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(
            image_url, headers={"User-Agent": "TubeMaxx/1.0 (Linux; GTK4)"}
        )
        with urllib.request.urlopen(request, timeout=15) as response:
            cache_file_path.write_bytes(response.read())
        GLib.idle_add(show_cached_picture)

    threading.Thread(target=lambda: _download_quietly(download_thumbnail), daemon=True).start()


def _download_quietly(download_function: Callable[[], None]) -> None:
    try:
        download_function()
    except Exception:
        pass  # a missing thumbnail must never break the screen


def copy_text_to_clipboard(text: str) -> None:
    display = Gdk.Display.get_default()
    if display is not None:
        display.get_clipboard().set(text)


def open_external_url(url: str) -> None:
    Gio.AppInfo.launch_default_for_uri(url, None)


class MaxWidthBox(Gtk.Widget):
    """Centres its child at a maximum width, like CSS ``max-w-3xl mx-auto``.

    A plain Gtk.Box cannot do this: wrapping labels report a natural
    width wider than the cap and their ``hexpand`` propagates, so the
    column stretches to the full page width.
    """

    def __init__(self, maximum_width: int) -> None:
        super().__init__()
        self.maximum_width = maximum_width
        self._child_widget: Gtk.Widget | None = None

    def set_child(self, child_widget: Gtk.Widget) -> None:
        if self._child_widget is not None:
            self._child_widget.unparent()
        self._child_widget = child_widget
        child_widget.set_parent(self)

    def do_dispose(self) -> None:
        if self._child_widget is not None:
            self._child_widget.unparent()
            self._child_widget = None
        Gtk.Widget.do_dispose(self)

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, orientation, for_size):
        if self._child_widget is None:
            return (0, 0, -1, -1)
        if orientation == Gtk.Orientation.HORIZONTAL:
            minimum, natural, _, _ = self._child_widget.measure(orientation, for_size)
            return (
                min(minimum, self.maximum_width),
                min(natural, self.maximum_width),
                -1,
                -1,
            )
        capped_size = (
            min(for_size, self.maximum_width) if for_size > 0 else self.maximum_width
        )
        return self._child_widget.measure(orientation, capped_size)

    def do_size_allocate(self, width, height, baseline) -> None:
        if self._child_widget is None:
            return
        child_width = min(width, self.maximum_width)
        child_allocation = Gdk.Rectangle()
        child_allocation.x = (width - child_width) // 2
        child_allocation.y = 0
        child_allocation.width = child_width
        child_allocation.height = height
        self._child_widget.size_allocate(child_allocation, baseline)


class AspectRatioBox(Gtk.Widget):
    """Full-width box keeping a fixed aspect ratio, like CSS ``aspect-video``.

    Gtk.AspectFrame centres its child at natural size inside a vertical
    box, which made the thumbnail tiny; this widget reports its height
    from the allocated width instead.
    """

    def __init__(self, width_ratio: float = 16.0, height_ratio: float = 9.0) -> None:
        super().__init__()
        self.aspect_ratio = width_ratio / height_ratio
        self._child_widget: Gtk.Widget | None = None

    def set_child(self, child_widget: Gtk.Widget) -> None:
        if self._child_widget is not None:
            self._child_widget.unparent()
        self._child_widget = child_widget
        child_widget.set_parent(self)

    def do_dispose(self) -> None:
        if self._child_widget is not None:
            self._child_widget.unparent()
            self._child_widget = None
        Gtk.Widget.do_dispose(self)

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, orientation, for_size):
        if orientation == Gtk.Orientation.VERTICAL and for_size > 0:
            height = round(for_size / self.aspect_ratio)
            return (height, height, -1, -1)
        if self._child_widget is None:
            return (0, 0, -1, -1)
        return self._child_widget.measure(orientation, for_size)

    def do_size_allocate(self, width, height, baseline) -> None:
        if self._child_widget is None:
            return
        child_allocation = Gdk.Rectangle()
        child_allocation.x = 0
        child_allocation.y = 0
        child_allocation.width = width
        child_allocation.height = height
        self._child_widget.size_allocate(child_allocation, baseline)
