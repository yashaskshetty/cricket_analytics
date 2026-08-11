"""
CPIS Reusable UI Components — Cards
-------------------------------------
Exports:
  - metric_card(title, value, icon, subtitle, delta, delta_positive)
      Elevated dark KPI card with gradient top accent line and hover effects.
  - hero_banner(title, subtitle, tag)
      Commercial flagship hero header section.
  - insight_card(title, body, icon, variant)
      Structured callout card with glass background.
  - nav_card(icon, title, desc)
      Interactive component card for platform navigation.
"""

from __future__ import annotations

import streamlit as st

from src.visualizations.theme import (
    render_html,
    PRIMARY,
    SECONDARY,
    ACCENT,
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
    SHADOW,
    FONT_FAMILY,
)


def hero_banner(
    title: str = "Cricket Performance Intelligence System",
    subtitle: str = "IPL Advanced Match Intelligence & Performance Analytics Platform",
    tag: str = "2008 – 2026",
) -> None:
    """Render a flagship hero banner with subtle gradient glow."""
    html = f"""
<div style="
    position: relative;
    background: linear-gradient(135deg, rgba(15, 23, 42, 0.9) 0%, rgba(19, 28, 49, 0.95) 100%);
    border: 1px solid rgba(0, 242, 254, 0.2);
    border-radius: {CARD_RADIUS};
    padding: 28px 32px;
    margin-bottom: 24px;
    box-shadow: {SHADOW};
    overflow: hidden;
    font-family: {FONT_FAMILY};
">
    <div style="
        position: absolute;
        top: -50px;
        right: -50px;
        width: 250px;
        height: 250px;
        background: radial-gradient(circle, rgba(0, 242, 254, 0.12) 0%, rgba(0,0,0,0) 70%);
        pointer-events: none;
    "></div>

    <div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px;">
        <div>
            <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 6px;">
                <span style="font-size: 24px;">🏏</span>
                <h1 style="
                    margin: 0;
                    font-size: 28px;
                    font-weight: 800;
                    color: {TEXT_PRIMARY};
                    letter-spacing: -0.02em;
                    background: linear-gradient(90deg, #FFFFFF 0%, {PRIMARY} 100%);
                    -webkit-background-clip: text;
                    -webkit-text-fill-color: transparent;
                ">{title}</h1>
            </div>
            <p style="
                margin: 0;
                font-size: 14px;
                color: {TEXT_SECONDARY};
                font-weight: 400;
            ">{subtitle}</p>
        </div>
        <div>
            <span style="
                background: rgba(0, 242, 254, 0.1);
                border: 1px solid rgba(0, 242, 254, 0.3);
                color: {PRIMARY};
                padding: 6px 16px;
                border-radius: 30px;
                font-size: 12px;
                font-weight: 700;
                letter-spacing: 0.05em;
                text-transform: uppercase;
                box-shadow: 0 0 12px rgba(0, 242, 254, 0.15);
            ">LIVE DATA &nbsp;·&nbsp; {tag}</span>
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
) -> None:
    """Render an upgraded elevated dark KPI metric card."""
    delta_color = SUCCESS if delta_positive else DANGER
    delta_html = (
        f"<p style='margin:6px 0 0; font-size:11px; color:{delta_color}; "
        f"font-weight:600;'>{delta}</p>"
        if delta
        else ""
    )

    icon_html = f"<span style='font-size: 14px;'>{icon}</span>&nbsp;" if icon else ""

    html = f"""
<div style="
    position: relative;
    background: linear-gradient(180deg, {CARD} 0%, rgba(15, 23, 42, 0.8) 100%);
    border: 1px solid {BORDER};
    border-radius: {CARD_RADIUS};
    padding: 20px 22px 18px 22px;
    box-shadow: {SHADOW};
    font-family: {FONT_FAMILY};
    overflow: hidden;
    transition: all 0.2s ease-in-out;
">
    <div style="
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 3px;
        background: linear-gradient(90deg, {PRIMARY} 0%, {SECONDARY} 100%);
    "></div>

    <p style="
        margin: 0 0 8px 0;
        font-size: 11px;
        font-weight: 700;
        color: {TEXT_SECONDARY};
        text-transform: uppercase;
        letter-spacing: 0.08em;
        display: flex;
        align-items: center;
    ">{icon_html}{title}</p>

    <p style="
        margin: 0;
        font-size: 28px;
        font-weight: 800;
        color: {TEXT_PRIMARY};
        line-height: 1.1;
        letter-spacing: -0.02em;
    ">{value}</p>

    <p style="
        margin: 6px 0 0;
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
    icon: str = "💡",
    variant: str = "info",
) -> None:
    """Render a structured insight callout card."""
    _border_colors = {
        "info": PRIMARY,
        "success": SUCCESS,
        "warning": WARNING,
        "danger": DANGER,
    }
    # Opaque dark-tinted colors, not a transparent overlay: Streamlit
    # wraps custom HTML in its own element container, which isn't
    # guaranteed to have the page's dark background directly behind it,
    # so a low-alpha rgba() here can render washed-out near-white
    # instead of the intended subtle tint (found via an actual rendered
    # screenshot -- this doesn't show up in any Python-level check).
    _bg_colors = {
        "info": "#12233A",
        "success": "#102A22",
        "warning": "#2B2410",
        "danger": "#2A1620",
    }

    accent = _border_colors.get(variant, PRIMARY)
    bg = _bg_colors.get(variant, "#12233A")

    html = f"""
<div style="
    background: {bg};
    border: 1px solid {BORDER};
    border-left: 4px solid {accent};
    border-radius: {CARD_RADIUS};
    padding: 18px 22px;
    margin: 8px 0;
    box-shadow: {SHADOW};
    font-family: {FONT_FAMILY};
">
    <p style="
        margin: 0 0 6px 0;
        font-size: 14px;
        font-weight: 700;
        color: {TEXT_PRIMARY};
        display: flex;
        align-items: center;
        gap: 8px;
    "><span>{icon}</span> <span>{title}</span></p>
    <p style="
        margin: 0;
        font-size: 13px;
        color: {TEXT_SECONDARY};
        line-height: 1.6;
    ">{body}</p>
</div>
"""
    render_html(html)


def nav_card(
    icon: str,
    title: str,
    desc: str,
) -> None:
    """Render an interactive platform navigation tile."""
    html = f"""
<div style="
    background: linear-gradient(180deg, {CARD} 0%, rgba(15, 23, 42, 0.6) 100%);
    border: 1px solid {BORDER};
    border-radius: {CARD_RADIUS};
    padding: 20px 18px;
    margin-bottom: 14px;
    box-shadow: {SHADOW};
    transition: all 0.2s ease-in-out;
    font-family: {FONT_FAMILY};
">
    <p style="margin: 0 0 8px 0; font-size: 24px; line-height: 1;">{icon}</p>
    <p style="
        margin: 0 0 4px 0;
        font-size: 14px;
        font-weight: 700;
        color: {TEXT_PRIMARY};
    ">{title}</p>
    <p style="
        margin: 0;
        font-size: 11px;
        color: {TEXT_SECONDARY};
        line-height: 1.4;
    ">{desc}</p>
</div>
"""
    render_html(html)