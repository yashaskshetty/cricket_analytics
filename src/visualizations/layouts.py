"""Reusable Streamlit layout building blocks shared across dashboard pages.

Every dashboard page previously duplicated the same section-header HTML
block inline (see TASK.md: "Use helper functions instead of repeated
code"). Centralizing it here means one visual change updates every page.
"""

from __future__ import annotations

import textwrap

import streamlit as st

from src.visualizations.theme import BORDER, TEXT_MUTED


def section_header(title: str, subtitle: str = "", icon: str = "") -> None:
    """Render the standard title/subtitle row used above every chart section."""
    label = f"{icon} {title}".strip()
    st.markdown(
        textwrap.dedent(
            f"""
            <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
                <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">{label}</h3>
                <span style="font-size: 12px; color: {TEXT_MUTED}; font-weight: 500;">{subtitle}</span>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def page_footer(label: str) -> None:
    """Render the standard divider + centered footer caption used on every page."""
    st.markdown(
        f"<div style='height:1px; background:{BORDER}; margin: 32px 0 20px 0;'></div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        f"""
        <p style="text-align:center; font-size:12px; color:{TEXT_MUTED};
        letter-spacing:0.04em; font-weight:500;">{label}</p>
        """,
        unsafe_allow_html=True,
    )


def spacer(height_px: int = 28) -> None:
    """Vertical spacing between page sections."""
    st.markdown(f"<div style='height:{height_px}px;'></div>", unsafe_allow_html=True)


def empty_state(message: str, icon: str = "ℹ️") -> None:
    """Standard message for a chart/table with no data under the current filters."""
    st.info(f"{icon} {message}")
