"""
CPIS Reusable Plotly Chart Functions
-------------------------------------
Every function:
  - Accepts pandas DataFrames (no Streamlit imports).
  - Returns a Plotly Figure.
  - Applies the CPIS dark theme via apply_chart_theme().
  - Uses only the CPIS colour palette.
"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.visualizations.theme import (
    apply_chart_theme,
    PALETTE,
    PRIMARY,
    SECONDARY,
    ACCENT,
    SUCCESS,
    TEXT_SECONDARY,
    TEXT_MUTED,
    SURFACE,
    BORDER,
)


def matches_per_season_chart(matches: pd.DataFrame) -> go.Figure:
    """Bar chart: number of matches played per IPL season."""

    season_matches = (
        matches.groupby("season")["match_id"]
        .count()
        .reset_index(name="Matches")
    )

    season_matches["season"] = season_matches["season"].astype(int)
    all_seasons = sorted(season_matches["season"].unique())

    fig = px.bar(
        season_matches,
        x="season",
        y="Matches",
        text="Matches",
        color="Matches",
        color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
        title="Season Distribution — Matches Played",
    )

    fig.update_traces(
        texttemplate="%{text}",
        textposition="outside",
        textfont_size=11,
        textfont_color=TEXT_SECONDARY,
        hovertemplate=(
            "<b>Season %{x}</b><br>"
            "Matches: <b>%{y}</b><extra></extra>"
        ),
    )

    fig.update_layout(
        height=380,
        xaxis=dict(
            title="",
            tickmode="array",
            tickvals=all_seasons,
            ticktext=[str(s) for s in all_seasons],
            type="category",
        ),
        yaxis_title="Matches",
        coloraxis_showscale=False,
        bargap=0.25,
    )

    return apply_chart_theme(fig)


def runs_trend_area_chart(
    matches: pd.DataFrame,
    deliveries: pd.DataFrame,
) -> go.Figure:
    """Area chart: total runs per IPL season — the Hero Visualization."""

    season_runs = (
        deliveries.groupby("match_id")["total_runs"]
        .sum()
        .reset_index()
        .merge(matches[["match_id", "season"]], on="match_id", how="left")
    )

    season_runs = (
        season_runs.groupby("season")["total_runs"]
        .sum()
        .reset_index(name="Total Runs")
    )

    season_runs["season"] = season_runs["season"].astype(int)
    all_seasons = sorted(season_runs["season"].unique())

    fig = go.Figure()

    # Filled area with neon electric cyan gradient simulation
    fig.add_trace(
        go.Scatter(
            x=season_runs["season"],
            y=season_runs["Total Runs"],
            mode="lines+markers",
            name="Total Runs",
            line=dict(color=PRIMARY, width=3, shape="spline"),
            marker=dict(size=7, color=PRIMARY, symbol="circle", line=dict(color="#070B14", width=2)),
            fill="tozeroy",
            fillcolor="rgba(0, 242, 254, 0.12)",
            hovertemplate=(
                "<b>Season %{x}</b><br>"
                "Total Runs: <b>%{y:,}</b><extra></extra>"
            ),
        )
    )

    fig.update_layout(
        height=420,
        title="Runs Scored Per Season — IPL 2008–2026",
        xaxis=dict(
            title="",
            tickmode="array",
            tickvals=all_seasons,
            ticktext=[str(s) for s in all_seasons],
            type="linear",
        ),
        yaxis_title="Total Runs Scored",
        showlegend=False,
    )

    return apply_chart_theme(fig)


def team_wins_chart(matches: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart: total IPL wins by team."""

    wins = (
        matches["winner"]
        .value_counts()
        .reset_index()
    )
    wins.columns = ["Team", "Wins"]
    wins = wins.sort_values("Wins", ascending=True)

    n = len(wins)
    colors = [
        f"rgba(0, 242, 254, {0.3 + 0.7 * (i / max(n - 1, 1)):.2f})"
        for i in range(n)
    ]

    fig = go.Figure(
        go.Bar(
            x=wins["Wins"],
            y=wins["Team"],
            orientation="h",
            marker_color=colors,
            text=wins["Wins"],
            textposition="outside",
            textfont=dict(size=11, color=TEXT_SECONDARY),
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Wins: <b>%{x}</b><extra></extra>"
            ),
        )
    )

    fig.update_layout(
        height=480,
        title="All-Time Win Leaderboard",
        xaxis_title="Wins",
        yaxis_title="",
        bargap=0.22,
    )

    return apply_chart_theme(fig)


def toss_decision_chart(matches: pd.DataFrame) -> go.Figure:
    """Donut chart: toss decision distribution (bat vs field)."""

    toss = (
        matches["toss_decision"]
        .value_counts()
        .reset_index()
    )
    toss.columns = ["Decision", "Count"]

    fig = go.Figure(
        go.Pie(
            labels=toss["Decision"],
            values=toss["Count"],
            hole=0.6,
            marker=dict(
                colors=[PRIMARY, SECONDARY],
                line=dict(color=SURFACE, width=2),
            ),
            textinfo="percent+label",
            textfont_size=12,
            hovertemplate=(
                "<b>%{label}</b><br>"
                "Matches: <b>%{value}</b><br>"
                "Share: <b>%{percent}</b><extra></extra>"
            ),
        )
    )

    fig.update_layout(
        height=380,
        title="Toss Decision Tactics",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=-0.15,
            xanchor="center",
            x=0.5,
        ),
    )

    return apply_chart_theme(fig)


def toss_win_correlation_chart(matches: pd.DataFrame) -> go.Figure:
    """Bar chart: how often the toss winner wins the match, by team."""

    df = matches.copy()
    df = df.dropna(subset=["toss_winner", "winner"])
    df["toss_converted"] = (df["toss_winner"] == df["winner"]).astype(int)

    toss_conv = (
        df.groupby("toss_winner")["toss_converted"]
        .agg(["sum", "count"])
        .reset_index()
        .rename(columns={"toss_winner": "Team", "sum": "Wins", "count": "Tosses"})
    )

    toss_conv["Win %"] = (
        toss_conv["Wins"] / toss_conv["Tosses"] * 100
    ).round(1)

    toss_conv = toss_conv[toss_conv["Tosses"] >= 10]
    toss_conv = toss_conv.sort_values("Win %", ascending=False)

    fig = go.Figure(
        go.Bar(
            x=toss_conv["Team"],
            y=toss_conv["Win %"],
            text=toss_conv["Win %"].apply(lambda v: f"{v}%"),
            textposition="outside",
            textfont=dict(size=11, color=TEXT_SECONDARY),
            marker=dict(
                color=toss_conv["Win %"],
                colorscale=[[0, SECONDARY], [1, ACCENT]],
                showscale=False,
            ),
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Toss → Win Conversion: <b>%{y:.1f}%</b><extra></extra>"
            ),
        )
    )

    fig.update_layout(
        height=380,
        title="Toss Win Conversion Rate by Team",
        xaxis_title="",
        yaxis_title="Win % after Winning Toss",
        xaxis_tickangle=-35,
    )

    return apply_chart_theme(fig)