"""
====================================================
CPIS — Player & Team Comparison
====================================================
Presentation only: every statistic on this page is computed by
src/analytics/player_analytics.py or src/analytics/team_analytics.py
(see TASK.md: "Business logic must never be inside Streamlit pages.").
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils.data_loader import load_data
from src.analytics import player_analytics as pa
from src.analytics import team_analytics as ta
from src.visualizations.theme import (
    inject_css, apply_chart_theme, PRIMARY, SECONDARY, ACCENT, TEXT_MUTED, BORDER,
)
from src.visualizations.cards import hero_banner, insight_card
from src.visualizations.layouts import section_header, spacer, empty_state, page_footer
from src.visualizations.tables import format_number, format_percent

COMPARISON_COLORS = [PRIMARY, ACCENT, SECONDARY, "#F59E0B"]
MIN_PLAYERS, MAX_PLAYERS = 2, 4

st.set_page_config(page_title="CPIS | Comparison", page_icon="⚖️",
                    layout="wide", initial_sidebar_state="expanded")
st.markdown(inject_css(), unsafe_allow_html=True)

datasets = load_data()
matches_raw = datasets["matches"]
deliveries_raw = datasets["deliveries"]

if matches_raw.empty or deliveries_raw.empty:
    st.error("Comparison data is unavailable. Check that the processed datasets exist.")
    st.stop()

with st.sidebar:
    st.markdown(
        f"""
        <div style="text-align:center; padding: 10px 0 20px 0; border-bottom: 1px solid {BORDER}; margin-bottom: 18px;">
            <p style="font-size:20px; font-weight:800; color:#FFFFFF; margin:0;
            background: linear-gradient(90deg, #FFFFFF 0%, {PRIMARY} 100%);
            -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
            ⚖️ Comparison</p>
            <p style="font-size:10px; color:{TEXT_MUTED}; margin:4px 0 0 0;
            letter-spacing:0.1em; text-transform:uppercase; font-weight:600;">
            Head-to-Head Intelligence</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    mode = st.radio("Comparison Mode", ["Player vs Player", "Team vs Team"], key="cmp_mode")

    season_list = ["All Seasons"] + sorted(int(s) for s in matches_raw["season"].dropna().unique())
    selected_season = st.selectbox("Season", season_list, key="cmp_season")

matches = matches_raw.copy()
deliveries = deliveries_raw.copy()
if selected_season != "All Seasons":
    matches = matches[matches["season"] == int(selected_season)]
    deliveries = deliveries[deliveries["match_id"].isin(matches["match_id"])]

# ──────────────────────────────────────────────────────────────
# Player vs Player
# ──────────────────────────────────────────────────────────────

if mode == "Player vs Player":
    all_players = pa.list_players(deliveries_raw)
    default = [p for p in ("V Kohli", "RG Sharma") if p in all_players] or all_players[:2]

    with st.sidebar:
        selected_players = st.multiselect(
            f"Players ({MIN_PLAYERS}-{MAX_PLAYERS})", all_players, default=default,
            max_selections=MAX_PLAYERS, key="cmp_players",
        )

    hero_banner(
        "Player Comparison",
        f"Comparing {', '.join(selected_players)}" if selected_players else "Select players to compare",
        "Comparison",
    )

    if len(selected_players) < MIN_PLAYERS:
        st.warning(f"Select at least {MIN_PLAYERS} players to compare.")
        st.stop()

    profiles = {p: pa.player_profile(deliveries, p) for p in selected_players}
    colors = dict(zip(selected_players, COMPARISON_COLORS))

    if all(profile["matches"] == 0 for profile in profiles.values()):
        st.warning("None of the selected players have data under the current filters.")
        st.stop()

    # ── Comparison Table ──────────────────────────────────────
    section_header("Career Statistics", f"Season View: {selected_season}", "📊")

    rows = [
        ("Matches", lambda p: profiles[p]["matches"], "matches", True, 0),
        ("Runs", lambda p: profiles[p]["batting"]["runs"], "runs", True, 0),
        ("Batting Average", lambda p: profiles[p]["batting"]["average"], "average", True, 2),
        ("Strike Rate", lambda p: profiles[p]["batting"]["strike_rate"], "sr", True, 2),
        ("Balls Faced", lambda p: profiles[p]["batting"]["balls"], "balls", True, 0),
        ("Fours", lambda p: profiles[p]["batting"]["fours"], "fours", True, 0),
        ("Sixes", lambda p: profiles[p]["batting"]["sixes"], "sixes", True, 0),
        ("Boundary %", lambda p: profiles[p]["batting"]["boundary_pct"], "boundary", True, 1),
        ("Dot Ball %", lambda p: profiles[p]["batting"]["dot_ball_pct"], "dot", False, 1),
        ("Wickets", lambda p: profiles[p]["bowling"]["wickets"], "wkts", True, 0),
        ("Economy", lambda p: profiles[p]["bowling"]["economy"], "econ", False, 2),
        ("Bowling Average", lambda p: profiles[p]["bowling"]["bowling_average"], "bavg", False, 2),
        ("Best Bowling", lambda p: profiles[p]["bowling"]["best_figures"], "best", None, None),
    ]

    table_data = {"Metric": [label for label, *_ in rows]}
    for player in selected_players:
        table_data[player] = [getter(player) for _, getter, *_ in rows]
    comparison_df = pd.DataFrame(table_data)

    display_df = comparison_df.copy()
    for _, row in enumerate(rows):
        label, _, _, _, ndigits = row
        mask = display_df["Metric"] == label
        for player in selected_players:
            value = display_df.loc[mask, player].iloc[0]
            if ndigits is not None:
                display_df.loc[mask, player] = format_number(value, ndigits)

    st.dataframe(display_df, use_container_width=True, hide_index=True)
    st.caption("Metrics reflect the selected season filter, not full career totals.")

    spacer()

    # ── Batting Radar ─────────────────────────────────────────
    col1, col2 = st.columns(2)
    with col1:
        section_header("Batting Profile", "Normalized Comparison", "🏏")
        radar_metrics = [
            ("runs", "Runs"), ("average", "Average"), ("strike_rate", "Strike Rate"),
            ("fours", "Fours"), ("sixes", "Sixes"),
        ]
        raw_values = {
            player: [profiles[player]["batting"][key] or 0 for key, _ in radar_metrics]
            for player in selected_players
        }
        max_vals = [max(raw_values[p][i] for p in selected_players) or 1 for i in range(len(radar_metrics))]
        labels = [label for _, label in radar_metrics]

        fig = go.Figure()
        for player in selected_players:
            normalized = [v / m * 100 for v, m in zip(raw_values[player], max_vals)]
            fig.add_trace(go.Scatterpolar(
                r=normalized + [normalized[0]], theta=labels + [labels[0]],
                fill="toself", name=player, line_color=colors[player],
            ))
        fig.update_layout(
            polar=dict(radialaxis=dict(visible=False, range=[0, 100])),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

    with col2:
        section_header("Season-wise Runs", "Trend Comparison", "📈")
        season_frames = []
        for player in selected_players:
            trend = pa.batting_season_trend(deliveries, matches, player)
            if not trend.empty:
                season_frames.append(trend.assign(player=player))
        if not season_frames:
            empty_state("No season-wise data available.")
        else:
            combined = pd.concat(season_frames, ignore_index=True)
            fig = px.bar(
                combined, x="season", y="runs", color="player", barmode="group",
                color_discrete_map=colors, labels={"season": "Season", "runs": "Runs"},
            )
            fig.update_layout(xaxis=dict(type="category"))
            st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

    spacer()

    col3, col4 = st.columns(2)
    with col3:
        section_header("Runs by Match Phase", "Powerplay / Middle / Death", "⚡")
        phase_frames = []
        for player in selected_players:
            split = pa.batting_phase_split(deliveries, player)
            if not split.empty:
                phase_frames.append(split.assign(player=player))
        if not phase_frames:
            empty_state("No phase data available.")
        else:
            combined = pd.concat(phase_frames, ignore_index=True)
            fig = px.bar(
                combined, x="phase", y="runs", color="player", barmode="group",
                color_discrete_map=colors, labels={"phase": "", "runs": "Runs"},
            )
            st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

    with col4:
        section_header("Bowling Profile", "Normalized Comparison", "🎳")
        bowlers = [p for p in selected_players if (profiles[p]["bowling"]["wickets"] or 0) > 0]
        if not bowlers:
            empty_state("None of the selected players have meaningful bowling data.")
        else:
            bowl_metrics = [
                ("wickets", "Wickets", True), ("economy", "Economy", False),
                ("bowling_average", "Average", False), ("bowling_strike_rate", "Strike Rate", False),
            ]
            labels = [label for _, label, _ in bowl_metrics]
            raw = {p: [profiles[p]["bowling"][key] or 0 for key, _, _ in bowl_metrics] for p in bowlers}

            fig = go.Figure()
            for i, (key, label, higher_better) in enumerate(bowl_metrics):
                values = [raw[p][i] for p in bowlers]
                if not higher_better:
                    values = [1 / v if v > 0 else 0 for v in values]
                max_v = max(values) or 1
                for j, p in enumerate(bowlers):
                    raw[p][i] = values[j] / max_v * 100

            for player in bowlers:
                normalized = raw[player]
                fig.add_trace(go.Scatterpolar(
                    r=normalized + [normalized[0]], theta=labels + [labels[0]],
                    fill="toself", name=player, line_color=colors[player],
                ))
            fig.update_layout(
                polar=dict(radialaxis=dict(visible=False, range=[0, 100])),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

    spacer()
    insight_card(
        "Player Matchup Summary",
        f"A direct comparison of {', '.join(selected_players)} across the selected season scope. "
        "Radar charts normalize each metric to the best value among the compared players -- "
        "the outer edge is always the strongest performer for that metric.",
        icon="🔍", variant="info",
    )

# ──────────────────────────────────────────────────────────────
# Team vs Team
# ──────────────────────────────────────────────────────────────

else:
    teams_list = sorted(set(matches_raw["team1"].dropna()) | set(matches_raw["team2"].dropna()))
    with st.sidebar:
        team_a = st.selectbox("Team A", teams_list, index=0, key="cmp_team_a")
        default_b_idx = 1 if len(teams_list) > 1 else 0
        team_b = st.selectbox("Team B", teams_list, index=default_b_idx, key="cmp_team_b")

    hero_banner("Team Comparison", f"Comparing {team_a} and {team_b}", "Comparison")

    if team_a == team_b:
        st.warning("Select two different teams to compare.")
        st.stop()

    record_a = ta.team_record(matches, team_a)
    record_b = ta.team_record(matches, team_b)

    section_header("Season Record", f"Season View: {selected_season}", "📊")
    rows = [
        ("Matches Played", "matches", 0), ("Wins", "wins", 0), ("Losses", "losses", 0),
        ("Win %", "win_pct", None), ("No Results", "no_results", 0),
    ]
    table = pd.DataFrame({
        "Metric": [label for label, _, _ in rows],
        team_a: [format_percent(record_a["win_pct"]) if key == "win_pct" else format_number(record_a[key], nd or 0)
                 for label, key, nd in rows],
        team_b: [format_percent(record_b["win_pct"]) if key == "win_pct" else format_number(record_b[key], nd or 0)
                 for label, key, nd in rows],
    })
    st.dataframe(table, use_container_width=True, hide_index=True)

    spacer()

    section_header("Head-to-Head Record", "Matches Between These Two Teams", "⚔️")
    h2h_a = ta.head_to_head(matches, team_a)
    h2h_row = h2h_a[h2h_a["opponent"] == team_b]

    col1, col2 = st.columns(2)
    with col1:
        if h2h_row.empty:
            empty_state(f"No head-to-head matches found between {team_a} and {team_b}.")
        else:
            r = h2h_row.iloc[0]
            wins_a, wins_b = int(r["wins"]), int(r["losses"])
            no_result = int(r["no_results"])
            pie_df = pd.DataFrame({
                "Result": [f"{team_a} Wins", f"{team_b} Wins", "No Result"],
                "Count": [wins_a, wins_b, no_result],
            })
            pie_df = pie_df[pie_df["Count"] > 0]
            fig = px.pie(
                pie_df, values="Count", names="Result", hole=0.5, color="Result",
                color_discrete_map={f"{team_a} Wins": PRIMARY, f"{team_b} Wins": ACCENT, "No Result": SECONDARY},
            )
            st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

    with col2:
        season_a = ta.team_season_record(matches, team_a).assign(team=team_a)
        season_b = ta.team_season_record(matches, team_b).assign(team=team_b)
        combined = pd.concat([season_a, season_b], ignore_index=True)
        if combined.empty:
            empty_state("No season win data found.")
        else:
            fig = px.line(
                combined, x="season", y="wins", color="team", markers=True,
                color_discrete_map={team_a: PRIMARY, team_b: ACCENT},
                labels={"season": "Season", "wins": "Wins"},
            )
            fig.update_layout(xaxis=dict(type="category"))
            st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

    spacer()
    section_header("Win % Trend by Season", "", "📈")
    trend_a = ta.team_season_record(matches, team_a).assign(team=team_a)
    trend_b = ta.team_season_record(matches, team_b).assign(team=team_b)
    trend = pd.concat([trend_a, trend_b], ignore_index=True).dropna(subset=["win_pct"])
    if trend.empty:
        empty_state("No season win-percentage data found.")
    else:
        fig = px.line(
            trend, x="season", y="win_pct", color="team", markers=True,
            color_discrete_map={team_a: PRIMARY, team_b: ACCENT},
            labels={"season": "Season", "win_pct": "Win %"},
        )
        fig.update_layout(yaxis=dict(range=[0, 100]), xaxis=dict(type="category"))
        st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

    spacer()
    insight_card(
        "Comparison Summary",
        f"A head-to-head analysis between <b>{team_a}</b> and <b>{team_b}</b> for the selected season scope. "
        "Use the head-to-head record and season trends to understand their relative performance.",
        icon="📊", variant="info",
    )

page_footer("CPIS &nbsp;·&nbsp; Comparison Intelligence &nbsp;·&nbsp; Powered by Cricsheet Engine")
