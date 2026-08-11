"""Reusable dataframe display, formatting, and CSV-export helpers.

Keeps number formatting (thousands separators, N/A for missing values)
and the "table + download button" pattern consistent across pages instead
of every page re-implementing it.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st


def format_number(value: Any, decimals: int = 0) -> str:
    """Format a number with thousands separators; None/NaN render as 'N/A'.

    Never invent a placeholder number for missing data -- always surface
    "N/A" so the UI can't be mistaken for a real statistic.
    """
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "N/A"
    try:
        return f"{float(value):,.{decimals}f}"
    except (TypeError, ValueError):
        return str(value)


def format_percent(value: Any, decimals: int = 1) -> str:
    """Format a ratio already expressed in percent (0-100); None -> 'N/A'."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "N/A"
    return f"{format_number(value, decimals)}%"


def render_table(
    dataframe: pd.DataFrame,
    *,
    filename: str = "export.csv",
    key: str | None = None,
    use_container_width: bool = True,
    hide_index: bool = True,
) -> None:
    """Render a dataframe with a matching CSV download button beneath it."""
    st.dataframe(
        dataframe,
        use_container_width=use_container_width,
        hide_index=hide_index,
    )
    st.download_button(
        "Download CSV",
        data=dataframe.to_csv(index=not hide_index).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
        key=key,
    )
