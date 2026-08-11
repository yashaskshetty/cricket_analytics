"""
CPIS Reusable UI Components
----------------------------
Exports:
  - hero_banner(...)         Page identity header (eyebrow + headline + live badge).
  - metric_card(...)         Stat card with mono-font numeric emphasis.
  - insight_card(...)        Structured callout for data-derived statements.
  - nav_card(...)            Interactive module navigation tile.
  - badge(...)                Small pill label (LIVE, MODEL-GENERATED, role tags...).
  - percentile_bar(...)      Where a player's stat ranks against qualified peers.
  - comparison_row(...)      One metric of a head-to-head comparison, visual not tabular.
  - sparkline_svg(...)       Minimal inline SVG trend line (no chart-library overhead).
"""

from __future__ import annotations

import streamlit as st

from src.visualizations.theme import (
    render_html,
    PRIMARY,
    SECONDARY,
    BACKGROUND,
    CARD,
    SURFACE,
    BORDER,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    TEXT_MUTED,
    SUCCESS,
    WARNING,
    DANGER,
    CARD_RADIUS,
    FONT_FAMILY,
    FONT_HEADLINE,
    FONT_MONO,
)


def hero_banner(
    title: str = "Cricket Performance Intelligence System",
    subtitle: str = "IPL Advanced Match Intelligence & Performance Analytics Platform",
    tag: str = "2008 – 2026",
    eyebrow: str = "",
) -> None:
    """Render the page-identity header: eyebrow label, headline, subtitle, live badge."""
    eyebrow_html = (
        f'<p class="cpis-eyebrow" style="margin:0 0 8px 0;">{eyebrow}</p>' if eyebrow else ""
    )
    html = f"""
<div style="
    position: relative;
    background: linear-gradient(160deg, {CARD} 0%, {SURFACE} 100%);
    border: 1px solid {BORDER};
    border-top: 2px solid {PRIMARY};
    border-radius: {CARD_RADIUS};
    padding: 26px 30px;
    margin-bottom: 22px;
    font-family: {FONT_FAMILY};
">
    <div style="display: flex; align-items: flex-end; justify-content: space-between; flex-wrap: wrap; gap: 14px;">
        <div>
            {eyebrow_html}
            <h1 style="
                margin: 0;
                font-family: {FONT_HEADLINE};
                font-size: 27px;
                font-weight: 700;
                color: {TEXT_PRIMARY};
                letter-spacing: -0.01em;
            ">{title}</h1>
            <p style="
                margin: 6px 0 0;
                font-size: 13.5px;
                color: {TEXT_SECONDARY};
                font-weight: 400;
            ">{subtitle}</p>
        </div>
        <div style="
            display: flex; align-items: center; gap: 8px;
            background: {SURFACE};
            border: 1px solid {BORDER};
            padding: 6px 14px;
            border-radius: 20px;
            white-space: nowrap;
        ">
            <span class="cpis-live-dot"></span>
            <span style="
                font-family: {FONT_MONO};
                font-size: 11px;
                font-weight: 600;
                letter-spacing: 0.04em;
                color: {TEXT_SECONDARY};
            ">{tag}</span>
        </div>
    </div>
</div>
"""
    render_html(html)


def metric_card(
    title: str,
    value: str | int | float,
    icon: str = "",
    subtitle: str = "",
    delta: str | None = None,
    delta_positive: bool = True,
    accent: str | None = None,
) -> None:
    """Render a stat card: uppercase label, mono-font value, optional trend delta.

    `accent` (a hex color) draws a 2px left rule -- use sparingly, only
    when the specific number carries semantic meaning (e.g. a role
    color), not as decoration on every card.
    """
    delta_color = SUCCESS if delta_positive else DANGER
    delta_arrow = "▲" if delta_positive else "▼"
    delta_html = (
        f"<p style='margin:8px 0 0; font-size:11px; color:{delta_color}; "
        f"font-family:{FONT_MONO}; font-weight:600;'>{delta_arrow} {delta}</p>"
        if delta
        else ""
    )
    icon_html = f"<span style='font-size: 13px; opacity:0.85;'>{icon}</span>&nbsp;" if icon else ""
    left_rule = f"border-left: 2px solid {accent};" if accent else f"border-left: 1px solid {BORDER};"

    html = f"""
<div style="
    background: {CARD};
    border: 1px solid {BORDER};
    {left_rule}
    border-radius: {CARD_RADIUS};
    padding: 18px 20px;
    font-family: {FONT_FAMILY};
">
    <p style="
        margin: 0 0 10px 0;
        font-size: 10.5px;
        font-weight: 700;
        color: {TEXT_SECONDARY};
        text-transform: uppercase;
        letter-spacing: 0.09em;
        display: flex;
        align-items: center;
    ">{icon_html}{title}</p>

    <p style="
        margin: 0;
        font-family: {FONT_MONO};
        font-size: 27px;
        font-weight: 700;
        color: {TEXT_PRIMARY};
        line-height: 1.1;
        letter-spacing: -0.01em;
    ">{value}</p>

    <p style="
        margin: 7px 0 0;
        font-size: 11px;
        color: {TEXT_MUTED};
        font-weight: 500;
    ">{subtitle}</p>
    {delta_html}
</div>
"""
    render_html(html)


def insight_card(
    title: str,
    body: str,
    icon: str = "◆",
    variant: str = "info",
) -> None:
    """Render a structured callout for a data-derived statement."""
    _border_colors = {"info": SECONDARY, "success": SUCCESS, "warning": WARNING, "danger": DANGER}
    # Opaque dark-tinted colors, not a transparent overlay: Streamlit
    # wraps custom HTML in its own element container, which isn't
    # guaranteed to have the page's dark background directly behind it,
    # so a low-alpha rgba() here can render washed-out near-white
    # instead of the intended subtle tint (found via an actual rendered
    # screenshot -- this doesn't show up in any Python-level check).
    _bg_colors = {"info": "#181B2A", "success": "#122A20", "warning": "#2B2210", "danger": "#2A1620"}

    accent = _border_colors.get(variant, SECONDARY)
    bg = _bg_colors.get(variant, "#181B2A")

    html = f"""
<div style="
    background: {bg};
    border: 1px solid {BORDER};
    border-left: 3px solid {accent};
    border-radius: {CARD_RADIUS};
    padding: 16px 20px;
    margin: 6px 0;
    font-family: {FONT_FAMILY};
">
    <p style="
        margin: 0 0 5px 0;
        font-size: 13px;
        font-weight: 700;
        color: {TEXT_PRIMARY};
        display: flex;
        align-items: center;
        gap: 8px;
    "><span style="color:{accent};">{icon}</span> <span>{title}</span></p>
    <p style="
        margin: 0;
        font-size: 12.5px;
        color: {TEXT_SECONDARY};
        line-height: 1.6;
    ">{body}</p>
</div>
"""
    render_html(html)


def nav_card(icon: str, title: str, desc: str) -> None:
    """Render an interactive platform navigation tile."""
    html = f"""
<div style="
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: {CARD_RADIUS};
    padding: 18px 18px;
    margin-bottom: 12px;
    font-family: {FONT_FAMILY};
">
    <p style="margin: 0 0 10px 0; font-size: 20px; line-height: 1;">{icon}</p>
    <p style="
        margin: 0 0 4px 0;
        font-size: 13.5px;
        font-weight: 700;
        color: {TEXT_PRIMARY};
    ">{title}</p>
    <p style="
        margin: 0;
        font-size: 11.5px;
        color: {TEXT_SECONDARY};
        line-height: 1.5;
    ">{desc}</p>
</div>
"""
    render_html(html)


def badge(text: str, variant: str = "neutral") -> str:
    """Return (not render) a small pill-label HTML snippet, for embedding inline
    inside other components (e.g. next to a headline or table cell)."""
    colors = {
        "neutral": (TEXT_SECONDARY, BORDER, "transparent"),
        "gold": (PRIMARY, PRIMARY + "55", "#241C0C"),
        "green": (SUCCESS, SUCCESS + "55", "#0F2419"),
        "indigo": (SECONDARY, SECONDARY + "55", "#181B2E"),
        "danger": (DANGER, DANGER + "55", "#2A1620"),
        "model": (SECONDARY, SECONDARY + "55", "#181B2E"),
    }
    fg, border, bg = colors.get(variant, colors["neutral"])
    return (
        f'<span style="display:inline-block; font-family:{FONT_MONO}; font-size:10px; '
        f'font-weight:600; letter-spacing:0.06em; text-transform:uppercase; color:{fg}; '
        f'background:{bg}; border:1px solid {border}; padding:2px 8px; border-radius:10px;">'
        f'{text}</span>'
    )


def percentile_bar(label: str, percentile: float, value_label: str = "") -> None:
    """Render one row of a percentile-rank strip: a labeled track with a
    marker at the player's percentile among qualified peers (0-100).

    Color zone communicates strength at a glance: top quartile pitch-
    green, bottom quartile signal-red, middle gold -- without needing a
    legend.
    """
    pct = max(0.0, min(100.0, percentile))
    if pct >= 75:
        color = SUCCESS
    elif pct <= 25:
        color = DANGER
    else:
        color = PRIMARY

    html = f"""
<div style="margin-bottom: 14px; font-family: {FONT_FAMILY};">
    <div style="display:flex; justify-content:space-between; margin-bottom:5px;">
        <span style="font-size:12px; color:{TEXT_SECONDARY}; font-weight:600;">{label}</span>
        <span style="font-family:{FONT_MONO}; font-size:12px; color:{TEXT_PRIMARY}; font-weight:600;">{value_label}</span>
    </div>
    <div style="position:relative; height:6px; background:{SURFACE}; border-radius:3px; border:1px solid {BORDER};">
        <div style="position:absolute; left:0; top:0; height:100%; width:{pct:.1f}%; background:{color}; border-radius:3px; opacity:0.35;"></div>
        <div style="position:absolute; left:{pct:.1f}%; top:50%; width:10px; height:10px; margin-left:-5px; margin-top:-5px; background:{color}; border-radius:50%; border:2px solid {BACKGROUND};"></div>
    </div>
</div>
"""
    render_html(html)


def comparison_row(
    label: str,
    value_a: float | None,
    value_b: float | None,
    display_a: str,
    display_b: str,
    higher_is_better: bool = True,
    color_a: str = PRIMARY,
    color_b: str = SECONDARY,
) -> None:
    """Render one metric of a two-way comparison as a split bar, the
    leading side highlighted -- readable in seconds, unlike a table row.
    """
    a = value_a if value_a is not None else 0
    b = value_b if value_b is not None else 0
    total = abs(a) + abs(b)
    share_a = (abs(a) / total * 100) if total > 0 else 50.0

    if value_a is None or value_b is None:
        leader = None
    elif a == b:
        leader = None
    elif higher_is_better:
        leader = "a" if a > b else "b"
    else:
        leader = "a" if a < b else "b"

    weight_a = "700" if leader == "a" else "500"
    weight_b = "700" if leader == "b" else "500"
    op_a = "1" if leader != "b" else "0.55"
    op_b = "1" if leader != "a" else "0.55"

    html = f"""
<div style="margin-bottom: 13px; font-family: {FONT_FAMILY};">
    <div style="display:flex; justify-content:space-between; margin-bottom:4px;">
        <span style="font-family:{FONT_MONO}; font-size:13px; font-weight:{weight_a}; color:{TEXT_PRIMARY}; opacity:{op_a};">{display_a}</span>
        <span style="font-size:11px; color:{TEXT_MUTED}; text-transform:uppercase; letter-spacing:0.06em; align-self:center;">{label}</span>
        <span style="font-family:{FONT_MONO}; font-size:13px; font-weight:{weight_b}; color:{TEXT_PRIMARY}; opacity:{op_b};">{display_b}</span>
    </div>
    <div style="display:flex; height:5px; border-radius:3px; overflow:hidden; background:{SURFACE};">
        <div style="width:{share_a:.1f}%; background:{color_a}; opacity:{op_a};"></div>
        <div style="width:{100 - share_a:.1f}%; background:{color_b}; opacity:{op_b};"></div>
    </div>
</div>
"""
    render_html(html)


def stat_strip(items: list[dict]) -> None:
    """Render a single continuous data-readout strip (value/label pairs
    separated by hairline dividers) instead of N separate bordered
    metric cards -- used where several numbers belong to one glance
    (e.g. the dataset footprint under the home hero), so they read as
    one instrument rather than a KPI-card grid.

    Each item: {"label": str, "value": str}.
    """
    cells = []
    for i, item in enumerate(items):
        border = f"border-left: 1px solid {BORDER};" if i > 0 else ""
        cells.append(
            f"""
            <div style="flex:1; min-width:110px; padding: 4px 22px; {border}">
                <p style="margin:0; font-family:{FONT_MONO}; font-size:22px; font-weight:700;
                   color:{TEXT_PRIMARY}; letter-spacing:-0.01em; line-height:1.1;">{item['value']}</p>
                <p style="margin:6px 0 0; font-size:10.5px; color:{TEXT_MUTED}; font-weight:600;
                   text-transform:uppercase; letter-spacing:0.08em;">{item['label']}</p>
            </div>
            """
        )
    html = f"""
<div style="
    display:flex; flex-wrap:wrap; align-items:stretch;
    background:{CARD}; border:1px solid {BORDER}; border-radius:{CARD_RADIUS};
    padding: 14px 4px; margin-bottom: 22px; font-family:{FONT_FAMILY};
">
    {''.join(cells)}
</div>
"""
    render_html(html)


def sparkline_svg(values: list[float], color: str = PRIMARY, width: int = 90, height: int = 26) -> str:
    """Return an inline SVG polyline sparkline (no chart-library overhead,
    used for compact recent-form indicators inside cards/tables)."""
    clean = [v for v in values if v is not None]
    if len(clean) < 2:
        return ""
    lo, hi = min(clean), max(clean)
    span = (hi - lo) or 1.0
    n = len(clean)
    pad = 2
    points = []
    for i, v in enumerate(clean):
        x = pad + (i / (n - 1)) * (width - 2 * pad)
        y = height - pad - ((v - lo) / span) * (height - 2 * pad)
        points.append(f"{x:.1f},{y:.1f}")
    path = " ".join(points)
    last_x, last_y = points[-1].split(",")
    return (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'style="display:block;">'
        f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="1.6" '
        f'stroke-linecap="round" stroke-linejoin="round" />'
        f'<circle cx="{last_x}" cy="{last_y}" r="2.2" fill="{color}" />'
        f'</svg>'
    )
