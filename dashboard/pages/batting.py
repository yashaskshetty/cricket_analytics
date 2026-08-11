"""
====================================================
CPIS — Batting Analytics
====================================================
Presentation only: every leaderboard on this page is computed by
src/analytics/player_analytics.py (see TASK.md: "Business logic must
never be inside Streamlit pages.").
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import plotly.express as px
import streamlit as st

from utils.data_loader import load_data
from src.analytics import player_analytics as pa
from src.visualizations.theme import (
    inject_css,
    apply_chart_theme,
    PRIMARY,
    SECONDARY,
    ACCENT,
    TEXT_MUTED,
    BORDER,
)
from src.visualizations.cards import metric_card, hero_banner
from src.visualizations.layouts import section_header, spacer, empty_state, page_footer
from src.visualizations.tables import format_number, format_percent, render_table

PHASE_MIN_BALLS = 60  # lower qualification bar for a single-phase leaderboard

st.set_page_config(
    page_title="CPIS | Batting Analytics", page_icon="🏏",
    layout="wide", initial_sidebar_state="expanded",
)
st.markdown(inject_css(), unsafe_allow_html=True)

datasets = load_data()
matches_raw = datasets["matches"]
deliveries_raw = datasets["deliveries"]

if matches_raw.empty or deliveries_raw.empty:
    st.error("Batting data is unavailable. Check that the processed datasets exist.")
    st.stop()

# ──────────────────────────────────────────────────────────────
# Sidebar Filters
# ──────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown(
        f"""
        <div style="text-align:center; padding: 10px 0 20px 0; border-bottom: 1px solid {BORDER}; margin-bottom: 18px;">
            <p style="font-size:20px; font-weight:800; color:#FFFFFF; margin:0;
            background: linear-gradient(90deg, #FFFFFF 0%, {PRIMARY} 100%);
            -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
            🏏 Batting Analytics</p>
            <p style="font-size:10px; color:{TEXT_MUTED}; margin:4px 0 0 0;
            letter-spacing:0.1em; text-transform:uppercase; font-weight:600;">
            League Batting Intelligence</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    season_list = ["All Seasons"] + sorted(int(s) for s in matches_raw["season"].dropna().unique())
    selected_season = st.selectbox("Season", season_list, key="bat_season")

    teams_list = ["All Teams"] + sorted(
        set(matches_raw["team1"].dropna()) | set(matches_raw["team2"].dropna())
    )
    selected_team = st.selectbox("Batting Team", teams_list, key="bat_team")

    phase_list = ["All Phases", "Powerplay", "Middle Overs", "Death Overs"]
    selected_phase = st.selectbox("Match Phase", phase_list, key="bat_phase")

    st.markdown(
        f"<p style='font-size:11px; color:{TEXT_MUTED}; text-transform:uppercase; "
        f"letter-spacing:0.1em; font-weight:700; margin:14px 0 8px 0;'>Qualification</p>",
        unsafe_allow_html=True,
    )
    min_balls = st.slider("Min Balls Faced", min_value=0, max_value=2000, value=200, step=10, key="bat_min_balls")
    st.caption("Small samples produce misleadingly extreme rates -- this threshold keeps rankings meaningful.")

# ──────────────────────────────────────────────────────────────
# Filtering
# ──────────────────────────────────────────────────────────────

matches = matches_raw.copy()
deliveries = deliveries_raw.copy()

if selected_season != "All Seasons":
    matches = matches[matches["season"] == int(selected_season)]
    deliveries = deliveries[deliveries["match_id"].isin(matches["match_id"])]

if selected_team != "All Teams":
    deliveries = deliveries[deliveries["batting_team"] == selected_team]

if selected_phase != "All Phases" and "phase" in deliveries.columns:
    deliveries = deliveries[deliveries["phase"] == selected_phase]

leaderboard = pa.batting_leaderboard(deliveries, min_balls=min_balls)

# ──────────────────────────────────────────────────────────────
# Hero + KPI Strip
# ──────────────────────────────────────────────────────────────

hero_banner("Batting Analytics", "IPL Batting Intelligence · Ball-by-Ball Ranking Engine", "Batting")

if leaderboard.empty:
    st.warning(
        f"No batters meet the minimum {min_balls} balls-faced threshold under the current filters. "
        "Lower the threshold or widen the filters."
    )
    st.stop()

k1, k2, k3, k4, k5, k6 = st.columns(6)
with k1:
    metric_card("Qualified Batters", format_number(len(leaderboard)), icon="🏏", subtitle=f"≥ {min_balls} balls faced")
with k2:
    top = leaderboard.loc[leaderboard["runs"].idxmax()]
    metric_card("Most Runs", format_number(top["runs"]), icon="🏆", subtitle=top["player"])
with k3:
    qualified_avg = leaderboard.dropna(subset=["average"])
    if qualified_avg.empty:
        metric_card("Highest Average", "N/A", icon="📈", subtitle="No qualifying data")
    else:
        top = qualified_avg.loc[qualified_avg["average"].idxmax()]
        metric_card("Highest Average", format_number(top["average"], 2), icon="📈", subtitle=top["player"])
with k4:
    qualified_sr = leaderboard.dropna(subset=["strike_rate"])
    if qualified_sr.empty:
        metric_card("Best Strike Rate", "N/A", icon="⚡", subtitle="No qualifying data")
    else:
        top = qualified_sr.loc[qualified_sr["strike_rate"].idxmax()]
        metric_card("Best Strike Rate", format_number(top["strike_rate"], 2), icon="⚡", subtitle=top["player"])
with k5:
    top = leaderboard.loc[leaderboard["sixes"].idxmax()]
    metric_card("Most Sixes", format_number(top["sixes"]), icon="🎯", subtitle=top["player"])
with k6:
    boundaries = leaderboard["fours"] + leaderboard["sixes"]
    top_idx = boundaries.idxmax()
    metric_card("Most Boundaries", format_number(boundaries[top_idx]), icon="🌟", subtitle=leaderboard.loc[top_idx, "player"])

spacer()

# ──────────────────────────────────────────────────────────────
# Top Run Scorers
# ──────────────────────────────────────────────────────────────

section_header("Top 15 Run Scorers", f"Min {min_balls} Balls Faced", "🏆")
top_runs = leaderboard.nlargest(15, "runs").sort_values("runs", ascending=True)
fig = px.bar(
    top_runs, x="runs", y="player", orientation="h", color="strike_rate", text="runs",
    color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
    labels={"player": "", "runs": "Runs", "strike_rate": "Strike Rate"},
)
fig.update_traces(textposition="outside")
fig.update_layout(height=450)
st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Efficiency & Impact
# ──────────────────────────────────────────────────────────────

section_header("Efficiency & Impact", "Best Batting Averages and Strike Rates", "📈")
col1, col2 = st.columns(2)

with col1:
    qualified_avg = leaderboard.dropna(subset=["average"])
    if qualified_avg.empty:
        empty_state("No batters with a defined average under this threshold.")
    else:
        top_avg = qualified_avg.nlargest(15, "average").sort_values("average", ascending=True)
        fig = px.bar(
            top_avg, x="average", y="player", orientation="h", color="strike_rate", text="average",
            color_continuous_scale="Plasma", title="Highest Batting Average",
            labels={"player": "", "average": "Average"},
        )
        fig.update_traces(textposition="outside")
        fig.update_layout(height=450)
        st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

with col2:
    qualified_sr = leaderboard.dropna(subset=["strike_rate"])
    if qualified_sr.empty:
        empty_state("No batters with a defined strike rate under this threshold.")
    else:
        top_sr = qualified_sr.nlargest(15, "strike_rate").sort_values("strike_rate", ascending=True)
        fig = px.bar(
            top_sr, x="strike_rate", y="player", orientation="h", color="runs", text="strike_rate",
            color_continuous_scale="Magma", title="Best Strike Rates",
            labels={"player": "", "strike_rate": "Strike Rate", "runs": "Runs"},
        )
        fig.update_traces(textposition="outside")
        fig.update_layout(height=450)
        st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Boundary Kings
# ──────────────────────────────────────────────────────────────

section_header("Boundary Kings", "Most Sixes and Fours", "🎯")
col1, col2 = st.columns(2)

with col1:
    top_sixes = leaderboard.nlargest(15, "sixes").sort_values("sixes", ascending=True)
    fig = px.bar(
        top_sixes, x="sixes", y="player", orientation="h", color_discrete_sequence=[ACCENT],
        title="Most Sixes", labels={"player": "", "sixes": "Sixes"},
    )
    fig.update_layout(height=420)
    st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

with col2:
    top_fours = leaderboard.nlargest(15, "fours").sort_values("fours", ascending=True)
    fig = px.bar(
        top_fours, x="fours", y="player", orientation="h", color_discrete_sequence=[PRIMARY],
        title="Most Fours", labels={"player": "", "fours": "Fours"},
    )
    fig.update_layout(height=420)
    st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Phase Specialists
# ──────────────────────────────────────────────────────────────

section_header("Phase Specialists", "Best Batters by Match Phase", "⚡")
phase_cols = st.columns(3)
for col, phase in zip(phase_cols, pa.PHASE_ORDER):
    with col:
        st.markdown(f"**{phase}**")
        phase_deliveries = deliveries[deliveries["phase"] == phase] if "phase" in deliveries.columns else deliveries.iloc[0:0]
        phase_board = pa.batting_leaderboard(phase_deliveries, min_balls=PHASE_MIN_BALLS)
        qualified = phase_board.dropna(subset=["strike_rate"])
        if qualified.empty:
            empty_state(f"No qualifying batters ({PHASE_MIN_BALLS}+ balls) in {phase}.")
        else:
            best = qualified.loc[qualified["strike_rate"].idxmax()]
            metric_card(
                "Best Strike Rate", format_number(best["strike_rate"], 2),
                icon="⚡", subtitle=f"{best['player']} · {format_number(best['runs'])} runs",
            )

spacer()

# ──────────────────────────────────────────────────────────────
# Seasonal Trends
# ──────────────────────────────────────────────────────────────

section_header("Seasonal Trends", "League-wide Batting Evolution", "📅")
if "season" in matches.columns and not deliveries.empty:
    season_map = matches[["match_id", "season"]].drop_duplicates()
    deliv_season = deliveries.merge(season_map, on="match_id", how="inner").dropna(subset=["season"])
    if deliv_season.empty:
        empty_state("Not enough data to compute seasonal trends.")
    else:
        season_agg = deliv_season.groupby("season", as_index=False).agg(
            total_runs=("batter_runs", "sum"), balls=("is_legal_delivery", "sum"),
        )
        season_agg["strike_rate"] = (season_agg["total_runs"] * 100 / season_agg["balls"]).round(2)
        season_agg["season"] = season_agg["season"].astype(int)
        season_agg = season_agg.sort_values("season")

        col1, col2 = st.columns(2)
        with col1:
            fig = px.area(
                season_agg, x="season", y="total_runs", markers=True,
                title="Total Runs per Season", color_discrete_sequence=[PRIMARY],
                labels={"season": "Season", "total_runs": "Runs"},
            )
            fig.update_xaxes(type="category")
            fig.update_layout(height=380)
            st.plotly_chart(apply_chart_theme(fig), use_container_width=True)
        with col2:
            fig = px.line(
                season_agg, x="season", y="strike_rate", markers=True,
                title="League Average Strike Rate", color_discrete_sequence=[ACCENT],
                labels={"season": "Season", "strike_rate": "Strike Rate"},
            )
            fig.update_xaxes(type="category")
            fig.update_layout(height=380)
            st.plotly_chart(apply_chart_theme(fig), use_container_width=True)
else:
    empty_state("Seasonal trend data unavailable.")

spacer()

# ──────────────────────────────────────────────────────────────
# Dot Ball Efficiency
# ──────────────────────────────────────────────────────────────

section_header("Dot Ball Efficiency", "Lowest Dot Ball % Among Qualified Batters", "🛑")
qualified_dot = leaderboard.dropna(subset=["dot_ball_pct"])
if qualified_dot.empty:
    empty_state("No qualifying dot-ball data.")
else:
    top_dot = qualified_dot.nsmallest(15, "dot_ball_pct").sort_values("dot_ball_pct", ascending=False)
    fig = px.bar(
        top_dot, x="dot_ball_pct", y="player", orientation="h", color="strike_rate", text="dot_ball_pct",
        color_continuous_scale="Teal", title=f"Lowest Dot Ball % (Min {min_balls} Balls Faced)",
        labels={"player": "", "dot_ball_pct": "Dot Ball %"},
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(height=450)
    st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Data Table
# ──────────────────────────────────────────────────────────────

section_header("Detailed Batting Records", "Qualified Batters, Sorted by Runs", "📋")
display_cols = ["player", "matches", "runs", "balls", "average", "strike_rate",
                 "fours", "sixes", "boundary_pct", "dot_ball_pct"]
render_table(
    leaderboard.sort_values("runs", ascending=False)[display_cols].reset_index(drop=True),
    filename="batting_leaderboard.csv", key="batting_table_download",
)

page_footer("CPIS &nbsp;·&nbsp; Batting Intelligence Suite &nbsp;·&nbsp; Powered by Cricsheet Engine")
