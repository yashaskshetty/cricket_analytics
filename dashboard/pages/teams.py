import textwrap
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from utils.data_loader import load_data
from src.visualizations.theme import (
    PRIMARY, SECONDARY, ACCENT, SUCCESS, WARNING, DANGER,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_MUTED, BORDER, CARD, SURFACE,
    PALETTE, BACKGROUND, SHADOW, FONT_FAMILY, apply_chart_theme
)
from src.visualizations.cards import hero_banner, metric_card, insight_card

def inject_css():
    return f"""
    <style>
    /* Theme specific CSS */
    .stApp {{
        background-color: {BACKGROUND};
        font-family: {FONT_FAMILY};
    }}
    </style>
    """

# Page Configuration
st.set_page_config(page_title="Team Analytics - CPIS", layout="wide", initial_sidebar_state="expanded")
st.markdown(inject_css(), unsafe_allow_html=True)

# Load Data
data = load_data()
matches_df = data.get("matches", pd.DataFrame())
deliveries_df = data.get("deliveries", pd.DataFrame())
team_stats_df = data.get("team_stats", pd.DataFrame())

if matches_df.empty:
    st.error("No match data available.")
    st.stop()

if team_stats_df.empty:
    st.warning("Team stats data not available.")

# Sidebar setup
with st.sidebar:
    st.markdown(textwrap.dedent(f"""
        <div style="text-align: center; padding: 1rem 0;">
            <h1 style="color: {PRIMARY}; margin: 0; font-size: 24px; font-weight: 800; letter-spacing: -1px;">
                CPIS<span style="color: {ACCENT};">.</span>
            </h1>
            <p style="color: {TEXT_MUTED}; font-size: 12px; font-weight: 500; margin: 0;">
                CRICKET PERFORMANCE INTELLIGENCE SYSTEM
            </p>
        </div>
        <hr style="border-color: {BORDER}; margin: 1rem 0;">
    """), unsafe_allow_html=True)
    
    # Team Selection
    teams = sorted(matches_df['team1'].dropna().unique().tolist() + matches_df['team2'].dropna().unique().tolist())
    teams = sorted(list(set(teams)))
    if not team_stats_df.empty and 'team' in team_stats_df.columns:
        teams = sorted(team_stats_df['team'].dropna().unique())
        
    selected_team = st.selectbox("Select Team", teams)
    
    # Season Selection
    seasons = ["All Seasons"] + sorted([str(s) for s in matches_df['season'].dropna().unique()], reverse=True)
    selected_season = st.selectbox("Select Season", seasons)

# Filtering Matches
filtered_matches = matches_df[
    (matches_df['team1'] == selected_team) | (matches_df['team2'] == selected_team)
].copy()

if selected_season != "All Seasons":
    filtered_matches = filtered_matches[filtered_matches['season'].astype(str) == selected_season]

# Helper to get opponent
def get_opponent(row):
    return row['team2'] if row['team1'] == selected_team else row['team1']

if not filtered_matches.empty:
    filtered_matches['opponent'] = filtered_matches.apply(get_opponent, axis=1)

# Filtering Deliveries
filtered_deliveries = pd.DataFrame()
if not deliveries_df.empty:
    match_cols = ['match_id', 'season', 'team1', 'team2']
    # Merge matches with deliveries to get match context (season, team1, team2)
    del_merged = deliveries_df.merge(matches_df[match_cols], on='match_id', how='left')
    
    def get_bowling_team(row):
        if row['batting_team'] == row['team1']:
            return row['team2']
        return row['team1']
        
    del_merged['bowling_team'] = del_merged.apply(get_bowling_team, axis=1)
    
    # Filter by selected team globally for deliveries
    team_del = del_merged[
        (del_merged['batting_team'] == selected_team) | (del_merged['bowling_team'] == selected_team)
    ].copy()
    
    if selected_season != "All Seasons":
        team_del = team_del[team_del['season'].astype(str) == selected_season]
        
    filtered_deliveries = team_del

# Hero Banner
st.markdown(hero_banner(
    title=selected_team,
    subtitle="Team Intelligence · Win/Loss Analysis · IPL 2008–2026",
    tag="Team Profile"
), unsafe_allow_html=True)

# KPI Strip Logic
matches_played = len(filtered_matches)
wins = 0
losses = 0
no_results = 0
win_pct = 0.0
titles_seasons_played = 0

if matches_played > 0:
    wins = len(filtered_matches[filtered_matches['winner'] == selected_team])
    no_results = len(filtered_matches[filtered_matches['result'] == 'no result'])
    losses = matches_played - wins - no_results
    win_pct = (wins / (matches_played - no_results) * 100) if (matches_played - no_results) > 0 else 0.0
    titles_seasons_played = filtered_matches['season'].nunique()

c1, c2, c3, c4, c5, c6 = st.columns(6)
with c1: st.markdown(metric_card("Matches Played", f"{matches_played}", "🏏", ""), unsafe_allow_html=True)
with c2: st.markdown(metric_card("Wins", f"{wins}", "🏆", ""), unsafe_allow_html=True)
with c3: st.markdown(metric_card("Losses", f"{losses}", "📉", ""), unsafe_allow_html=True)
with c4: st.markdown(metric_card("Win %", f"{win_pct:.1f}%", "⚡", ""), unsafe_allow_html=True)
with c5: st.markdown(metric_card("No Results", f"{no_results}", "➖", ""), unsafe_allow_html=True)
with c6: st.markdown(metric_card("Seasons Played", f"{titles_seasons_played}", "📅", ""), unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

if filtered_matches.empty:
    st.info("No match records found for the selected criteria.")
    st.stop()

# Section 1: Season Performance — Wins Per Season
st.markdown("### Season Performance — Wins Per Season")
season_wins = filtered_matches[filtered_matches['winner'] == selected_team].groupby('season').size().reset_index(name='wins')
if not season_wins.empty:
    season_wins['season'] = season_wins['season'].astype(str)
    fig1 = px.bar(
        season_wins, x='season', y='wins', 
        title=f"{selected_team} — Wins Per Season",
        color='wins', color_continuous_scale=px.colors.sequential.Blues
    )
    apply_chart_theme(fig1)
    st.plotly_chart(fig1, use_container_width=True)
else:
    st.info("No win data available for this selection.")

st.markdown("<hr style='opacity: 0.2;'>", unsafe_allow_html=True)

# Section 2: Win % Trend & Toss Impact
c1, c2 = st.columns(2)
with c1:
    st.markdown("### Win % Trend by Season")
    season_stats = filtered_matches.groupby('season').agg(
        matches=('match_id', 'count'),
        wins=('winner', lambda x: (x == selected_team).sum()),
        no_res=('result', lambda x: (x == 'no result').sum())
    ).reset_index()
    
    if not season_stats.empty:
        season_stats['valid_matches'] = season_stats['matches'] - season_stats['no_res']
        season_stats['win_pct'] = np.where(
            season_stats['valid_matches'] > 0, 
            (season_stats['wins'] / season_stats['valid_matches']) * 100, 
            0
        )
        season_stats['season'] = season_stats['season'].astype(str)
        fig2 = px.line(season_stats, x='season', y='win_pct', markers=True)
        fig2.update_traces(line_color=PRIMARY)
        apply_chart_theme(fig2)
        st.plotly_chart(fig2, use_container_width=True)

with c2:
    st.markdown("### Toss Impact on Match Outcome")
    toss_won = filtered_matches[filtered_matches['toss_winner'] == selected_team]
    toss_lost = filtered_matches[filtered_matches['toss_winner'] != selected_team]
    
    toss_won_wins = (toss_won['winner'] == selected_team).sum()
    toss_lost_wins = (toss_lost['winner'] == selected_team).sum()
    
    toss_data = pd.DataFrame({
        'Scenario': ['Won Toss', 'Lost Toss'],
        'Total Matches': [len(toss_won), len(toss_lost)],
        'Wins': [toss_won_wins, toss_lost_wins]
    })
    
    if toss_data['Total Matches'].sum() > 0:
        fig_toss = go.Figure(data=[
            go.Bar(name='Total Matches', x=toss_data['Scenario'], y=toss_data['Total Matches'], marker_color=TEXT_MUTED),
            go.Bar(name='Wins', x=toss_data['Scenario'], y=toss_data['Wins'], marker_color=SUCCESS)
        ])
        fig_toss.update_layout(barmode='group')
        apply_chart_theme(fig_toss)
        st.plotly_chart(fig_toss, use_container_width=True)
    else:
        st.info("No toss data available.")

st.markdown("<hr style='opacity: 0.2;'>", unsafe_allow_html=True)

# Section 3: Head-to-Head Performance
st.markdown("### Head-to-Head Performance")
h2h = filtered_matches.groupby('opponent').agg(
    matches=('match_id', 'count'),
    wins=('winner', lambda x: (x == selected_team).sum()),
    losses=('winner', lambda x: (x != selected_team).sum()) # Note: simplified, includes ties/no result as loss for now.
).reset_index()

# Fix true losses
h2h['no_results'] = filtered_matches.groupby('opponent').apply(lambda x: (x['result'] == 'no result').sum()).values
h2h['losses'] = h2h['matches'] - h2h['wins'] - h2h['no_results']

h2h['win_pct'] = np.where(
    (h2h['matches'] - h2h['no_results']) > 0,
    (h2h['wins'] / (h2h['matches'] - h2h['no_results'])) * 100,
    0
)
h2h = h2h.sort_values('win_pct', ascending=False)

h2h_c1, h2h_c2 = st.columns([1, 1])
with h2h_c1:
    h2h_display = h2h[['opponent', 'matches', 'wins', 'losses', 'win_pct']].rename(
        columns={'opponent': 'Opponent', 'matches': 'Matches', 'wins': 'Wins', 'losses': 'Losses', 'win_pct': 'Win %'}
    )
    st.dataframe(h2h_display.style.format({'Win %': '{:.1f}%'}), use_container_width=True, hide_index=True)
with h2h_c2:
    fig3 = px.bar(
        h2h, y='opponent', x='win_pct', orientation='h', 
        color='win_pct', color_continuous_scale=px.colors.sequential.Viridis
    )
    fig3.update_layout(yaxis={'categoryorder': 'total ascending'}, yaxis_title="Opponent", xaxis_title="Win Percentage")
    apply_chart_theme(fig3)
    st.plotly_chart(fig3, use_container_width=True)

st.markdown("<hr style='opacity: 0.2;'>", unsafe_allow_html=True)

# Section 4 & 5: Batting and Bowling Performance by Season
if not filtered_deliveries.empty:
    st.markdown("### Batting Performance by Season")
    batting_del = filtered_deliveries[filtered_deliveries['batting_team'] == selected_team]
    if not batting_del.empty:
        # Some deliveries files use 'is_boundary', others use similar flags. 
        # Fallbacks:
        runs_col = 'batter_runs' if 'batter_runs' in batting_del.columns else 'runs_off_bat'
        boundary_col = 'is_boundary' if 'is_boundary' in batting_del.columns else None
        
        bat_season = batting_del.groupby('season').agg(
            runs=(runs_col, 'sum'),
            balls=('ball', 'count')
        )
        if boundary_col:
            bat_season['boundaries'] = batting_del.groupby('season')[boundary_col].sum()
        bat_season = bat_season.reset_index()
        
        bat_season['sr'] = np.where(bat_season['balls'] > 0, (bat_season['runs'] / bat_season['balls']) * 100, 0)
        bat_season['season'] = bat_season['season'].astype(str)
        
        fig_bat = make_subplots(specs=[[{"secondary_y": True}]])
        fig_bat.add_trace(go.Bar(x=bat_season['season'], y=bat_season['runs'], name="Total Runs", marker_color=PRIMARY), secondary_y=False)
        fig_bat.add_trace(go.Scatter(x=bat_season['season'], y=bat_season['sr'], name="Avg Strike Rate", mode="lines+markers", line=dict(color=ACCENT)), secondary_y=True)
        
        fig_bat.update_layout(yaxis_title="Total Runs", yaxis2_title="Strike Rate")
        apply_chart_theme(fig_bat)
        st.plotly_chart(fig_bat, use_container_width=True)

    st.markdown("<hr style='opacity: 0.2;'>", unsafe_allow_html=True)
    st.markdown("### Bowling Performance by Season")
    bowling_del = filtered_deliveries[filtered_deliveries['bowling_team'] == selected_team]
    if not bowling_del.empty:
        wicket_col = 'is_wicket' if 'is_wicket' in bowling_del.columns else 'wicket'
        runs_conceded_col = 'total_runs'
        
        legal_col = 'is_legal_delivery'
        if 'is_legal_delivery' not in bowling_del.columns:
            if 'legal_delivery' in bowling_del.columns:
                legal_col = 'legal_delivery'
            else:
                legal_col = None
        
        if legal_col:
            bowl_season = bowling_del.groupby('season').agg(
                wickets=(wicket_col, 'sum'),
                runs_conceded=(runs_conceded_col, 'sum'),
                legal_balls=(legal_col, 'sum')
            ).reset_index()
            bowl_season['overs'] = bowl_season['legal_balls'] / 6
        else:
            bowl_season = bowling_del.groupby('season').agg(
                wickets=(wicket_col, 'sum'),
                runs_conceded=(runs_conceded_col, 'sum'),
                balls=('ball', 'count')
            ).reset_index()
            bowl_season['overs'] = bowl_season['balls'] / 6
            
        bowl_season['economy'] = np.where(bowl_season['overs'] > 0, bowl_season['runs_conceded'] / bowl_season['overs'], 0)
        bowl_season['season'] = bowl_season['season'].astype(str)
        
        fig_bowl = make_subplots(specs=[[{"secondary_y": True}]])
        fig_bowl.add_trace(go.Bar(x=bowl_season['season'], y=bowl_season['wickets'], name="Wickets", marker_color=SECONDARY), secondary_y=False)
        fig_bowl.add_trace(go.Scatter(x=bowl_season['season'], y=bowl_season['economy'], name="Economy Rate", mode="lines+markers", line=dict(color=WARNING)), secondary_y=True)
        
        fig_bowl.update_layout(yaxis_title="Wickets", yaxis2_title="Economy Rate")
        apply_chart_theme(fig_bowl)
        st.plotly_chart(fig_bowl, use_container_width=True)

st.markdown("<hr style='opacity: 0.2;'>", unsafe_allow_html=True)

# Match Log Table
st.markdown("### Recent Match Log")
match_log = filtered_matches.sort_values('date', ascending=False).head(20).copy()

def get_match_result(row):
    if row['winner'] == selected_team: return "Won"
    elif row['result'] == 'no result': return "No Result"
    else: return "Lost"

match_log['Result'] = match_log.apply(get_match_result, axis=1)

display_cols = {
    'date': 'Date',
    'opponent': 'Opponent',
    'venue': 'Venue',
    'Result': 'Result',
    'result_margin': 'Margin',
    'toss_winner': 'Toss Winner',
    'toss_decision': 'Toss Decision',
    'player_of_match': 'POTM'
}

match_log = match_log[list(display_cols.keys())].rename(columns=display_cols)
st.dataframe(match_log, use_container_width=True, hide_index=True)

st.markdown("<br>", unsafe_allow_html=True)
st.markdown(insight_card(
    "Team Assessment",
    f"**{selected_team}** has an overall win rate of **{win_pct:.1f}%** in the selected timeframe. Analyze the historical trends and head-to-head match-ups to derive actionable team strategies.",
    "💡",
    "primary"
), unsafe_allow_html=True)
