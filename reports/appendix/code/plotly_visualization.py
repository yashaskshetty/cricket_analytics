import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.visualizations.theme import (
    apply_chart_theme,
    PALETTE,
    PRIMARY,
    SECONDARY,
    SUCCESS,
    TEXT_SECONDARY,
    SURFACE,
)


# ──────────────────────────────────────────────────────────────
# Home Dashboard Charts
# ──────────────────────────────────────────────────────────────

def matches_per_season_chart(matches: pd.DataFrame) -> go.Figure:
    """Bar chart: number of matches played per IPL season."""

    season_matches = (
        matches.groupby("season")["match_id"]
        .count()
        .reset_index(name="Matches")
