"""
====================================================
CPIS — Match Explorer
====================================================
Presentation only: every statistic on this page is computed by
src/analytics/match_analytics.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import textwrap

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.visualizations.theme import (
    PRIMARY, DANGER, TEXT_SECONDARY, TEXT_MUTED, BORDER, SURFACE, PALETTE,
    apply_chart_theme, inject_css,
)
from src.visualizations.cards import hero_banner, metric_card
from src.visualizations.layouts import section_header, spacer, empty_state, page_footer, sidebar_masthead
from src.analytics import match_analytics as ma
from utils.data_loader import load_data

st.set_page_config(page_title="CPIS | Match Explorer", page_icon="📅", layout="wide", initial_sidebar_state="expanded")
st.markdown(inject_css(), unsafe_allow_html=True)

data = load_data()
matches_df = data.get("matches", pd.DataFrame())
deliveries_df = data.get("deliveries", pd.DataFrame())

if matches_df.empty or deliveries_df.empty:
    st.error("Match or deliveries data not available.")
    st.stop()

# ──────────────────────────────────────────────────────────────
# Sidebar
# ──────────────────────────────────────────────────────────────

with st.sidebar:
    sidebar_masthead("Match Explorer")

    seasons = sorted(matches_df["season"].dropna().unique().tolist(), reverse=True)
    if not seasons:
        st.stop()

    selected_season = st.selectbox("Select Season", seasons)

    season_matches = matches_df[matches_df["season"] == selected_season].copy()
    if season_matches.empty:
        st.stop()

    season_matches["display_name"] = (
        season_matches["team1"] + " vs " + season_matches["team2"] + " | " + season_matches["date"].astype(str)
    )
    match_mapping = dict(zip(season_matches["display_name"], season_matches["match_id"]))

    selected_match_display = st.selectbox("Select Match", list(match_mapping.keys()))
    selected_match_id = match_mapping[selected_match_display]

# ──────────────────────────────────────────────────────────────
# Filter to selected match
# ──────────────────────────────────────────────────────────────

match_info = season_matches[season_matches["match_id"] == selected_match_id].iloc[0]
match_deliveries = deliveries_df[deliveries_df["match_id"] == selected_match_id]

team1 = str(match_info.get("team1", "Team 1"))
team2 = str(match_info.get("team2", "Team 2"))
venue = str(match_info.get("venue", "Unknown Venue"))
date = str(match_info.get("date", "Unknown Date"))
season = str(match_info.get("season", ""))

hero_banner(
    eyebrow="Match Explorer",
    title=f"{team1} vs {team2}",
    subtitle=f"{venue} · {date} · Season {season}",
    tag="Match Analysis",
)

if match_deliveries.empty:
    st.warning("No ball-by-ball data available for this match.")
    st.stop()


def get_innings_data(inning_num):
    return match_deliveries[match_deliveries["inning"] == inning_num]


inn1_data = get_innings_data(1)
inn2_data = get_innings_data(2)

inn1_team = inn1_data["batting_team"].iloc[0] if not inn1_data.empty else (team1 if not pd.isna(team1) else "Team 1")
inn2_team = inn2_data["batting_team"].iloc[0] if not inn2_data.empty else (team2 if not pd.isna(team2) else "Team 2")

inn1_summary = ma.innings_summary(inn1_data, inn1_team)
inn2_summary = ma.innings_summary(inn2_data, inn2_team)
t1_name, t1_runs, t1_wickets, t1_rr = (
    inn1_summary["team"], inn1_summary["runs"], inn1_summary["wickets"], inn1_summary["run_rate"] or 0.0
)
t2_name, t2_runs, t2_wickets, t2_rr = (
    inn2_summary["team"], inn2_summary["runs"], inn2_summary["wickets"], inn2_summary["run_rate"] or 0.0
)

# ──────────────────────────────────────────────────────────────
# Result KPI strip — always visible above the tabs
# ──────────────────────────────────────────────────────────────

col1, col2, col3, col4 = st.columns(4)
with col1:
    metric_card("Venue", venue, "🏟️", str(match_info.get("city", "")))
with col2:
    metric_card("Date", date, "📅", f"Season {season}")
with col3:
    toss_win = str(match_info.get("toss_winner", "N/A"))
    toss_dec = str(match_info.get("toss_decision", "N/A"))
    metric_card("Toss Winner", toss_win, "🪙", f"Decided to {toss_dec}")
with col4:
    winner = str(match_info.get("winner", "N/A"))
    result_margin = str(match_info.get("result_margin", ""))
    win_by_runs = match_info.get("win_by_runs", 0)
    win_by_wickets = match_info.get("win_by_wickets", 0)
    margin_str = ""
    if pd.notna(win_by_runs) and win_by_runs > 0:
        margin_str = f"by {int(win_by_runs)} runs"
    elif pd.notna(win_by_wickets) and win_by_wickets > 0:
        margin_str = f"by {int(win_by_wickets)} wickets"
    elif pd.notna(result_margin) and result_margin:
        margin_str = str(result_margin)
    metric_card("Result", winner, "🏆", margin_str)

spacer()

col_i1, col_i2 = st.columns(2)
with col_i1:
    st.markdown(textwrap.dedent(f"""
        <div style="background-color: {SURFACE}; padding: 1rem; border-radius: 8px; border: 1px solid {BORDER};">
            <h4 style="margin-top: 0; color: {TEXT_SECONDARY};">Innings 1: {t1_name}</h4>
            <div style="display: flex; justify-content: space-between; align-items: baseline;">
                <h2 style="margin: 0; color: {PRIMARY};">{t1_runs}/{t1_wickets}</h2>
                <span style="color: {TEXT_MUTED};">RR: {t1_rr}</span>
            </div>
        </div>
    """), unsafe_allow_html=True)
with col_i2:
    if not inn2_data.empty:
        st.markdown(textwrap.dedent(f"""
            <div style="background-color: {SURFACE}; padding: 1rem; border-radius: 8px; border: 1px solid {BORDER};">
                <h4 style="margin-top: 0; color: {TEXT_SECONDARY};">Innings 2: {t2_name}</h4>
                <div style="display: flex; justify-content: space-between; align-items: baseline;">
                    <h2 style="margin: 0; color: {PRIMARY};">{t2_runs}/{t2_wickets}</h2>
                    <span style="color: {TEXT_MUTED};">RR: {t2_rr}</span>
                </div>
            </div>
        """), unsafe_allow_html=True)
    else:
        st.info("Innings 2 data not available.")

spacer()

# ──────────────────────────────────────────────────────────────
# Tabbed match-analysis workflow
# ──────────────────────────────────────────────────────────────

tab_progress, tab_performances, tab_wickets, tab_details = st.tabs(
    ["📈 Progression", "⭐ Performances", "🎯 Wickets & Overs", "📋 Match Details"]
)

with tab_progress:
    section_header("Run Progression", "Cumulative runs, over by over", "📈")
    worm_data = []
    for inn_num, df, t_name in [(1, inn1_data, t1_name), (2, inn2_data, t2_name)]:
        if not df.empty:
            grouped = df.groupby("over")["total_runs"].sum().reset_index()
            grouped["cumulative_runs"] = grouped["total_runs"].cumsum()
            grouped["Innings"] = f"{t_name} (Inn {inn_num})"
            worm_data.append(grouped)
    if worm_data:
        worm_df = pd.concat(worm_data)
        fig_worm = px.line(
            worm_df, x="over", y="cumulative_runs", color="Innings", markers=True,
            labels={"over": "Over", "cumulative_runs": "Cumulative Runs"},
            color_discrete_sequence=[PALETTE[0], PALETTE[1]],
        )
        st.plotly_chart(apply_chart_theme(fig_worm), use_container_width=True)
    else:
        empty_state("Run progression data unavailable.")

    spacer()
    section_header("Manhattan Chart", "Runs and wickets per over", "🏙️")
    fig_manhattan = go.Figure()
    for inn_num, df, t_name, color in [(1, inn1_data, t1_name, PALETTE[0]), (2, inn2_data, t2_name, PALETTE[1])]:
        if not df.empty:
            grouped = df.groupby("over")["total_runs"].sum().reset_index()
            fig_manhattan.add_trace(go.Bar(
                x=grouped["over"], y=grouped["total_runs"], name=f"{t_name} Runs", marker_color=color, opacity=0.85,
            ))
            wickets = df[df["is_wicket"] == 1].groupby("over").size().reset_index(name="wickets")
            if not wickets.empty:
                wickets_merged = pd.merge(wickets, grouped, on="over", how="left")
                fig_manhattan.add_trace(go.Scatter(
                    x=wickets_merged["over"], y=wickets_merged["total_runs"] + 0.5,
                    mode="markers", marker=dict(symbol="x", color=DANGER, size=8), name=f"{t_name} Wickets",
                ))
    fig_manhattan.update_layout(barmode="group", xaxis_title="Over", yaxis_title="Runs Scored")
    st.plotly_chart(apply_chart_theme(fig_manhattan), use_container_width=True)

    spacer()
    section_header("Run Rate Progression", "Rolling run rate across the innings", "⚡")
    rr_data = []
    for inn_num, df, t_name in [(1, inn1_data, t1_name), (2, inn2_data, t2_name)]:
        if not df.empty:
            progression = ma.run_rate_progression(df)
            if not progression.empty:
                progression = progression.assign(Innings=f"{t_name} (Inn {inn_num})")
                rr_data.append(progression)
    if rr_data:
        rr_df = pd.concat(rr_data, ignore_index=True)
        fig_rr = px.line(
            rr_df, x="over_number", y="run_rate", color="Innings", markers=True,
            labels={"over_number": "Over", "run_rate": "Run Rate"},
            color_discrete_sequence=[PALETTE[0], PALETTE[1]],
        )
        st.plotly_chart(apply_chart_theme(fig_rr), use_container_width=True)
    else:
        empty_state("Run rate progression unavailable.")

with tab_performances:
    section_header("Top Batters & Bowlers", "Leading performances from this match", "⭐")
    col_bat, col_bowl = st.columns(2)
    with col_bat:
        st.markdown("**Top Batters**")
        batting_data = ma.batting_performances(match_deliveries)
        top_batters = batting_data.sort_values("runs", ascending=False).head(8)
        if not top_batters.empty:
            fig_bat = px.bar(
                top_batters, x="runs", y="batter", orientation="h",
                hover_data=["balls", "fours", "sixes", "strike_rate"],
                color="inning", color_continuous_scale=[PALETTE[0], PALETTE[1]],
            )
            fig_bat.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(apply_chart_theme(fig_bat), use_container_width=True)
        else:
            empty_state("No batting performance data.")

    with col_bowl:
        st.markdown("**Top Bowlers**")
        bowling_data = ma.bowling_performances(match_deliveries)
        top_bowlers = bowling_data.sort_values(["wickets", "economy"], ascending=[False, True]).head(8)
        if not top_bowlers.empty:
            fig_bowl = px.bar(
                top_bowlers, x="wickets", y="bowler", orientation="h",
                hover_data=["overs", "runs_conceded", "economy"],
                color="inning", color_continuous_scale=[PALETTE[1], PALETTE[0]],
            )
            fig_bowl.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(apply_chart_theme(fig_bowl), use_container_width=True)
        else:
            empty_state("No bowling performance data.")

    spacer()
    section_header("Partnerships", "Batting partnerships by innings", "🤝")
    partnership_col1, partnership_col2 = st.columns(2)
    for col, inn_num, df, t_name in [(partnership_col1, 1, inn1_data, t1_name), (partnership_col2, 2, inn2_data, t2_name)]:
        with col:
            st.markdown(f"**Innings {inn_num}: {t_name}**")
            partnerships = ma.partnership_breakdown(df)
            if partnerships.empty:
                empty_state("Partnership data unavailable for this innings.")
            else:
                fig_partnership = px.bar(
                    partnerships, x="runs", y="batters", orientation="h",
                    labels={"runs": "Runs", "batters": ""},
                    color_discrete_sequence=[PALETTE[0]], hover_data=["balls"],
                )
                fig_partnership.update_layout(yaxis={"categoryorder": "total ascending"}, height=320)
                st.plotly_chart(apply_chart_theme(fig_partnership), use_container_width=True)

with tab_wickets:
    section_header("Fall of Wickets", "Wicket-by-wicket breakdown per innings", "🎯")
    fow_col1, fow_col2 = st.columns(2)
    for col, inn_num, df, t_name in [(fow_col1, 1, inn1_data, t1_name), (fow_col2, 2, inn2_data, t2_name)]:
        with col:
            st.markdown(f"**Innings {inn_num}: {t_name}**")
            fow = ma.fall_of_wickets(df)
            if fow.empty:
                st.info("No wickets fell in this innings.")
            else:
                display_fow = fow.rename(columns={
                    "wicket_number": "Wkt", "score": "Score", "over_ball": "Over",
                    "player_out": "Batter", "dismissal_kind": "Dismissal",
                })
                st.dataframe(display_fow, use_container_width=True, hide_index=True)

    spacer()
    section_header("Over-by-Over Summary", "Runs and wickets, both innings side by side", "📋")
    o_by_o = match_deliveries.groupby(["inning", "over"]).agg(
        runs=("total_runs", "sum"), wickets=("is_wicket", "sum")
    ).reset_index()
    o1 = o_by_o[o_by_o["inning"] == 1].rename(columns={"runs": f"{t1_name} Runs", "wickets": f"{t1_name} Wickets"}).drop("inning", axis=1)
    o2 = o_by_o[o_by_o["inning"] == 2].rename(columns={"runs": f"{t2_name} Runs", "wickets": f"{t2_name} Wickets"}).drop("inning", axis=1)
    merged_o = pd.merge(o1, o2, on="over", how="outer").fillna(0)
    for c in merged_o.columns:
        if "Wickets" in c or "Runs" in c:
            merged_o[c] = merged_o[c].astype(int)
    merged_o = merged_o.sort_values("over")
    st.dataframe(merged_o, use_container_width=True, hide_index=True)

with tab_details:
    section_header("Match Details", "Officials, venue, and match metadata", "📋")
    details_col1, details_col2 = st.columns(2)
    with details_col1:
        st.markdown(f"**Player of the Match:** {match_info.get('player_of_match', 'N/A')}")
        st.markdown(f"**Venue:** {venue}, {match_info.get('city', '')}")
    with details_col2:
        st.markdown(f"**Umpires:** {match_info.get('umpire1', 'N/A')}, {match_info.get('umpire2', 'N/A')}")
        st.markdown(f"**Match Type:** {match_info.get('match_type', 'T20')}")

spacer()
page_footer(f"CPIS &nbsp;·&nbsp; Match Explorer &nbsp;·&nbsp; {team1} vs {team2} &nbsp;·&nbsp; Powered by Cricsheet Engine")
