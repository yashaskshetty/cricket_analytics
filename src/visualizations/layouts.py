"""Reusable Streamlit layout building blocks shared across dashboard pages.

Centralizing these means one visual change updates every page (see
TASK.md: "Use helper functions instead of repeated code") -- previously
every page also duplicated its own sidebar masthead HTML block inline;
sidebar_masthead() replaces that duplication too.
"""

from __future__ import annotations

import streamlit as st

from src.visualizations.theme import (
    BORDER,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    PRIMARY,
    FONT_HEADLINE,
    FONT_FAMILY,
    render_html,
)


def section_header(title: str, subtitle: str = "", icon: str = "") -> None:
    """Render the standard title/subtitle row used above every chart section."""
    label = f"{icon}&ensp;{title}".strip() if icon else title
    render_html(
        f"""
        <div style="display: flex; align-items: baseline; justify-content: space-between; margin: 6px 0 14px 0;">
            <h3 style="margin: 0; font-family: {FONT_HEADLINE}; font-size: 16px; font-weight: 700; color: {TEXT_PRIMARY};">{label}</h3>
            <span style="font-size: 11.5px; color: {TEXT_MUTED}; font-weight: 500;">{subtitle}</span>
        </div>
        """
    )


def sidebar_masthead(module_label: str) -> None:
    """Render the CPIS wordmark + current-module label at the top of every
    page's sidebar, replacing the near-identical HTML block each page
    used to write out inline.
    """
    render_html(
        f"""
        <div style="text-align:left; padding: 4px 2px 16px 2px; border-bottom: 1px solid {BORDER}; margin-bottom: 16px;">
            <p style="
                font-family: {FONT_HEADLINE};
                font-size: 17px; font-weight: 700; color: {TEXT_PRIMARY};
                margin: 0; letter-spacing: -0.01em;
            ">CPIS<span style="color:{PRIMARY};">.</span></p>
            <p style="
                font-size: 9.5px; color: {TEXT_MUTED}; margin: 3px 0 0 0;
                letter-spacing: 0.12em; text-transform: uppercase; font-weight: 600;
            ">{module_label}</p>
        </div>
        """
    )


def page_footer(label: str) -> None:
    """Render the standard divider + centered footer caption used on every page."""
    render_html(f"<div style='height:1px; background:{BORDER}; margin: 30px 0 18px 0;'></div>")
    render_html(
        f"""
        <p style="text-align:center; font-size:11.5px; color:{TEXT_MUTED};
        font-family:{FONT_FAMILY}; letter-spacing:0.03em; font-weight:500;">{label}</p>
        """
    )


def spacer(height_px: int = 26) -> None:
    """Vertical spacing between page sections."""
    render_html(f"<div style='height:{height_px}px;'></div>")


def empty_state(message: str, icon: str = "ⓘ") -> None:
    """Standard message for a chart/table with no data under the current filters."""
    st.info(f"{icon}  {message}")
