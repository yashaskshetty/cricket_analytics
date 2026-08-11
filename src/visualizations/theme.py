"""
CPIS Design System
------------------
Centralized theme module used across the entire application.

Visual identity: a "broadcast intelligence" language rather than a
generic dark-mode SaaS dashboard -- charcoal/graphite base (not
navy-black), a signature muted gold accent (trophy/stumps, not another
neon cyan), pitch-green for positive/live signals, and indigo for
secondary data. Sora for headlines (technical, geometric), Inter for
body/data density, JetBrains Mono for stat numbers (the "terminal
readout" feel professional broadcast graphics and data products use to
signal precision).

Exports:
  - Color, typography, and spacing tokens (used by all modules)
  - apply_chart_theme(fig)  — applies the CPIS Plotly layout to any figure
  - inject_css()            — returns the global stylesheet string
  - render_html(html)       — safely renders a multi-line HTML template
"""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st


# =========================
# Brand Colors
# =========================
# A deliberate departure from the generic "cyan glowing on navy" look:
# muted gold (premium/trophy/stumps) as the signature interactive color,
# pitch-green for positive/live signals, indigo for secondary data.

PRIMARY = "#E3A62F"        # Signature Gold — primary accent, active states
SECONDARY = "#6C7CE0"      # Floodlight Indigo — secondary data/structure
ACCENT = "#31C77B"         # Pitch Green — positive/live/growth signal
ACCENT_PURPLE = "#B27DE0"  # Plum — tertiary categorical accent

SUCCESS = "#31C77B"        # Pitch Green
WARNING = "#F2994A"        # Ember Orange
DANGER = "#E5484D"         # Signal Red
INFO = "#6C7CE0"           # Floodlight Indigo

# =========================
# Background & Surfaces
# =========================

BACKGROUND = "#0A0A0D"     # Near-black charcoal (not navy-tinted)
SURFACE = "#131317"        # Raised surface
CARD = "#18181D"           # Card surface
CARD_HOVER = "#1F1F26"     # Hovered card surface
BORDER = "#28282F"         # Crisp border line
BORDER_ACCENT = "#E3A62F33"  # Subtle gold-tinted border (hover/focus)

# =========================
# Text Colors
# =========================

TEXT_PRIMARY = "#F4F2EC"   # Warm off-white (not pure white)
TEXT_SECONDARY = "#9C9AA6" # Muted secondary text
TEXT_MUTED = "#65646D"     # Dim subtext

# =========================
# Chart Palette (categorical)
# =========================

PALETTE = [
    PRIMARY,        # Gold
    SECONDARY,      # Indigo
    ACCENT,         # Pitch Green
    DANGER,         # Signal Red
    "#4FC1E9",      # Sky Blue
    ACCENT_PURPLE,  # Plum
    WARNING,        # Ember Orange
    "#F07AA5",      # Rose
]

# =========================
# Typography
# =========================
# Three-tier system: Sora for headlines/identity (geometric, technical),
# Inter for body/dense data (legible at small sizes), JetBrains Mono for
# stat numbers (the "precision instrument" cue used throughout).

FONT_HEADLINE = "'Sora', 'Inter', -apple-system, BlinkMacSystemFont, sans-serif"
FONT_FAMILY = "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
FONT_MONO = "'JetBrains Mono', 'SFMono-Regular', Consolas, monospace"

PAGE_TITLE_SIZE = 32
SECTION_TITLE_SIZE = 18
CARD_TITLE_SIZE = 11
METRIC_SIZE = 30
SUBTEXT_SIZE = 12

CARD_RADIUS = "10px"
CARD_PADDING = "20px 22px"
SHADOW = "0 8px 24px -8px rgba(0, 0, 0, 0.6)"
SHADOW_HOVER = "0 12px 32px -8px rgba(0, 0, 0, 0.7)"

# =========================
# Plotly Chart Theme
# =========================

_PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(
        family=FONT_FAMILY,
        color=TEXT_PRIMARY,
        size=12,
    ),
    margin=dict(l=20, r=20, t=50, b=20),
    xaxis=dict(
        gridcolor=BORDER,
        linecolor=BORDER,
        tickfont=dict(color=TEXT_SECONDARY, size=11),
        title_font=dict(color=TEXT_SECONDARY, size=12),
        zeroline=False,
    ),
    yaxis=dict(
        gridcolor=BORDER,
        linecolor=BORDER,
        tickfont=dict(color=TEXT_SECONDARY, size=11),
        title_font=dict(color=TEXT_SECONDARY, size=12),
        zeroline=False,
    ),
    legend=dict(
        bgcolor="rgba(19, 19, 23, 0.7)",
        font=dict(color=TEXT_SECONDARY, size=11),
        bordercolor=BORDER,
        borderwidth=1,
    ),
    # Radar/polar charts (used by comparison + team-strength radar) have
    # their own background rect independent of paper_bgcolor -- without
    # this it renders as opaque white regardless of the rest of the dark
    # theme. Harmless to set unconditionally on non-polar figures.
    polar=dict(
        bgcolor="rgba(0,0,0,0)",
        radialaxis=dict(gridcolor=BORDER, linecolor=BORDER, tickfont=dict(color=TEXT_SECONDARY, size=10)),
        angularaxis=dict(gridcolor=BORDER, linecolor=BORDER, tickfont=dict(color=TEXT_SECONDARY, size=11)),
    ),
    hoverlabel=dict(
        bgcolor=CARD,
        bordercolor=PRIMARY,
        font=dict(family=FONT_FAMILY, color=TEXT_PRIMARY, size=12),
    ),
    colorway=PALETTE,
)


_TITLE_STYLE = dict(
    font=dict(family=FONT_HEADLINE, color=TEXT_PRIMARY, size=14),
    x=0.0,
    xanchor="left",
    pad=dict(l=0, t=4),
)


def apply_chart_theme(fig: go.Figure) -> go.Figure:
    """Apply the CPIS Plotly theme to any figure.

    Title styling is applied only if the figure already has title text.
    Merging a title dict (even one with no `text`) onto a titleless
    figure creates an empty title object that Plotly's frontend renders
    as the literal string "undefined" -- a real bug found via an actual
    rendered screenshot (nothing at the Python/data layer catches this,
    since the figure object itself is a perfectly valid Plotly figure).
    """
    fig.update_layout(**_PLOTLY_LAYOUT)
    if fig.layout.title and fig.layout.title.text:
        fig.update_layout(title=_TITLE_STYLE)
    return fig


def render_html(html: str) -> None:
    """Render a multi-line HTML template via st.markdown, safely.

    Streamlit's frontend follows CommonMark's raw-HTML-block rules: a
    block-level tag like <div> is treated as raw HTML only until the
    first *blank line*, after which the remaining content is reprocessed
    as Markdown -- and a readably-indented multi-line HTML template (4+
    leading spaces per nested line, the natural way to write one in an
    f-string) then gets misread as an indented code block. Stripping
    blank lines and per-line indentation before rendering avoids that
    without changing the visual result -- HTML doesn't care about
    whitespace between tags.
    """
    cleaned = "\n".join(line.strip() for line in html.strip().splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


# =========================
# Global CSS Stylesheet
# =========================

def inject_css() -> str:
    """Return the CPIS global stylesheet."""
    return f"""
    <style>
    /* ── Font Imports ─────────────────────────────────────── */
    @import url('https://fonts.googleapis.com/css2?family=Sora:wght@400;600;700;800&family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

    /* ── Root Reset ──────────────────────────────────────── */
    html, body, [class*="css"] {{
        font-family: {FONT_FAMILY} !important;
        background-color: {BACKGROUND} !important;
        color: {TEXT_PRIMARY} !important;
    }}

    h1, h2, h3, h4 {{
        font-family: {FONT_HEADLINE} !important;
        letter-spacing: -0.01em;
    }}

    /* ── Main Content Container ──────────────────────────── */
    .main .block-container {{
        padding: 1.75rem 2.5rem 4rem 2.5rem !important;
        max-width: 1480px !important;
        background-color: {BACKGROUND} !important;
    }}

    /* ── Element Wrappers ─────────────────────────────────
       Streamlit wraps every st.markdown()/custom-HTML block in its own
       container, which defaults to an opaque white background. Custom
       card/banner components use an inline dark background expecting
       the true page background behind them; without this, they render
       washed-out near-white instead of the intended dark surface. */
    [data-testid="stMarkdownContainer"],
    [data-testid="element-container"],
    [data-testid="stVerticalBlock"],
    [data-testid="stVerticalBlockBorderWrapper"],
    .element-container {{
        background-color: transparent !important;
    }}

    /* ── Sidebar ──────────────────────────────────────────── */
    [data-testid="stSidebar"] {{
        background: {SURFACE} !important;
        border-right: 1px solid {BORDER} !important;
    }}

    [data-testid="stSidebar"] .block-container {{
        padding: 1.5rem 1.1rem !important;
    }}

    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] span {{
        color: {TEXT_SECONDARY} !important;
        font-size: 13px !important;
    }}

    /* Sidebar page nav: quieter type, gold left-bar on the active page */
    [data-testid="stSidebarNav"] a {{
        border-radius: 6px !important;
        margin: 1px 0 !important;
        border-left: 2px solid transparent !important;
        transition: border-color 0.15s ease, background-color 0.15s ease;
    }}
    [data-testid="stSidebarNav"] a span {{
        font-family: {FONT_FAMILY} !important;
        font-size: 13px !important;
        text-transform: capitalize;
    }}
    [data-testid="stSidebarNav"] a[aria-current="page"] {{
        background: rgba(227, 166, 47, 0.08) !important;
        border-left: 2px solid {PRIMARY} !important;
    }}
    [data-testid="stSidebarNav"] a[aria-current="page"] span {{
        color: {TEXT_PRIMARY} !important;
        font-weight: 600 !important;
    }}

    /* ── Sidebar Inputs ───────────────────────────────────── */
    [data-testid="stSidebar"] .stSelectbox > div > div,
    [data-testid="stSidebar"] .stMultiSelect > div > div {{
        background-color: {CARD} !important;
        border: 1px solid {BORDER} !important;
        color: {TEXT_PRIMARY} !important;
        border-radius: 8px !important;
        transition: border-color 0.15s ease-in-out;
    }}

    [data-testid="stSidebar"] .stSelectbox > div > div:hover,
    [data-testid="stSidebar"] .stMultiSelect > div > div:hover {{
        border-color: {PRIMARY} !important;
    }}

    [data-testid="stSidebar"] [data-baseweb="tag"] {{
        background-color: {PRIMARY} !important;
        color: {BACKGROUND} !important;
    }}

    /* ── Dividers ────────────────────────────────────────── */
    hr {{
        border: none !important;
        border-top: 1px solid {BORDER} !important;
        margin: 1.5rem 0 !important;
    }}

    /* ── Plotly Container Styling ────────────────────────── */
    .js-plotly-plot .plotly {{
        background: {CARD} !important;
        border: 1px solid {BORDER} !important;
        border-radius: {CARD_RADIUS} !important;
        padding: 8px !important;
        transition: border-color 0.15s ease;
    }}

    .js-plotly-plot .plotly:hover {{
        border-color: #38383F !important;
    }}

    /* ── Native Metric Overrides (used sparingly) ────────── */
    [data-testid="stMetricValue"] {{
        color: {TEXT_PRIMARY} !important;
        font-family: {FONT_MONO} !important;
        font-size: 26px !important;
        font-weight: 700 !important;
        letter-spacing: -0.01em !important;
    }}
    [data-testid="stMetricLabel"] {{
        color: {TEXT_SECONDARY} !important;
        font-size: 11px !important;
        text-transform: uppercase !important;
        letter-spacing: 0.06em !important;
    }}

    /* ── Alerts ───────────────────────────────────────────── */
    .stAlert {{
        border-radius: 8px !important;
        border: 1px solid {BORDER} !important;
        background: {CARD} !important;
    }}

    /* ── Dataframes ──────────────────────────────────────── */
    [data-testid="stDataFrame"] {{
        border: 1px solid {BORDER} !important;
        border-radius: {CARD_RADIUS} !important;
        overflow: hidden !important;
    }}

    /* ── Tabs ─────────────────────────────────────────────── */
    .stTabs [data-baseweb="tab-list"] {{
        gap: 4px;
        border-bottom: 1px solid {BORDER} !important;
    }}
    .stTabs [data-baseweb="tab"] {{
        font-family: {FONT_FAMILY} !important;
        font-size: 13px !important;
        font-weight: 600 !important;
        color: {TEXT_SECONDARY} !important;
        letter-spacing: 0.02em;
        padding: 8px 4px !important;
    }}
    .stTabs [aria-selected="true"] {{
        color: {TEXT_PRIMARY} !important;
    }}
    .stTabs [data-baseweb="tab-highlight"] {{
        background-color: {PRIMARY} !important;
        height: 2px !important;
    }}

    /* ── Buttons ─────────────────────────────────────────── */
    .stButton>button, .stDownloadButton>button {{
        border-radius: 8px !important;
        background: {CARD} !important;
        border: 1px solid {BORDER} !important;
        color: {TEXT_PRIMARY} !important;
        font-weight: 600 !important;
        font-size: 13px !important;
        transition: border-color 0.15s ease, color 0.15s ease !important;
    }}

    .stButton>button:hover, .stDownloadButton>button:hover {{
        border-color: {PRIMARY} !important;
        color: {PRIMARY} !important;
    }}

    /* ── Slider ──────────────────────────────────────────── */
    [data-testid="stSlider"] [role="slider"] {{
        background-color: {PRIMARY} !important;
    }}
    [data-baseweb="slider"] > div > div {{
        background: {PRIMARY} !important;
    }}

    /* ── Radio ───────────────────────────────────────────── */
    [data-testid="stRadio"] label {{
        font-size: 13px !important;
    }}

    /* ── Hide Streamlit branding ─────────────────────────── */
    #MainMenu, footer {{
        visibility: hidden !important;
    }}

    /* ── Custom Scrollbar ────────────────────────────────── */
    ::-webkit-scrollbar {{
        width: 8px;
        height: 8px;
    }}
    ::-webkit-scrollbar-track {{
        background: {BACKGROUND};
    }}
    ::-webkit-scrollbar-thumb {{
        background: {BORDER};
        border-radius: 4px;
    }}
    ::-webkit-scrollbar-thumb:hover {{
        background: {TEXT_MUTED};
    }}

    /* ── Utility classes used by cards.py/layouts.py ─────── */
    .cpis-mono {{ font-family: {FONT_MONO} !important; font-variant-numeric: tabular-nums; }}
    .cpis-eyebrow {{
        font-size: 11px; font-weight: 700; letter-spacing: 0.14em;
        text-transform: uppercase; color: {TEXT_MUTED};
    }}
    .cpis-live-dot {{
        display: inline-block; width: 6px; height: 6px; border-radius: 50%;
        background: {ACCENT}; box-shadow: 0 0 0 0 rgba(49,199,123,0.6);
        animation: cpis-pulse 2s infinite;
    }}
    @keyframes cpis-pulse {{
        0% {{ box-shadow: 0 0 0 0 rgba(49,199,123,0.5); }}
        70% {{ box-shadow: 0 0 0 6px rgba(49,199,123,0); }}
        100% {{ box-shadow: 0 0 0 0 rgba(49,199,123,0); }}
    }}
    </style>
    """
