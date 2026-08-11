"""
CPIS Design System
------------------
Centralized theme module used across the entire application.

Exports:
  - Color and spacing constants (used by all modules)
  - apply_chart_theme(fig)  — applies the CPIS dark Plotly layout to any figure
  - inject_css()            — returns the global premium dark stylesheet string
  - render_html(html)       — safely renders a multi-line HTML template
"""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st


# =========================
# Brand Colors & Gradients
# =========================

PRIMARY = "#00F2FE"        # Vivid Electric Cyan
SECONDARY = "#4FACFE"      # Royal Sky Blue
ACCENT = "#00E676"         # Energetic Neon Emerald
ACCENT_PURPLE = "#A855F7"  # Deep Amethyst

SUCCESS = "#10B981"        # Emerald Green
WARNING = "#F59E0B"        # Amber Orange
DANGER = "#EF4444"         # Rose Red
INFO = "#3B82F6"           # Sapphire Blue

# =========================
# Background & Glass Surfaces
# =========================

BACKGROUND = "#070B14"     # Deep Space Navy
SURFACE = "#0F172A"        # Slate Surface
CARD = "#131C31"           # Elevated Card Surface
CARD_HOVER = "#1B2744"     # Hovered Card Surface
BORDER = "#1E293B"         # Crisp Border Line
BORDER_ACCENT = "#00F2FE33" # Subtle Cyan Glow Border

# =========================
# Text Colors
# =========================

TEXT_PRIMARY = "#F8FAFC"   # Pure Crisp White
TEXT_SECONDARY = "#94A3B8" # Slate Muted Text
TEXT_MUTED = "#64748B"     # Dim Subtext

# =========================
# Chart Palette
# =========================

PALETTE = [
    PRIMARY,       # #00F2FE
    "#10B981",     # Emerald
    "#F59E0B",     # Amber
    "#EC4899",     # Pink Glow
    SECONDARY,     # #4FACFE
    "#A855F7",     # Violet
    "#06B6D4",     # Cyan
    "#F97316",     # Bright Orange
]

# =========================
# Typography & Geometry
# =========================

FONT_FAMILY = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"

PAGE_TITLE_SIZE = 32
SECTION_TITLE_SIZE = 20
CARD_TITLE_SIZE = 13
METRIC_SIZE = 28
SUBTEXT_SIZE = 12

CARD_RADIUS = "14px"
CARD_PADDING = "20px 24px"
SHADOW = "0 10px 30px -10px rgba(0, 0, 0, 0.5)"
SHADOW_HOVER = "0 14px 40px -10px rgba(0, 242, 254, 0.2)"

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
        gridcolor="#1E293B",
        linecolor="#1E293B",
        tickfont=dict(color=TEXT_SECONDARY, size=11),
        title_font=dict(color=TEXT_SECONDARY, size=12),
        zeroline=False,
    ),
    yaxis=dict(
        gridcolor="#1E293B",
        linecolor="#1E293B",
        tickfont=dict(color=TEXT_SECONDARY, size=11),
        title_font=dict(color=TEXT_SECONDARY, size=12),
        zeroline=False,
    ),
    legend=dict(
        bgcolor="rgba(15, 23, 42, 0.6)",
        font=dict(color=TEXT_SECONDARY, size=11),
        bordercolor=BORDER,
        borderwidth=1,
    ),
    # Radar/polar charts (used by the player/team comparison radar) have
    # their own background rect independent of paper_bgcolor -- without
    # this it renders as opaque white regardless of the rest of the dark
    # theme. Harmless to set unconditionally on non-polar figures.
    polar=dict(
        bgcolor="rgba(0,0,0,0)",
        radialaxis=dict(gridcolor="#1E293B", linecolor="#1E293B", tickfont=dict(color=TEXT_SECONDARY, size=10)),
        angularaxis=dict(gridcolor="#1E293B", linecolor="#1E293B", tickfont=dict(color=TEXT_SECONDARY, size=11)),
    ),
    hoverlabel=dict(
        bgcolor="#0F172A",
        bordercolor=PRIMARY,
        font=dict(family=FONT_FAMILY, color=TEXT_PRIMARY, size=12),
    ),
    colorway=PALETTE,
)


_TITLE_STYLE = dict(
    font=dict(family=FONT_FAMILY, color=TEXT_PRIMARY, size=15),
    x=0.01,
    xanchor="left",
    pad=dict(l=4, t=4),
)


def apply_chart_theme(fig: go.Figure) -> go.Figure:
    """Apply the CPIS dark Plotly theme to any Plotly figure.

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
    f-string) then gets misread as an indented code block. This silently
    rendered several components -- notably hero_banner() and
    metric_card() -- as literal HTML source text instead of a styled
    element, on every page, until caught by an actual rendered
    screenshot (streamlit.testing.v1.AppTest does not catch this: it
    inspects the Python string handed to st.markdown(), not the
    browser-rendered output).

    Stripping blank lines and per-line indentation before rendering
    avoids both failure modes without changing the visual result --
    HTML doesn't care about whitespace between tags.
    """
    cleaned = "\n".join(line.strip() for line in html.strip().splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


# =========================
# Global CSS Stylesheet
# =========================

def inject_css() -> str:
    """Return the CPIS global premium dark stylesheet."""
    return f"""
    <style>
    /* ── Google Font Import ──────────────────────────────── */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');

    /* ── Root Reset ──────────────────────────────────────── */
    html, body, [class*="css"] {{
        font-family: {FONT_FAMILY} !important;
        background-color: {BACKGROUND} !important;
        color: {TEXT_PRIMARY} !important;
    }}

    /* ── Main Content Container ──────────────────────────── */
    .main .block-container {{
        padding: 2rem 2.5rem 4rem 2.5rem !important;
        max-width: 1440px !important;
        background-color: {BACKGROUND} !important;
    }}

    /* ── Element Wrappers ─────────────────────────────────
       Streamlit wraps every st.markdown()/custom-HTML block in its own
       container, which defaults to an opaque white background. Custom
       card/banner components (hero_banner, metric_card, insight_card)
       use a semi-transparent inline background expecting the true dark
       page background behind them; without this, they render washed-out
       near-white instead of the intended subtle dark tint. */
    [data-testid="stMarkdownContainer"],
    [data-testid="element-container"],
    [data-testid="stVerticalBlock"],
    .element-container {{
        background-color: transparent !important;
    }}

    /* ── Sidebar Styling ─────────────────────────────────── */
    [data-testid="stSidebar"] {{
        background: linear-gradient(180deg, #0F172A 0%, #070B14 100%) !important;
        border-right: 1px solid {BORDER} !important;
    }}

    [data-testid="stSidebar"] .block-container {{
        padding: 2rem 1.2rem !important;
    }}

    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] span {{
        color: {TEXT_SECONDARY} !important;
        font-size: 13px !important;
    }}

    /* ── Sidebar Selectbox ───────────────────────────────── */
    [data-testid="stSidebar"] .stSelectbox > div > div {{
        background-color: {CARD} !important;
        border: 1px solid {BORDER} !important;
        color: {TEXT_PRIMARY} !important;
        border-radius: 10px !important;
        transition: all 0.2s ease-in-out;
    }}

    [data-testid="stSidebar"] .stSelectbox > div > div:hover {{
        border-color: {PRIMARY} !important;
        box-shadow: 0 0 12px {BORDER_ACCENT} !important;
    }}

    /* ── Dividers ────────────────────────────────────────── */
    hr {{
        border: none !important;
        border-top: 1px solid {BORDER} !important;
        margin: 1.75rem 0 !important;
    }}

    /* ── Plotly Container Styling ────────────────────────── */
    .js-plotly-plot .plotly {{
        background: {CARD} !important;
        border: 1px solid {BORDER} !important;
        border-radius: 14px !important;
        box-shadow: {SHADOW} !important;
        padding: 10px !important;
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }}

    .js-plotly-plot .plotly:hover {{
        border-color: rgba(0, 242, 254, 0.3) !important;
        box-shadow: {SHADOW_HOVER} !important;
    }}

    /* ── Metric Card Overrides ───────────────────────────── */
    [data-testid="stMetricValue"] {{
        color: {TEXT_PRIMARY} !important;
        font-size: 26px !important;
        font-weight: 800 !important;
        letter-spacing: -0.02em !important;
    }}
    [data-testid="stMetricLabel"] {{
        color: {TEXT_SECONDARY} !important;
        font-size: 12px !important;
        text-transform: uppercase !important;
        letter-spacing: 0.05em !important;
    }}

    /* ── Alerts & Insights ───────────────────────────────── */
    .stAlert {{
        border-radius: 12px !important;
        border: 1px solid {BORDER} !important;
        background: {CARD} !important;
    }}

    /* ── Dataframes ──────────────────────────────────────── */
    [data-testid="stDataFrame"] {{
        border: 1px solid {BORDER} !important;
        border-radius: 12px !important;
        overflow: hidden !important;
        box-shadow: {SHADOW} !important;
    }}

    /* ── Navigation Links & Buttons ──────────────────────── */
    .stButton>button {{
        border-radius: 10px !important;
        background: linear-gradient(135deg, {CARD} 0%, {SURFACE} 100%) !important;
        border: 1px solid {BORDER} !important;
        color: {TEXT_PRIMARY} !important;
        font-weight: 600 !important;
        transition: all 0.2s ease !important;
    }}

    .stButton>button:hover {{
        border-color: {PRIMARY} !important;
        box-shadow: 0 0 16px {BORDER_ACCENT} !important;
        transform: translateY(-2px) !important;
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
        background: #1E293B;
        border-radius: 4px;
    }}
    ::-webkit-scrollbar-thumb:hover {{
        background: {PRIMARY};
    }}
    </style>
    """