"""
====================================================
CPIS — Bowling Analytics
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
    SUCCESS,
    WARNING,
    TEXT_MUTED,
    BORDER,
    SURFACE,
    PALETTE,
)
from src.visualizations.cards import metric_card, hero_banner
from src.visualizations.layouts import section_header, spacer, empty_state, page_footer
from src.visualizations.tables import format_number, format_percent, render_table

PHASE_MIN_BALLS = 36  # ~6 overs -- lower qualification bar for a single-phase leaderboard

st.set_page_config(
    page_title="CPIS | Bowling Analytics", page_icon="🎳",
    layout="wide", initial_sidebar_state="expanded",
)
st.markdown(inject_css(), unsafe_allow_html=True)

datasets = load_data()
matches_raw = datasets["matches"]
deliveries_raw = datasets["deliveries"]

if matches_raw.empty or deliveries_raw.empty:
    st.error("Bowling data is unavailable. Check that the processed datasets exist.")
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
            🎳 Bowling Analytics</p>
            <p style="font-size:10px; color:{TEXT_MUTED}; margin:4px 0 0 0;
            letter-spacing:0.1em; text-transform:uppercase; font-weight:600;">
            League Bowling Intelligence</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    season_list = ["All Seasons"] + sorted(int(s) for s in matches_raw["season"].dropna().unique())
    selected_season = st.selectbox("Season", season_list, key="bowl_season")

    teams_list = ["All Teams"] + sorted(
        set(matches_raw["team1"].dropna()) | set(matches_raw["team2"].dropna())
    )
    selected_team = st.selectbox("Bowling Team", teams_list, key="bowl_team")

    phase_list = ["All Phases", "Powerplay", "Middle Overs", "Death Overs"]
    selected_phase = st.selectbox("Match Phase", phase_list, key="bowl_phase")

    st.markdown(
        f"<p style='font-size:11px; color:{TEXT_MUTED}; text-transform:uppercase; "
        f"letter-spacing:0.1em; font-weight:700; margin:14px 0 8px 0;'>Qualification</p>",
        unsafe_allow_html=True,
    )
    min_overs = st.slider("Min Overs Bowled", min_value=0, max_value=200, value=20, key="bowl_min_overs")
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
    deliveries = deliveries[deliveries["bowling_team"] == selected_team]

if selected_phase != "All Phases" and "phase" in deliveries.columns:
    deliveries = deliveries[deliveries["phase"] == selected_phase]

leaderboard = pa.bowling_leaderboard(deliveries, min_balls=min_overs * 6)

# ──────────────────────────────────────────────────────────────
# Hero + KPI Strip
# ──────────────────────────────────────────────────────────────

hero_banner("Bowling Analytics", "IPL Bowling Intelligence · Ball-by-Ball Ranking Engine", "Bowling")

if leaderboard.empty:
    st.warning(
        f"No bowlers meet the minimum {min_overs} overs threshold under the current filters. "
        "Lower the threshold or widen the filters."
    )
    st.stop()

k1, k2, k3, k4, k5, k6 = st.columns(6)
with k1:
    metric_card("Qualified Bowlers", format_number(len(leaderboard)), icon="👥", subtitle=f"≥ {min_overs} overs")
with k2:
    top = leaderboard.loc[leaderboard["wickets"].idxmax()]
    metric_card("Most Wickets", format_number(top["wickets"]), icon="🎳", subtitle=top["player"])
with k3:
    qualified_econ = leaderboard.dropna(subset=["economy"])
    top = qualified_econ.loc[qualified_econ["economy"].idxmin()]
    metric_card("Best Economy", format_number(top["economy"], 2), icon="🎯", subtitle=top["player"])
with k4:
    qualified_avg = leaderboard.dropna(subset=["bowling_average"])
    if qualified_avg.empty:
        metric_card("Best Average", "N/A", icon="📉", subtitle="No qualifying data")
    else:
        top = qualified_avg.loc[qualified_avg["bowling_average"].idxmin()]
        metric_card("Best Average", format_number(top["bowling_average"], 2), icon="📉", subtitle=top["player"])
with k5:
    top = leaderboard.loc[leaderboard["dot_balls"].idxmax()]
    metric_card("Most Dot Balls", format_number(top["dot_balls"]), icon="🛑", subtitle=top["player"])
with k6:
    qualified_sr = leaderboard.dropna(subset=["bowling_strike_rate"])
    if qualified_sr.empty:
        metric_card("Best Strike Rate", "N/A", icon="⚡", subtitle="No qualifying data")
    else:
        top = qualified_sr.loc[qualified_sr["bowling_strike_rate"].idxmin()]
        metric_card("Best Strike Rate", format_number(top["bowling_strike_rate"], 2), icon="⚡", subtitle=top["player"])

spacer()

# ──────────────────────────────────────────────────────────────
# Top Wicket Takers
# ──────────────────────────────────────────────────────────────

section_header("Top 15 Wicket Takers", f"Min {min_overs} Overs Bowled", "🏆")
top_wkts = leaderboard.nlargest(15, "wickets").sort_values("wickets", ascending=True)
fig = px.bar(
    top_wkts, x="wickets", y="player", orientation="h", color="economy", text="wickets",
    color_continuous_scale=[[0, SUCCESS], [1, WARNING]],
    labels={"player": "", "wickets": "Wickets", "economy": "Economy"},
)
fig.update_traces(textposition="outside")
fig.update_layout(height=450)
st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Efficiency & Impact
# ──────────────────────────────────────────────────────────────

section_header("Efficiency & Impact", "Economy and Bowling Average Rankings", "🎯")
col1, col2 = st.columns(2)

with col1:
    qualified_econ = leaderboard.dropna(subset=["economy"])
    top_econ = qualified_econ.nsmallest(15, "economy").sort_values("economy", ascending=False)
    fig = px.bar(
        top_econ, x="economy", y="player", orientation="h", color="wickets", text="economy",
        color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]], title="Best Economy Rates",
        labels={"player": "", "economy": "Economy"},
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(height=450)
    st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

with col2:
    qualified_avg = leaderboard.dropna(subset=["bowling_average"])
    if qualified_avg.empty:
        empty_state("No bowlers with a defined average under this threshold.")
    else:
        top_avg = qualified_avg.nsmallest(15, "bowling_average").sort_values("bowling_average", ascending=False)
        fig = px.bar(
            top_avg, x="bowling_average", y="player", orientation="h", color="wickets", text="bowling_average",
            color_continuous_scale=[[0, SECONDARY], [1, ACCENT]], title="Best Bowling Averages",
            labels={"player": "", "bowling_average": "Average"},
        )
        fig.update_traces(textposition="outside")
        fig.update_layout(height=450)
        st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Pressure Builders
# ──────────────────────────────────────────────────────────────

section_header("Pressure Builders", "Dot Ball Frequency", "🛑")
qualified_dot = leaderboard.dropna(subset=["dot_ball_pct"])
top_dots = qualified_dot.nlargest(15, "dot_ball_pct").sort_values("dot_ball_pct", ascending=True)
fig = px.bar(
    top_dots, x="dot_ball_pct", y="player", orientation="h", color="wickets", text="dot_ball_pct",
    color_continuous_scale=[[0, SURFACE], [1, PRIMARY]], title="Top Dot Ball Bowlers (%)",
    labels={"player": "", "dot_ball_pct": "Dot Ball %"},
)
fig.update_traces(textposition="outside", texttemplate="%{text}%")
fig.update_layout(height=450)
st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Phase Specialists
# ──────────────────────────────────────────────────────────────

section_header("Phase Specialists", "Best Bowlers by Match Phase", "⚡")
phase_cols = st.columns(3)
for col, phase in zip(phase_cols, pa.PHASE_ORDER):
    with col:
        st.markdown(f"**{phase}**")
        phase_deliveries = deliveries[deliveries["phase"] == phase] if "phase" in deliveries.columns else deliveries.iloc[0:0]
        phase_board = pa.bowling_leaderboard(phase_deliveries, min_balls=PHASE_MIN_BALLS)
        qualified = phase_board.dropna(subset=["economy"])
        if qualified.empty:
            empty_state(f"No qualifying bowlers ({PHASE_MIN_BALLS}+ balls) in {phase}.")
        else:
            best = qualified.loc[qualified["economy"].idxmin()]
            metric_card(
                "Best Economy", format_number(best["economy"], 2),
                icon="🎯", subtitle=f"{best['player']} · {format_number(best['wickets'])} wkts",
            )

spacer()

# ──────────────────────────────────────────────────────────────
# Seasonal Trends
# ──────────────────────────────────────────────────────────────

section_header("Seasonal Trends", "Bowling Performance Over Time", "📈")
if "season" in matches.columns and not deliveries.empty:
    season_map = matches[["match_id", "season"]].drop_duplicates()
    deliv_season = deliveries.merge(season_map, on="match_id", how="inner").dropna(subset=["season"])
    if deliv_season.empty:
        empty_state("Not enough data to compute seasonal trends.")
    else:
        wicket_mask = pa.bowler_wickets_mask(deliv_season)
        deliv_season = deliv_season.assign(
            _wicket=wicket_mask.astype(int),
            _runs_conceded=deliv_season["total_runs"] - deliv_season["byes"] - deliv_season["legbyes"],
        )
        season_agg = deliv_season.groupby("season", as_index=False).agg(
            wickets=("_wicket", "sum"), balls=("is_legal_delivery", "sum"),
            runs_conceded=("_runs_conceded", "sum"),
        )
        season_agg["economy"] = (season_agg["runs_conceded"] * 6 / season_agg["balls"]).round(2)
        season_agg["season"] = season_agg["season"].astype(int)
        season_agg = season_agg.sort_values("season")

        col1, col2 = st.columns(2)
        with col1:
            fig = px.bar(
                season_agg, x="season", y="wickets", text="wickets",
                title="Total Wickets Per Season", color="wickets",
                color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
                labels={"season": "Season", "wickets": "Wickets"},
            )
            fig.update_traces(textposition="outside")
            fig.update_layout(height=400, xaxis=dict(type="category", title=""), coloraxis_showscale=False)
            st.plotly_chart(apply_chart_theme(fig), use_container_width=True)
        with col2:
            fig = px.line(
                season_agg, x="season", y="economy", markers=True,
                title="Average Economy Rate Per Season",
                labels={"season": "Season", "economy": "Economy"},
            )
            fig.update_traces(line_color=ACCENT, marker=dict(size=8))
            fig.update_layout(height=400, xaxis=dict(type="category", title=""))
            st.plotly_chart(apply_chart_theme(fig), use_container_width=True)
else:
    empty_state("Seasonal trend data unavailable.")

spacer()

# ──────────────────────────────────────────────────────────────
# Dismissal Breakdown
# ──────────────────────────────────────────────────────────────

section_header("Dismissal Breakdown", "Types of Wickets Taken", "🎯")
wicket_rows = deliveries[
    (deliveries["is_wicket"] == 1)
    & (~deliveries["dismissal_kind"].astype(str).str.lower().isin(pa.NON_BOWLER_DISMISSALS))
]
if wicket_rows.empty:
    empty_state("No dismissal data available.")
else:
    diss_counts = wicket_rows["dismissal_kind"].value_counts().reset_index()
    diss_counts.columns = ["Dismissal Type", "Count"]
    fig = px.pie(
        diss_counts, names="Dismissal Type", values="Count", hole=0.55,
        color_discrete_sequence=PALETTE, title="Dismissal Types Breakdown",
    )
    fig.update_traces(textinfo="percent+label")
    fig.update_layout(height=450)
    st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Data Table
# ──────────────────────────────────────────────────────────────

section_header("Detailed Bowling Records", "Qualified Bowlers, Sorted by Wickets", "📋")
display_cols = ["player", "matches", "wickets", "overs", "economy", "bowling_average",
                 "bowling_strike_rate", "dot_balls", "dot_ball_pct"]
render_table(
    leaderboard.sort_values("wickets", ascending=False)[display_cols].reset_index(drop=True),
    filename="bowling_leaderboard.csv", key="bowling_table_download",
)

page_footer("CPIS &nbsp;·&nbsp; Bowling Intelligence Suite &nbsp;·&nbsp; Powered by Cricsheet Engine")
