"""
====================================================
CPIS — Player Analytics
====================================================
Presentation only: every statistic on this page is computed by
src/analytics/player_analytics.py. This file owns layout and filtering,
not cricket math (see TASK.md: "Business logic must never be inside
Streamlit pages.").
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
    SURFACE,
    PALETTE,
)
from src.visualizations.cards import metric_card, hero_banner
from src.visualizations.layouts import section_header, spacer, empty_state, page_footer
from src.visualizations.tables import format_number, format_percent, render_table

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

datasets = load_data()
matches_raw = datasets["matches"]
deliveries_raw = datasets["deliveries"]

if matches_raw.empty or deliveries_raw.empty:
    st.error("Player data is unavailable. Check that the processed datasets exist.")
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
            👤 Player Analytics</p>
            <p style="font-size:10px; color:{TEXT_MUTED}; margin:4px 0 0 0;
            letter-spacing:0.1em; text-transform:uppercase; font-weight:600;">
            Player Intelligence Suite</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    all_players = pa.list_players(deliveries_raw)
    default_idx = all_players.index("V Kohli") if "V Kohli" in all_players else 0
    selected_player = st.selectbox(
        "Select Player", all_players, index=default_idx, key="player_select",
    )

    st.markdown(
        f"<p style='font-size:11px; color:{TEXT_MUTED}; text-transform:uppercase; "
        f"letter-spacing:0.1em; font-weight:700; margin:14px 0 8px 0;'>"
        f"Performance Filters</p>",
        unsafe_allow_html=True,
    )

    raw_seasons = matches_raw["season"].dropna().unique()
    season_list = ["All Seasons"] + sorted(int(s) for s in raw_seasons)
    selected_season = st.selectbox("Season", season_list, key="player_season")

    teams_list = ["All Teams"] + sorted(
        set(matches_raw["team1"].dropna()) | set(matches_raw["team2"].dropna())
    )
    selected_opponent = st.selectbox("Vs Opponent", teams_list, key="player_opponent")

    venues_list = ["All Venues"] + sorted(matches_raw["venue"].dropna().unique())
    selected_venue = st.selectbox("Venue", venues_list, key="player_venue")

    phase_list = ["All Phases", "Powerplay", "Middle Overs", "Death Overs"]
    selected_phase = st.selectbox("Match Phase", phase_list, key="player_phase")

# ──────────────────────────────────────────────────────────────
# Apply Filters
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
        deliveries["bowling_team"] == selected_opponent
    ]

if selected_phase != "All Phases" and "phase" in deliveries.columns:
    deliveries = deliveries[deliveries["phase"] == selected_phase]

# ──────────────────────────────────────────────────────────────
# Centralized Analytics
# ──────────────────────────────────────────────────────────────

profile = pa.player_profile(deliveries, selected_player)
batting = profile["batting"]
bowling = profile["bowling"]

if profile["matches"] == 0:
    st.warning(
        f"No data available for **{selected_player}** under the current filters. "
        "Try widening the season, venue, or opponent filter."
    )
    st.stop()

filter_summary = selected_season if selected_season != "All Seasons" else "2008 – 2026"

# ──────────────────────────────────────────────────────────────
# Hero + KPI Strip
# ──────────────────────────────────────────────────────────────

hero_banner(
    title=f"{selected_player} — Performance Profile",
    subtitle=f"Primary Role: {profile['role']} · Team: {profile['primary_team'] or 'N/A'} · Season View: {filter_summary}",
    tag=profile["role"],
)

k1, k2, k3, k4, k5, k6 = st.columns(6)
with k1:
    metric_card("Matches", format_number(profile["matches"]), icon="🏏", subtitle="Matches Involved")
with k2:
    hs_suffix = "*" if batting["highest_score_not_out"] else ""
    metric_card("Runs", format_number(batting["runs"]), icon="🔥",
                subtitle=f"HS: {batting['highest_score']}{hs_suffix}")
with k3:
    metric_card("Batting Avg", format_number(batting["average"], 2), icon="📈",
                subtitle=f"Strike Rate: {format_number(batting['strike_rate'], 2)}")
with k4:
    metric_card("Wickets", format_number(bowling["wickets"]), icon="🎳",
                subtitle=f"Best: {bowling['best_figures']}")
with k5:
    metric_card("Economy", format_number(bowling["economy"], 2), icon="🎯",
                subtitle=f"Overs: {format_number(bowling['overs'], 1)}")
with k6:
    metric_card("Impact Index", format_number(profile["impact_score"], 1), icon="⚡",
                subtitle=f"Consistency: {format_number(profile['consistency_score'], 1)}")

spacer()

st.caption(
    "Impact Index and Consistency Score are custom composite indices computed from "
    "this dataset -- not official cricket statistics. See src/analytics/player_analytics.py "
    "for the exact formula."
)

spacer()

# ──────────────────────────────────────────────────────────────
# Batting / Bowling Tabs
# ──────────────────────────────────────────────────────────────

tab_batting, tab_bowling = st.tabs(["🏏 Batting", "🎳 Bowling"])

with tab_batting:
    if batting["balls"] == 0:
        empty_state(f"{selected_player} has no recorded batting deliveries under the current filters.")
    else:
        section_header(
            "Batting Performance & Trends", "Seasonal Scoring & Boundary Dynamics", "📊"
        )
        col_b1, col_b2 = st.columns(2)

        with col_b1:
            season_trend = pa.batting_season_trend(deliveries, matches, selected_player)
            if season_trend.empty:
                empty_state("No season-by-season batting data available.")
            else:
                fig = px.bar(
                    season_trend, x="season", y="runs", text="runs", color="strike_rate",
                    color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
                    title=f"Runs & Strike Rate per Season — {selected_player}",
                    labels={"season": "Season", "runs": "Runs", "strike_rate": "Strike Rate"},
                )
                fig.update_traces(textposition="outside", textfont_size=10)
                fig.update_layout(height=380, xaxis=dict(type="category", title=""))
                st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

        with col_b2:
            dist_df = {
                "Shot Outcome": ["Dot Balls", "Singles/Doubles/Triples", "Fours", "Sixes"],
                "Count": [
                    batting["dot_balls"],
                    max(batting["balls"] - batting["dot_balls"] - batting["fours"] - batting["sixes"], 0),
                    batting["fours"],
                    batting["sixes"],
                ],
            }
            fig = px.pie(
                dist_df, names="Shot Outcome", values="Count", hole=0.55,
                color_discrete_sequence=[SURFACE, SECONDARY, PRIMARY, ACCENT],
                title="Shot Breakdown",
            )
            fig.update_traces(textinfo="percent+label", textfont_size=11)
            fig.update_layout(height=380)
            st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

        spacer()
        section_header("Match Phase Performance", "Powerplay / Middle Overs / Death Overs", "⚡")
        col_s1, col_s2 = st.columns(2)

        with col_s1:
            phase_df = pa.batting_phase_split(deliveries, selected_player)
            if phase_df.empty:
                empty_state("Match phase data unavailable.")
            else:
                fig = px.bar(
                    phase_df, x="phase", y="runs", color="strike_rate", text="runs",
                    color_continuous_scale=[[0, SECONDARY], [1, ACCENT]],
                    title="Scoring by Match Phase",
                    labels={"phase": "", "runs": "Runs", "strike_rate": "Strike Rate"},
                )
                fig.update_traces(textposition="outside")
                fig.update_layout(height=360)
                st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

        with col_s2:
            opp_runs = (
                deliveries[deliveries["batter"] == selected_player]
                .groupby("bowling_team")["batter_runs"]
                .sum()
                .reset_index(name="Runs")
                .sort_values("Runs", ascending=True)
            )
            if opp_runs.empty:
                empty_state("Opponent data unavailable.")
            else:
                fig = px.bar(
                    opp_runs, x="Runs", y="bowling_team", orientation="h", text="Runs",
                    color="Runs", color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
                    title="Runs Scored Against Each Franchise",
                    labels={"bowling_team": ""},
                )
                fig.update_traces(textposition="outside")
                fig.update_layout(height=360, coloraxis_showscale=False)
                st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

        spacer()
        section_header("Advanced Batting Ratios", "Boundary & Rotation Efficiency", "📐")
        a1, a2, a3, a4 = st.columns(4)
        with a1:
            metric_card("Boundary Run %", format_percent(batting["boundary_run_pct"]), icon="🎯",
                        subtitle="Runs from 4s & 6s")
        with a2:
            metric_card("Dot Ball %", format_percent(batting["dot_ball_pct"]), icon="🛑",
                        subtitle="Balls Faced with No Run")
        with a3:
            metric_card("Balls / Boundary", format_number(batting["balls_per_boundary"], 1), icon="⚡",
                        subtitle="Boundary Frequency")
        with a4:
            metric_card("50s / 100s", f"{batting['fifties']} / {batting['hundreds']}", icon="💯",
                        subtitle="Milestone Innings")

        spacer()
        section_header("Match-by-Match Log", "Detailed Batting Breakdown", "📋")
        match_log = pa.batting_match_log(deliveries, matches, selected_player)
        render_table(
            match_log, filename=f"{selected_player.replace(' ', '_')}_batting_log.csv",
            key="batting_log_download",
        )

with tab_bowling:
    if bowling["balls"] == 0:
        empty_state(f"{selected_player} has no recorded bowling deliveries under the current filters.")
    else:
        section_header("Bowling Performance & Economy Trends", "Wicket-Taking & Economy Profile", "🎳")
        col_bw1, col_bw2 = st.columns(2)

        with col_bw1:
            bowl_trend = pa.bowling_season_trend(deliveries, matches, selected_player)
            if bowl_trend.empty:
                empty_state("No season-by-season bowling data available.")
            else:
                fig = px.bar(
                    bowl_trend, x="season", y="wickets", color="economy", text="wickets",
                    color_continuous_scale=[[0, PRIMARY], [1, ACCENT]],
                    title=f"Wickets & Economy per Season — {selected_player}",
                    labels={"season": "Season", "wickets": "Wickets", "economy": "Economy"},
                )
                fig.update_traces(textposition="outside")
                fig.update_layout(height=360, xaxis=dict(type="category", title=""))
                st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

        with col_bw2:
            wicket_rows = deliveries[
                (deliveries["bowler"] == selected_player)
                & (deliveries["is_wicket"] == 1)
                & (~deliveries["dismissal_kind"].astype(str).str.lower().isin(pa.NON_BOWLER_DISMISSALS))
            ]
            if wicket_rows.empty:
                empty_state("No wicket dismissal breakdown available.")
            else:
                d_type = wicket_rows["dismissal_kind"].value_counts().reset_index()
                d_type.columns = ["Dismissal Type", "Count"]
                fig = px.pie(
                    d_type, names="Dismissal Type", values="Count", hole=0.55,
                    color_discrete_sequence=PALETTE, title="Wicket Dismissal Breakdown",
                )
                fig.update_traces(textinfo="percent+label")
                fig.update_layout(height=360)
                st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

        spacer()
        section_header("Bowling by Match Phase", "Powerplay / Middle Overs / Death Overs", "⚡")
        phase_bowl = pa.bowling_phase_split(deliveries, selected_player)
        if phase_bowl.empty:
            empty_state("Match phase data unavailable.")
        else:
            fig = px.bar(
                phase_bowl, x="phase", y="wickets", color="economy", text="wickets",
                color_continuous_scale=[[0, PRIMARY], [1, ACCENT]],
                title="Wickets by Match Phase",
                labels={"phase": "", "wickets": "Wickets", "economy": "Economy"},
            )
            fig.update_traces(textposition="outside")
            fig.update_layout(height=360)
            st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

        spacer()
        section_header("Advanced Bowling Ratios", "Control & Strike Efficiency", "📐")
        a1, a2, a3, a4 = st.columns(4)
        with a1:
            metric_card("Bowling Average", format_number(bowling["bowling_average"], 2), icon="📉",
                        subtitle="Runs per Wicket")
        with a2:
            metric_card("Bowling Strike Rate", format_number(bowling["bowling_strike_rate"], 2), icon="⚡",
                        subtitle="Balls per Wicket")
        with a3:
            metric_card("Dot Ball %", format_percent(bowling["dot_ball_pct"]), icon="🛑",
                        subtitle="Bowler Dot Percentage")
        with a4:
            metric_card("Best Figures", bowling["best_figures"], icon="🏆",
                        subtitle="Best Single-Innings Return")

        spacer()
        section_header("Match-by-Match Log", "Detailed Bowling Breakdown", "📋")
        bowl_log = pa.bowling_match_log(deliveries, matches, selected_player)
        render_table(
            bowl_log, filename=f"{selected_player.replace(' ', '_')}_bowling_log.csv",
            key="bowling_log_download",
        )

# ──────────────────────────────────────────────────────────────
# Footer
# ──────────────────────────────────────────────────────────────

page_footer(
    f"CPIS &nbsp;·&nbsp; Player Intelligence Suite &nbsp;·&nbsp; "
    f"{selected_player} Performance Analytics &nbsp;·&nbsp; Powered by Cricsheet Engine"
)
