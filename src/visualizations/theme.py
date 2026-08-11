"""
CPIS Design System
------------------
Centralized theme module used across the entire application.

Exports:
  - Color and spacing constants (used by all modules)
  - apply_chart_theme(fig)  — applies the CPIS dark Plotly layout to any figure
  - inject_css()            — returns the global premium dark stylesheet string
"""

from __future__ import annotations

import plotly.graph_objects as go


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
    title=dict(
        font=dict(
            family=FONT_FAMILY,
            color=TEXT_PRIMARY,
            size=15,
        ),
        x=0.01,
        xanchor="left",
        pad=dict(l=4, t=4),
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
    hoverlabel=dict(
        bgcolor="#0F172A",
        bordercolor=PRIMARY,
        font=dict(family=FONT_FAMILY, color=TEXT_PRIMARY, size=12),
    ),
    colorway=PALETTE,
)


def apply_chart_theme(fig: go.Figure) -> go.Figure:
    """Apply the CPIS dark Plotly theme to any Plotly figure."""
    fig.update_layout(**_PLOTLY_LAYOUT)
    return fig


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