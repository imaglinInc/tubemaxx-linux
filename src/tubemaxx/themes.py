"""The 12 TubeMaxx colour themes and the GTK CSS built from them.

The palettes are copied 1:1 from the original ``space-theme.css``.
The web version derived tints with CSS ``color-mix()``; GTK CSS has no
``color-mix()``, so :func:`mix_colours` does the same maths in Python
and the generated stylesheet only contains plain hex colours.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ThemePalette:
    """One selectable theme: identity plus its base colours."""

    theme_id: str                 # e.g. "violet-dark" (stored in settings)
    display_name: str             # e.g. "Midnight Violet"
    mode: str                     # "light" or "dark"
    paired_theme_id: str          # light <-> dark partner for the header toggle
    background: str
    surface: str
    surface_alt: str
    track: str
    text: str
    text_soft: str
    dim: str
    dim_soft: str
    border: str
    accent: str
    accent_secondary_shade: str   # --accent-2 in the original CSS
    secondary: str
    secondary_secondary_shade: str
    on_accent: str = "#ffffff"    # text colour on gradient buttons


ALL_THEMES: tuple[ThemePalette, ...] = (
    ThemePalette("violet-light", "Violet", "light", "violet-dark",
                 "#fbfaff", "#ffffff", "#faf9fe", "#f1eefb",
                 "#171233", "#3d3763", "#6f6a8f", "#a49ec2",
                 "#ece9f7", "#6c2cf5", "#4f46e5", "#ec2c6d", "#e11d63"),
    ThemePalette("violet-dark", "Midnight Violet", "dark", "violet-light",
                 "#100c24", "#1c1740", "#221c4a", "#251e52",
                 "#f4f2ff", "#d8d3f4", "#aaa2cc", "#857da9",
                 "#322a68", "#8b5cf6", "#6366f1", "#f43f6e", "#ec2c6d"),
    ThemePalette("ocean-light", "Ocean", "light", "ocean-dark",
                 "#f4fafe", "#ffffff", "#eff8fd", "#e0f2fe",
                 "#0b2536", "#24506b", "#55778d", "#93b4c6",
                 "#d9edf7", "#0284c7", "#0891b2", "#0f766e", "#0d9488"),
    ThemePalette("ocean-dark", "Deep Ocean", "dark", "ocean-light",
                 "#061826", "#0b2a3f", "#0e334d", "#103a56",
                 "#eaf7ff", "#c3e2f2", "#8fb8cc", "#5f8aa3",
                 "#16425f", "#0284c7", "#0e7490", "#0d9488", "#059669"),
    ThemePalette("forest-light", "Forest", "light", "forest-dark",
                 "#f5fbf6", "#ffffff", "#effaf1", "#dcfce7",
                 "#12291a", "#2f5240", "#57755f", "#94b3a2",
                 "#d9efdf", "#15803d", "#059669", "#d97706", "#ea580c"),
    ThemePalette("forest-dark", "Emerald Night", "dark", "forest-light",
                 "#071a10", "#0d2b1a", "#113620", "#143d24",
                 "#ecfdf3", "#c8ecd4", "#8fc3a3", "#5d8a6e",
                 "#1b4a2c", "#16a34a", "#059669", "#d97706", "#b45309"),
    ThemePalette("sunset-light", "Sunset", "light", "sunset-dark",
                 "#fff8f2", "#ffffff", "#fff3e8", "#ffedd5",
                 "#331708", "#6b3a1e", "#8a6a52", "#c2a189",
                 "#fde8d7", "#ea580c", "#dc2626", "#db2777", "#9333ea"),
    ThemePalette("sunset-dark", "Ember", "dark", "sunset-light",
                 "#1d0f08", "#2d1a0f", "#38220f", "#402512",
                 "#fff4e8", "#f3d9c2", "#c8a586", "#96765c",
                 "#4f2f1a", "#ea580c", "#dc2626", "#e11d63", "#9333ea"),
    ThemePalette("rose-light", "Rose", "light", "rose-dark",
                 "#fff7fa", "#ffffff", "#fdf2f7", "#fce7f3",
                 "#330f22", "#66304c", "#8a5a72", "#c29aaf",
                 "#fbdcea", "#db2777", "#9333ea", "#7c3aed", "#4f46e5"),
    ThemePalette("rose-dark", "Plum Noir", "dark", "rose-light",
                 "#1e0a16", "#2e1222", "#38172b", "#401b31",
                 "#fff0f7", "#f3cfe0", "#c794ad", "#96657e",
                 "#52203c", "#ec2c6d", "#9333ea", "#8b5cf6", "#6366f1"),
    ThemePalette("mono-light", "Paper Mono", "light", "mono-dark",
                 "#fafafa", "#ffffff", "#f4f4f5", "#e4e4e7",
                 "#111113", "#3f3f46", "#5f5f68", "#a1a1aa",
                 "#e4e4e7", "#18181b", "#3f3f46", "#52525b", "#27272a"),
    ThemePalette("mono-dark", "AMOLED", "dark", "mono-light",
                 "#000000", "#101012", "#17171a", "#1f1f23",
                 "#fafafa", "#d4d4d8", "#a1a1aa", "#71717a",
                 "#26262b", "#fafafa", "#d4d4d8", "#e4e4e7", "#a1a1aa",
                 on_accent="#111113"),
)

DEFAULT_LIGHT_THEME_ID = "violet-light"
DEFAULT_DARK_THEME_ID = "violet-dark"


def find_theme(theme_id: str | None) -> ThemePalette:
    """Return the theme with this id, falling back to Violet (light)."""
    for theme in ALL_THEMES:
        if theme.theme_id == theme_id:
            return theme
    return ALL_THEMES[0]


def mix_colours(first_hex: str, first_weight_percent: float, second_hex: str) -> str:
    """Python version of CSS ``color-mix(in srgb, first p%, second)``."""
    def channels(hex_colour: str) -> tuple[int, int, int]:
        value = hex_colour.lstrip("#")
        return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)

    first = channels(first_hex)
    second = channels(second_hex)
    weight = first_weight_percent / 100.0
    mixed = tuple(
        round(first_channel * weight + second_channel * (1 - weight))
        for first_channel, second_channel in zip(first, second)
    )
    return "#{:02x}{:02x}{:02x}".format(*mixed)


def build_theme_css(theme: ThemePalette) -> str:
    """Build the complete GTK stylesheet for one theme.

    Widget code only adds CSS class names (``primary-button-video``,
    ``chip-selected-audio``…); every colour lives here, so switching
    theme is just reloading this stylesheet.
    """
    accent_text = mix_colours(theme.accent, 68, theme.text)
    secondary_text = mix_colours(theme.secondary, 68, theme.text)
    violet_tint = mix_colours(theme.accent, 9, theme.surface)
    violet_tint_strong = mix_colours(theme.accent, 17, theme.surface)
    pink_tint = mix_colours(theme.secondary, 9, theme.surface)
    orange_tint = mix_colours("#f97316", 12, theme.surface)
    emerald_tint = mix_colours("#10b981", 12, theme.surface)
    blue_tint = mix_colours("#3b82f6", 12, theme.surface)
    red_tint = mix_colours("#ef4444", 10, theme.surface)
    red_tint_strong = mix_colours("#ef4444", 18, theme.surface)
    red_border = mix_colours("#ef4444", 24, theme.surface)
    amber_tint = mix_colours("#f59e0b", 13, theme.surface)
    amber_border = mix_colours("#f59e0b", 38, theme.surface)
    amber_text = mix_colours("#d97706", 62, theme.text)
    success = mix_colours("#10b981", 68, theme.text)
    danger = mix_colours("#ef4444", 72, theme.text)
    tab_hover = mix_colours(theme.surface, 65, theme.track)

    return f"""
    window.tubemaxx-window {{
        background-color: {theme.background};
        color: {theme.text};
        font-family: "Satoshi", "Inter", "Cantarell", "DejaVu Sans", sans-serif;
        font-size: 15px;
    }}
    scrolledwindow, viewport {{ background-color: transparent; border: none; }}
    scrollbar {{ background-color: transparent; border: none; }}
    scrollbar slider {{ background-color: {theme.dim_soft}; border-radius: 999px; min-width: 6px; min-height: 6px; }}

    label {{ color: {theme.text}; }}
    .logo-bolt {{ color: {theme.accent}; font-size: 26px; font-weight: 900; }}
    .logo-text {{ font-size: 20px; font-weight: 900; }}
    .headline {{ font-size: 60px; font-weight: 900; line-height: 1.05; }}
    .headline-accent {{ color: {theme.secondary}; }}
    .headline-narrow {{ font-size: 42px; }}
    .headline-extra-large {{ font-size: 72px; }}
    .screen-title {{ font-size: 30px; font-weight: 900; }}
    .section-title {{ font-size: 18px; font-weight: 900; }}
    .section-label {{ font-size: 15px; font-weight: 700; }}
    .muted-label {{ color: {theme.dim}; font-size: 14px; font-weight: 500; }}
    .small-muted-label {{ color: {theme.dim}; font-size: 12px; font-weight: 500; }}
    .soft-label {{ color: {theme.text_soft}; font-size: 14px; font-weight: 500; }}
    .error-label {{ color: {danger}; font-size: 14px; font-weight: 500; }}
    .success-label {{ color: {success}; font-size: 12px; font-weight: 700; }}
    .danger-label {{ color: {danger}; font-size: 12px; font-weight: 700; }}
    .accent-label {{ color: {accent_text}; font-size: 12px; font-weight: 700; }}
    .job-title {{ font-size: 14px; font-weight: 700; }}
    .media-title {{ font-size: 24px; font-weight: 800; line-height: 1.25; }}
    .footer-label {{ color: {theme.dim}; font-size: 14px; }}

    button {{ background-image: none; box-shadow: none; border: none; }}
    .icon-button {{
        background-color: transparent; color: {theme.text_soft};
        border-radius: 999px; min-width: 40px; min-height: 40px; padding: 0;
    }}
    .icon-button:hover {{ background-color: {violet_tint}; }}
    .back-button {{
        background-color: {theme.surface}; color: {theme.text};
        border: 1px solid {theme.border}; border-radius: 999px;
        min-width: 40px; min-height: 40px; padding: 0;
        box-shadow: 0 1px 3px alpha(black, 0.08);
    }}
    .back-button:hover {{ background-color: {violet_tint}; }}
    .small-round-button {{
        background-color: {theme.surface_alt}; color: {theme.dim};
        border: 1px solid {theme.border}; border-radius: 999px;
        min-width: 40px; min-height: 40px; padding: 0;
    }}
    .small-round-button:hover {{ background-color: {red_tint}; color: {danger}; }}
    .entry-action-button {{
        background-color: {violet_tint}; color: {accent_text};
        border-radius: 999px; min-width: 36px; min-height: 36px; padding: 0;
    }}
    .entry-action-button:hover {{ background-color: {violet_tint_strong}; }}

    .card {{
        background-color: {theme.surface};
        border: 1px solid {theme.border};
        border-radius: 24px;
        box-shadow: 0 1px 3px alpha(black, 0.06);
    }}
    .form-card {{
        background-color: {theme.surface};
        border: 1px solid {theme.border};
        border-radius: 28px;
        box-shadow: 0 4px 16px alpha(black, 0.08);
    }}
    .pill {{ border-radius: 999px; padding: 6px 12px; }}
    .pill label {{ color: {theme.text_soft}; font-size: 13px; font-weight: 700; }}
    .pill-violet {{ background-color: {violet_tint}; }}
    .pill-orange {{ background-color: {orange_tint}; }}
    .pill-icon {{ color: {accent_text}; }}
    .pill-icon-secondary {{ color: {theme.secondary}; }}

    .segmented-track {{ background-color: {theme.track}; border-radius: 20px; padding: 6px; }}
    .segment-button {{
        background-color: transparent; color: {theme.text_soft};
        border-radius: 16px; min-height: 48px; padding: 6px 12px;
        font-size: 15px; font-weight: 800;
    }}
    .segment-button:hover {{ background-color: {tab_hover}; }}
    .segment-button label {{ color: inherit; }}
    .segment-button-selected-video {{
        background-image: linear-gradient(92deg, {theme.accent}, {theme.accent_secondary_shade});
        color: {theme.on_accent};
    }}
    .segment-button-selected-audio {{
        background-image: linear-gradient(92deg, {theme.secondary}, {theme.secondary_secondary_shade});
        color: {theme.on_accent};
    }}
    .segment-button-selected-plain {{
        background-color: {theme.surface}; color: {theme.text};
        border: 1px solid {theme.border};
        box-shadow: 0 1px 3px alpha(black, 0.08);
    }}

    .url-entry-box {{
        background-color: {theme.surface_alt};
        border: 1px solid {theme.border};
        border-radius: 16px; padding: 4px 8px 4px 16px;
    }}
    .url-entry-box:focus-within {{ border: 2px solid {theme.accent}; padding: 3px 7px 3px 15px; }}
    entry.url-entry {{
        background-color: transparent; background-image: none;
        border: none; box-shadow: none; outline: none;
        color: {theme.text}; font-size: 16px; font-weight: 500;
        min-height: 48px; padding: 0;
    }}
    entry.url-entry placeholder {{ color: {theme.dim_soft}; }}
    .url-entry-icon {{ color: {theme.dim}; }}

    .primary-button-video, .primary-button-audio {{
        color: {theme.on_accent}; border-radius: 16px;
        min-height: 40px; padding: 8px 20px;
        font-size: 18px; font-weight: 800;
    }}
    .primary-button-video {{
        background-image: linear-gradient(92deg, {theme.accent}, {theme.accent_secondary_shade});
        box-shadow: none;
    }}
    .primary-button-audio {{
        background-image: linear-gradient(92deg, {theme.secondary}, {theme.secondary_secondary_shade});
        box-shadow: none;
    }}
    .primary-button-video label, .primary-button-audio label {{ color: {theme.on_accent}; }}
    .primary-button-video:disabled, .primary-button-audio:disabled {{ opacity: 0.55; box-shadow: none; }}
    .button-summary-label {{ font-size: 15px; font-weight: 700; opacity: 0.9; }}
    .primary-button-large {{ border-radius: 20px; padding: 16px 20px; }}
    .round-save-button-video, .round-save-button-audio {{
        color: {theme.on_accent}; border-radius: 999px;
        min-width: 40px; min-height: 40px; padding: 0;
    }}
    .round-save-button-video {{ background-image: linear-gradient(92deg, {theme.accent}, {theme.accent_secondary_shade}); }}
    .round-save-button-audio {{ background-image: linear-gradient(92deg, {theme.secondary}, {theme.secondary_secondary_shade}); }}
    .cancel-button {{
        background-color: {red_tint}; color: {danger};
        border-radius: 999px; padding: 6px 14px;
        font-size: 12px; font-weight: 700;
    }}
    .cancel-button:hover {{ background-color: {red_tint_strong}; }}
    .cancel-button label {{ color: {danger}; }}
    .folder-button {{
        background-image: linear-gradient(92deg, {theme.accent}, {theme.accent_secondary_shade});
        color: {theme.on_accent}; border-radius: 999px;
        min-height: 40px; padding: 6px 16px; font-size: 14px; font-weight: 800;
    }}
    .folder-button label {{ color: {theme.on_accent}; }}
    .remove-folder-button {{
        background-color: {theme.surface_alt}; color: {theme.dim};
        border: 1px solid {theme.border}; border-radius: 999px;
        min-height: 40px; padding: 6px 16px; font-size: 14px; font-weight: 700;
    }}
    .remove-folder-button:hover {{ background-color: {red_tint}; color: {danger}; }}

    .feature-box {{ border-radius: 16px; min-width: 56px; min-height: 56px; }}
    .feature-box-pink {{ background-color: {pink_tint}; }}
    .feature-box-emerald {{ background-color: {emerald_tint}; }}
    .feature-box-blue {{ background-color: {blue_tint}; }}
    .feature-box-orange {{ background-color: {orange_tint}; }}
    .feature-badge {{
        border-radius: 6px; padding: 2px 6px;
        font-size: 11px; font-weight: 900; color: {theme.on_accent};
    }}
    .feature-badge-secondary {{ background-color: {theme.secondary}; }}
    .feature-badge-accent {{ background-color: {theme.accent_secondary_shade}; }}
    .feature-icon-accent {{ color: {accent_text}; }}
    .feature-icon-secondary {{ color: {secondary_text}; }}
    .feature-label {{ color: {theme.text_soft}; font-size: 12px; font-weight: 700; }}

    flowbox, flowboxchild {{ background-color: transparent; padding: 0; }}
    .chip {{
        background-color: {theme.surface_alt}; color: {theme.text};
        border: 1px solid {theme.border}; border-radius: 16px;
        min-height: 44px; padding: 10px 8px;
    }}
    .chip:hover {{ background-color: {violet_tint}; }}
    .chip-main-label {{ font-size: 16px; font-weight: 800; }}
    .chip-sub-label {{ color: {theme.dim}; font-size: 11px; font-weight: 600; }}
    .chip-selected-video {{
        background-color: {violet_tint}; color: {accent_text};
        border: 2px solid {theme.accent}; padding: 9px 7px;
    }}
    .chip-selected-video .chip-main-label, .chip-selected-video .chip-sub-label {{ color: {accent_text}; }}
    .chip-selected-audio {{
        background-color: {pink_tint}; color: {secondary_text};
        border: 2px solid {theme.secondary}; padding: 9px 7px;
    }}
    .chip-selected-audio .chip-main-label, .chip-selected-audio .chip-sub-label {{ color: {secondary_text}; }}

    .banner {{ border-radius: 16px; padding: 12px 16px; }}
    .banner label {{ font-size: 14px; font-weight: 500; }}
    .banner-error {{ background-color: {red_tint}; border: 1px solid {red_border}; }}
    .banner-error label {{ color: {danger}; }}
    .banner-success {{ background-color: {emerald_tint}; border: 1px solid {theme.border}; }}
    .banner-success label {{ color: {success}; }}
    .banner-info {{ background-color: {violet_tint}; border: 1px solid {theme.border}; }}
    .banner-info label {{ color: {theme.text_soft}; }}
    .banner-warning {{ background-color: {amber_tint}; border: 1px solid {amber_border}; }}
    .banner-warning label {{ color: {amber_text}; }}
    .banner-icon-warning {{ color: {amber_text}; }}

    progressbar trough {{
        background-color: {theme.track}; border: none;
        border-radius: 999px; min-height: 10px;
    }}
    progressbar.progress-video progress {{
        background-image: linear-gradient(92deg, {theme.accent}, {theme.accent_secondary_shade});
        border: none; border-radius: 999px;
    }}
    progressbar.progress-audio progress {{
        background-image: linear-gradient(92deg, {theme.secondary}, {theme.secondary_secondary_shade});
        border: none; border-radius: 999px;
    }}

    .thumbnail-frame {{ border-radius: 24px; }}
    .thumbnail-picture {{ border-radius: 24px; background-color: {violet_tint_strong}; }}
    .hero-picture {{ border-radius: 28px; }}
    .duration-badge {{
        background-color: alpha(black, 0.8); color: white;
        border-radius: 6px; padding: 2px 6px;
        font-size: 12px; font-weight: 700;
    }}
    .duration-badge label {{ color: white; }}
    .live-badge {{
        background-color: {red_tint}; border-radius: 999px; padding: 4px 10px;
    }}
    .live-badge label {{ color: {danger}; font-size: 12px; font-weight: 700; }}
    .thumbnail-placeholder {{
        background-image: linear-gradient(135deg, {violet_tint_strong}, {pink_tint});
        border-radius: 12px; color: {accent_text};
        min-width: 80px; min-height: 45px;
    }}
    .thumbnail-placeholder-large {{ border-radius: 24px; }}
    .playlist-entry-index {{ color: {theme.dim_soft}; font-size: 14px; font-weight: 900; }}
    .playlist-entry-title {{ font-size: 14px; font-weight: 600; }}

    switch {{ background-color: {mix_colours(theme.text, 20, theme.surface)}; border: none; border-radius: 999px; }}
    switch slider {{ background-color: white; border: none; border-radius: 999px; box-shadow: 0 1px 3px alpha(black, 0.25); }}
    switch.convert-switch-audio:checked {{ background-color: {theme.secondary}; }}
    switch:checked {{ background-color: {theme.accent}; }}

    .location-card {{
        background-color: {theme.surface};
        border: 1px solid {theme.border}; border-radius: 24px;
        box-shadow: 0 1px 3px alpha(black, 0.06); padding: 16px;
    }}
    .location-card-selected {{ border: 2px solid {theme.accent}; padding: 15px; }}
    .location-title {{ font-size: 15px; font-weight: 700; }}
    .location-description {{ color: {theme.dim}; font-size: 13px; font-weight: 500; }}
    checkbutton.location-radio radio {{
        min-width: 22px; min-height: 22px; border-radius: 999px;
        border: 2px solid {theme.dim_soft}; background-color: transparent;
        background-image: none; box-shadow: none; color: {theme.accent};
    }}
    checkbutton.location-radio:checked radio {{ border-color: {theme.accent}; }}
    .folder-name-pill {{ background-color: {violet_tint}; border-radius: 999px; padding: 6px 12px; }}
    .folder-name-pill label {{ color: {theme.text_soft}; font-size: 13px; font-weight: 700; }}
    .folder-name-icon {{ color: {accent_text}; }}

    .theme-card {{
        background-color: {theme.surface};
        border: 1px solid {theme.border}; border-radius: 24px;
        padding: 0; box-shadow: 0 1px 3px alpha(black, 0.06);
    }}
    .theme-card-selected {{ border: 2px solid {theme.accent}; }}
    .theme-card-name {{ font-size: 14px; font-weight: 700; }}
    .theme-card-mode {{ color: {theme.dim}; font-size: 11px; font-weight: 700; }}

    .faq-card {{
        background-color: {theme.surface};
        border: 1px solid {theme.border}; border-radius: 24px;
    }}
    .faq-title {{ font-size: 30px; font-weight: 900; }}
    .faq-question-button {{
        background-color: transparent; color: {theme.text};
        border-radius: 24px; min-height: 56px; padding: 14px 20px;
    }}
    .faq-question-button:hover {{ background-color: {violet_tint}; }}
    .faq-question-label {{ font-size: 15px; font-weight: 800; color: {theme.text}; }}
    .faq-chevron-circle {{ background-color: {violet_tint}; border-radius: 999px; }}
    .faq-chevron-icon {{ color: {accent_text}; }}
    .faq-answer {{ color: {theme.text_soft}; font-size: 14px; padding: 0 20px 20px 20px; }}
    .faq-answer label {{ color: {theme.text_soft}; }}
    .faq-answer-text {{ font-size: 14px; line-height: 1.625; }}
    .format-badge {{ border-radius: 8px; padding: 4px 6px; min-width: 56px; }}
    .format-badge label {{ font-size: 12px; font-weight: 900; }}
    .format-badge-video {{ background-color: {violet_tint}; }}
    .format-badge-video label {{ color: {accent_text}; }}
    .format-badge-audio {{ background-color: {pink_tint}; }}
    .format-badge-audio label {{ color: {secondary_text}; }}
    .feedback-button {{
        background-color: {theme.surface}; color: {theme.text};
        border: 1px solid {theme.border}; border-radius: 999px;
        min-height: 44px; padding: 8px 12px; font-size: 14px; font-weight: 800;
    }}
    .feedback-button:disabled {{ opacity: 0.8; }}
    .soon-pill {{ background-color: {theme.track}; border-radius: 999px; padding: 2px 6px; }}
    .soon-pill label {{ color: {theme.dim}; font-size: 11px; font-weight: 700; }}

    .convert-card {{
        background-color: {pink_tint};
        border: 1px solid {mix_colours(theme.secondary, 22, theme.surface)};
        border-radius: 24px; padding: 16px;
    }}
    .convert-icon-box {{
        background-color: {mix_colours(theme.secondary, 17, theme.surface)};
        color: {secondary_text}; border-radius: 16px;
        min-width: 44px; min-height: 44px;
    }}
    .lossless-banner {{
        background-color: {pink_tint};
        border: 1px solid {mix_colours(theme.secondary, 22, theme.surface)};
        border-radius: 16px; padding: 14px 16px;
    }}
    .lossless-banner label {{ color: {secondary_text}; font-size: 14px; font-weight: 700; }}
    .playlist-list-card {{
        background-color: {theme.surface};
        border: 1px solid {theme.border}; border-radius: 24px;
        box-shadow: 0 1px 3px alpha(black, 0.06); padding: 8px;
    }}
    .imaglin-link {{ background-color: transparent; color: {theme.text}; padding: 0; font-weight: 700; }}
    .imaglin-link label {{ color: {theme.text}; }}
    .imaglin-link:hover label {{ text-decoration: underline; }}
    spinner {{ color: {theme.on_accent}; }}
    """
