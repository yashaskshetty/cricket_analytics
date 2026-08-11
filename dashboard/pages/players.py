import sys
import textwrap
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils.data_loader import load_data
from src.visualizations.theme import (
    inject_css,
    apply_chart_theme,
    PRIMARY,
    SECONDARY,
    ACCENT,
    SUCCESS,
    WARNING,
    DANGER,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    TEXT_MUTED,
    BORDER,
    CARD,
    SURFACE,
    PALETTE,
)
from src.visualizations.cards import metric_card, insight_card, hero_banner

# ──────────────────────────────────────────────────────────────
# Page Setup
# ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="CPIS | Player Analytics",
    page_icon="👤",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(inject_css(), unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Data Ingestion
# ──────────────────────────────────────────────────────────────

datasets = load_data()
matches_raw = datasets["matches"]
deliveries_raw = datasets["deliveries"]

# ──────────────────────────────────────────────────────────────
# Sidebar Filters — Multi-dimensional Slicing
# ──────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown(
        textwrap.dedent(
            f"""
            <div style="text-align:center; padding: 10px 0 20px 0; border-bottom: 1px solid {BORDER}; margin-bottom: 18px;">
                <p style="
                    font-size: 20px;
                    font-weight: 800;
                    color: #FFFFFF;
                    margin: 0;
                    background: linear-gradient(90deg, #FFFFFF 0%, {PRIMARY} 100%);
                    -webkit-background-clip: text;
                    -webkit-text-fill-color: transparent;
                ">👤 Player Analytics</p>
                <p style="
                    font-size: 10px;
                    color: {TEXT_MUTED};
                    margin: 4px 0 0 0;
                    letter-spacing: 0.1em;
                    text-transform: uppercase;
                    font-weight: 600;
                ">Player Intelligence Suite</p>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    # 1. Primary Player Select
    all_batters = set(deliveries_raw["batter"].dropna().unique())
    all_bowlers = set(deliveries_raw["bowler"].dropna().unique())
    all_players = sorted(list(all_batters.union(all_bowlers)))

    default_idx = all_players.index("V Kohli") if "V Kohli" in all_players else 0

    selected_player = st.selectbox(
        "Select Player",
        all_players,
        index=default_idx,
        key="player_select",
    )

    st.markdown(
        f"<p style='font-size:11px; color:{TEXT_MUTED}; "
        f"text-transform:uppercase; letter-spacing:0.1em; font-weight:700; "
        f"margin:14px 0 8px 0;'>Performance Filters</p>",
        unsafe_allow_html=True,
    )

    # 2. Season Filter
    raw_seasons = matches_raw["season"].dropna().unique()
    season_list = ["All Seasons"] + sorted([int(s) for s in raw_seasons])
    selected_season = st.selectbox("Season", season_list, key="player_season")

    # 3. Team / Opponent Filters
    teams_list = ["All Teams"] + sorted(
        list(set(matches_raw["team1"].dropna()).union(set(matches_raw["team2"].dropna())))
    )
    selected_team = st.selectbox("Player Team", teams_list, key="player_team")
    selected_opponent = st.selectbox("Vs Opponent", teams_list, key="player_opponent")

    # 4. Venue Filter
    venues_list = ["All Venues"] + sorted(list(matches_raw["venue"].dropna().unique()))
    selected_venue = st.selectbox("Venue", venues_list, key="player_venue")

    # 5. Match Phase Filter
    phase_list = ["All Phases", "Powerplay", "Middle Overs", "Death Overs"]
    selected_phase = st.selectbox("Match Phase", phase_list, key="player_phase")

# ──────────────────────────────────────────────────────────────
# Data Filtering Engine
# ──────────────────────────────────────────────────────────────

matches = matches_raw.copy()
deliveries = deliveries_raw.copy()

if selected_season != "All Seasons":
    matches = matches[matches["season"] == int(selected_season)]
    deliveries = deliveries[deliveries["match_id"].isin(matches["match_id"])]

if selected_venue != "All Venues":
    matches = matches[matches["venue"] == selected_venue]
    deliveries = deliveries[deliveries["match_id"].isin(matches["match_id"])]

if selected_opponent != "All Teams":
    deliveries = deliveries[
        (deliveries["batting_team"] != selected_opponent)
        & (deliveries["bowling_team"] == selected_opponent)
    ]

if selected_team != "All Teams":
    deliveries = deliveries[
        (deliveries["batting_team"] == selected_team)
        | (deliveries["bowling_team"] == selected_team)
    ]

if selected_phase != "All Phases":
    if "phase" in deliveries.columns:
        deliveries = deliveries[deliveries["phase"] == selected_phase]

# Player specific slices
bat_df = deliveries[deliveries["batter"] == selected_player]
bowl_df = deliveries[deliveries["bowler"] == selected_player]

# ──────────────────────────────────────────────────────────────
# Derived Player Intelligence Metrics
# ──────────────────────────────────────────────────────────────

# Batting Stats
b_runs = bat_df["batter_runs"].sum() if not bat_df.empty else 0
b_balls = bat_df["is_legal_delivery"].sum() if not bat_df.empty else 0
b_fours = bat_df["is_four"].sum() if not bat_df.empty else 0
b_sixes = bat_df["is_six"].sum() if not bat_df.empty else 0
b_dots = bat_df["is_dot_ball"].sum() if not bat_df.empty else 0
b_dismissals = bat_df[bat_df["player_out"] == selected_player].shape[0] if not bat_df.empty else 0

b_matches = bat_df["match_id"].nunique() if not bat_df.empty else 0
b_sr = round((b_runs / b_balls) * 100, 2) if b_balls > 0 else 0.0
b_avg = round(b_runs / b_dismissals, 2) if b_dismissals > 0 else float(b_runs)

# Highest Score
if not bat_df.empty:
    match_runs = bat_df.groupby("match_id")["batter_runs"].sum()
    highest_score = match_runs.max() if not match_runs.empty else 0
else:
    highest_score = 0

# Advanced Batting Ratios
boundary_runs = (b_fours * 4) + (b_sixes * 6)
boundary_pct = round((boundary_runs / b_runs) * 100, 1) if b_runs > 0 else 0.0
dot_pct_bat = round((b_dots / b_balls) * 100, 1) if b_balls > 0 else 0.0
balls_per_boundary = round(b_balls / (b_fours + b_sixes), 1) if (b_fours + b_sixes) > 0 else 0.0

# Bowling Stats
bw_balls = bowl_df["is_legal_delivery"].sum() if not bowl_df.empty else 0
bw_runs = (bowl_df["total_runs"] - bowl_df["byes"] - bowl_df["legbyes"]).sum() if not bowl_df.empty else 0

if not bowl_df.empty:
    bw_wickets = bowl_df[
        (bowl_df["is_wicket"] == 1)
        & (~bowl_df["dismissal_kind"].astype(str).str.lower().isin(["run out", "retired hurt"]))
    ].shape[0]
    bw_dots = bowl_df[(bowl_df["is_dot_ball"] == 1) & (bowl_df["is_legal_delivery"] == 1)].shape[0]
else:
    bw_wickets = 0
    bw_dots = 0

bw_matches = bowl_df["match_id"].nunique() if not bowl_df.empty else 0
bw_overs = round(bw_balls / 6, 1)
bw_econ = round((bw_runs * 6) / bw_balls, 2) if bw_balls > 0 else 0.0
bw_avg = round(bw_runs / bw_wickets, 2) if bw_wickets > 0 else 0.0
bw_sr = round(bw_balls / bw_wickets, 2) if bw_wickets > 0 else 0.0
dot_pct_bowl = round((bw_dots / bw_balls) * 100, 1) if bw_balls > 0 else 0.0

# Best Bowling Figure
if not bowl_df.empty:
    bb_df = bowl_df[
        (bowl_df["is_wicket"] == 1)
        & (~bowl_df["dismissal_kind"].astype(str).str.lower().isin(["run out", "retired hurt"]))
    ].groupby("match_id")["is_wicket"].sum().reset_index()
    if not bb_df.empty:
        max_wkts = bb_df["is_wicket"].max()
        best_match_id = bb_df[bb_df["is_wicket"] == max_wkts]["match_id"].iloc[0]
        m_runs = (
            bowl_df[bowl_df["match_id"] == best_match_id]["total_runs"]
            - bowl_df[bowl_df["match_id"] == best_match_id]["byes"]
            - bowl_df[bowl_df["match_id"] == best_match_id]["legbyes"]
        ).sum()
        best_bowling = f"{max_wkts}/{m_runs}"
    else:
        best_bowling = "0/0"
else:
    best_bowling = "N/A"

# Determine Player Primary Role
if b_runs >= 300 and bw_wickets >= 15:
    role = "All-Rounder"
elif bw_wickets > b_runs / 15:
    role = "Bowler"
else:
    role = "Batter"

primary_team = bat_df["batting_team"].iloc[0] if not bat_df.empty else (bowl_df["bowling_team"].iloc[0] if not bowl_df.empty else "Franchise Player")

# Composite Performance & Impact Scores
consistency_score = round(min(100, (b_avg * 1.2) + (b_sr * 0.3)), 1)
impact_score = round((b_runs * 0.1) + (b_sixes * 2) + (bw_wickets * 12) + (bw_dots * 0.5), 1)

# ──────────────────────────────────────────────────────────────
# Page Layout — Flagship Hero & Profile Summary
# ──────────────────────────────────────────────────────────────

hero_banner(
    title=f"{selected_player} — Performance Profile",
    subtitle=f"Primary Role: {role} · Team: {primary_team} · Season View: {selected_season}",
    tag=role,
)

# Profile Summary KPI Strip
k1, k2, k3, k4, k5, k6 = st.columns(6)

with k1:
    metric_card("Matches", f"{max(b_matches, bw_matches):,}", icon="🏏", subtitle="Matches Played")
with k2:
    metric_card("Runs", f"{b_runs:,}", icon="🔥", subtitle=f"HS: {highest_score}")
with k3:
    metric_card("Batting Avg", f"{b_avg}", icon="📈", subtitle=f"Strike Rate: {b_sr}")
with k4:
    metric_card("Wickets", f"{bw_wickets}", icon="🎳", subtitle=f"Best: {best_bowling}")
with k5:
    metric_card("Economy", f"{bw_econ}", icon="🎯", subtitle=f"Overs: {bw_overs}")
with k6:
    metric_card("Impact Score", f"{impact_score}", icon="⚡", subtitle=f"Consistency: {consistency_score}")

st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Section 1: Batting Performance Analytics
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">🏏 Batting Performance & Trends</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Seasonal Scoring & Boundary Dynamics</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

col_b1, col_b2 = st.columns(2)

with col_b1:
    # 1. Runs & Strike Rate by Season
    if not bat_df.empty:
        season_bat = (
            bat_df.merge(matches[["match_id", "season"]], on="match_id", how="left")
            .groupby("season")
            .agg(
                Runs=("batter_runs", "sum"),
                Balls=("is_legal_delivery", "sum"),
            )
            .reset_index()
        )
        season_bat["Strike Rate"] = (season_bat["Runs"] / season_bat["Balls"] * 100).round(1)
        season_bat["season"] = season_bat["season"].astype(int)

        fig_b1 = px.bar(
            season_bat,
            x="season",
            y="Runs",
            text="Runs",
            color="Strike Rate",
            color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
            title=f"Runs & Strike Rate per Season — {selected_player}",
        )
        fig_b1.update_traces(textposition="outside", textfont_size=10)
        fig_b1.update_layout(height=380, xaxis=dict(type="category", title=""))
        st.plotly_chart(apply_chart_theme(fig_b1), use_container_width=True)
    else:
        st.info("No batting data available for selected filters.")

with col_b2:
    # 2. Boundary Distribution (Fours, Sixes, Singles, Dots)
    if not bat_df.empty:
        dot_count = b_dots
        singles_count = bat_df[bat_df["batter_runs"].isin([1, 2, 3])].shape[0]
        fours_count = b_fours
        sixes_count = b_sixes

        dist_df = pd.DataFrame(
            {
                "Shot Outcome": ["Dot Balls", "Singles/Doubles", "Fours (4s)", "Sixes (6s)"],
                "Count": [dot_count, singles_count, fours_count, sixes_count],
            }
        )

        fig_b2 = px.pie(
            dist_df,
            names="Shot Outcome",
            values="Count",
            hole=0.55,
            color_discrete_sequence=[SURFACE, SECONDARY, PRIMARY, ACCENT],
            title=f"Shot Breakdown & Boundary Distribution",
        )
        fig_b2.update_traces(textinfo="percent+label", textfont_size=11)
        fig_b2.update_layout(height=380)
        st.plotly_chart(apply_chart_theme(fig_b2), use_container_width=True)
    else:
        st.info("No shot breakdown data available.")

st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Section 2: Situational Analytics — Opponents & Match Phase
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">⚡ Match Phase & Opponent Performance</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Situational Breakdown</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

col_s1, col_s2 = st.columns(2)

with col_s1:
    # 3. Performance by Match Phase
    if not bat_df.empty and "phase" in bat_df.columns:
        phase_bat = (
            bat_df.groupby("phase")
            .agg(
                Runs=("batter_runs", "sum"),
                Balls=("is_legal_delivery", "sum"),
            )
            .reset_index()
        )
        phase_bat["Strike Rate"] = (phase_bat["Runs"] / phase_bat["Balls"] * 100).round(1)

        fig_s1 = px.bar(
            phase_bat,
            x="phase",
            y="Runs",
            color="Strike Rate",
            text="Runs",
            color_continuous_scale=[[0, SECONDARY], [1, ACCENT]],
            title=f"Scoring by Match Phase (Powerplay / Middle / Death)",
        )
        fig_s1.update_traces(textposition="outside")
        fig_s1.update_layout(height=360, xaxis_title="")
        st.plotly_chart(apply_chart_theme(fig_s1), use_container_width=True)
    else:
        st.info("Match phase data unavailable.")

with col_s2:
    # 4. Runs Against Opponents
    if not bat_df.empty and "bowling_team" in bat_df.columns:
        opp_bat = (
            bat_df.groupby("bowling_team")["batter_runs"]
            .sum()
            .reset_index(name="Runs")
            .sort_values("Runs", ascending=True)
        )

        fig_s2 = px.bar(
            opp_bat,
            x="Runs",
            y="bowling_team",
            orientation="h",
            text="Runs",
            color="Runs",
            color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
            title=f"Runs Scored Against Franchises",
        )
        fig_s2.update_traces(textposition="outside")
        fig_s2.update_layout(height=360, yaxis_title="", coloraxis_showscale=False)
        st.plotly_chart(apply_chart_theme(fig_s2), use_container_width=True)
    else:
        st.info("Opponent data unavailable.")

st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Section 3: Advanced Efficiency Ratios
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">📊 Advanced Efficiency Metrics</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Ratio Intelligence</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

a1, a2, a3, a4 = st.columns(4)

with a1:
    metric_card("Boundary Run %", f"{boundary_pct}%", icon="🎯", subtitle="Runs from 4s & 6s")
with a2:
    metric_card("Dot Ball %", f"{dot_pct_bat}%", icon="🛑", subtitle="Batter Dot Balls")
with a3:
    metric_card("Balls / Boundary", f"{balls_per_boundary}", icon="⚡", subtitle="Boundary Frequency")
with a4:
    metric_card("Bowling Dot %", f"{dot_pct_bowl}%", icon="🎳", subtitle="Bowler Dot Percentage")

st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Section 4: Bowling Performance Analytics (if applicable)
# ──────────────────────────────────────────────────────────────

if bw_balls > 0:
    st.markdown(
        textwrap.dedent(
            """
            <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
                <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">🎳 Bowling Performance & Economy Trends</h3>
                <span style="font-size: 12px; color: #64748B; font-weight: 500;">Wicket Taking & Economy Profile</span>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    col_bw1, col_bw2 = st.columns(2)

    with col_bw1:
        # Wickets & Economy by Season
        merged_bowl = bowl_df.merge(matches[["match_id", "season"]], on="match_id", how="left")

        valid_wkts_df = merged_bowl[
            (merged_bowl["is_wicket"] == 1)
            & (~merged_bowl["dismissal_kind"].astype(str).str.lower().isin(["run out", "retired hurt"]))
        ]

        wkts_season = valid_wkts_df.groupby("season")["is_wicket"].count().reset_index(name="Wickets")
        stats_season = merged_bowl.groupby("season").agg(
            Balls=("is_legal_delivery", "sum"),
            Runs=("total_runs", "sum"),
        ).reset_index()

        season_bowl = stats_season.merge(wkts_season, on="season", how="left").fillna({"Wickets": 0})
        season_bowl["Wickets"] = season_bowl["Wickets"].astype(int)
        season_bowl["Economy"] = (season_bowl["Runs"] * 6 / season_bowl["Balls"]).round(2)
        season_bowl["season"] = season_bowl["season"].astype(int)

        fig_bw1 = px.bar(
            season_bowl,
            x="season",
            y="Wickets",
            color="Economy",
            text="Wickets",
            color_continuous_scale=[[0, SUCCESS], [1, WARNING]],
            title=f"Wickets & Economy Rate per Season — {selected_player}",
        )
        fig_bw1.update_traces(textposition="outside")
        fig_bw1.update_layout(height=360, xaxis=dict(type="category", title=""))
        st.plotly_chart(apply_chart_theme(fig_bw1), use_container_width=True)

    with col_bw2:
        # Dismissal Types Taken by Bowler
        w_df = bowl_df[
            (bowl_df["is_wicket"] == 1)
            & (~bowl_df["dismissal_kind"].astype(str).str.lower().isin(["run out", "retired hurt"]))
        ]
        if not w_df.empty:
            d_type = w_df["dismissal_kind"].value_counts().reset_index()
            d_type.columns = ["Dismissal Type", "Count"]

            fig_bw2 = px.pie(
                d_type,
                names="Dismissal Type",
                values="Count",
                hole=0.55,
                color_discrete_sequence=PALETTE,
                title=f"Wicket Dismissal Breakdown",
            )
            fig_bw2.update_traces(textinfo="percent+label")
            fig_bw2.update_layout(height=360)
            st.plotly_chart(apply_chart_theme(fig_bw2), use_container_width=True)
        else:
            st.info("No wicket dismissal breakdown available.")

    st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Section 5: Match-by-Match Log Table
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">📋 Match-by-Match Logs</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Detailed Event Breakdown</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

if not bat_df.empty:
    match_log = (
        bat_df.groupby("match_id")
        .agg(
            Runs=("batter_runs", "sum"),
            Balls=("is_legal_delivery", "sum"),
            Fours=("is_four", "sum"),
            Sixes=("is_six", "sum"),
            Dot_Balls=("is_dot_ball", "sum"),
        )
        .reset_index()
    )
    match_log = match_log.merge(
        matches[["match_id", "season", "team1", "team2", "venue"]], on="match_id", how="left"
    )
    match_log["Strike Rate"] = (match_log["Runs"] / match_log["Balls"] * 100).round(2)
    match_log = match_log[
        ["season", "match_id", "team1", "team2", "Runs", "Balls", "Strike Rate", "Fours", "Sixes", "Dot_Balls", "venue"]
    ].sort_values("season", ascending=False)

    st.dataframe(
        match_log,
        use_container_width=True,
        hide_index=True,
    )

# ──────────────────────────────────────────────────────────────
# Footer
# ──────────────────────────────────────────────────────────────

st.markdown(
    f"<div style='height:1px; background:{BORDER}; margin: 32px 0 20px 0;'></div>",
    unsafe_allow_html=True,
)

st.markdown(
    textwrap.dedent(
        f"""
        <p style="
            text-align: center;
            font-size: 12px;
            color: {TEXT_MUTED};
            letter-spacing: 0.04em;
            font-weight: 500;
        ">
            CPIS &nbsp;·&nbsp; Player Intelligence Suite &nbsp;·&nbsp;
            {selected_player} Performance Analytics &nbsp;·&nbsp; Powered by Cricsheet Engine
        </p>
        """
    ),
    unsafe_allow_html=True,
)