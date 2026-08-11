import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import textwrap

from utils.data_loader import load_data
from src.visualizations.theme import (
    PRIMARY, SECONDARY, ACCENT, SUCCESS, WARNING, DANGER,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_MUTED, BORDER,
    CARD, SURFACE, PALETTE, BACKGROUND, SHADOW, FONT_FAMILY,
    inject_css, apply_chart_theme
)
from src.visualizations.cards import hero_banner, metric_card, insight_card

st.set_page_config(page_title="Venue Analytics - CPIS", page_icon="🏟️", layout="wide")
st.markdown(inject_css(), unsafe_allow_html=True)

data = load_data()
matches = data.get('matches', pd.DataFrame())
deliveries = data.get('deliveries', pd.DataFrame())
venues_df = data.get('venues', pd.DataFrame())

if matches.empty or venues_df.empty:
    st.warning("Insufficient data to load the Venue Analytics page.")
    st.stop()

# Sidebar
with st.sidebar:
    st.markdown(textwrap.dedent(f"""
        <div style="padding: 1rem 0; text-align: center; border-bottom: 1px solid {BORDER}; margin-bottom: 1rem;">
            <h2 style="color: {PRIMARY}; margin: 0; font-weight: 700; letter-spacing: 1px;">CPIS</h2>
            <p style="color: {TEXT_MUTED}; font-size: 0.8rem; margin: 0; text-transform: uppercase; letter-spacing: 0.5px;">Cricket Performance Intelligence</p>
        </div>
    """), unsafe_allow_html=True)
    
    st.subheader("Filters")
    
    venue_list = sorted(venues_df['venue'].dropna().unique().tolist())
    if not venue_list:
        venue_list = sorted(matches['venue'].dropna().unique().tolist())
        
    selected_venue = st.selectbox("Select Venue", venue_list)
    
    seasons = ["All Seasons"] + sorted(matches['season'].dropna().unique().tolist(), reverse=True)
    selected_season = st.selectbox("Select Season", seasons)

# Filtering logic
matches_v = matches[matches['venue'] == selected_venue].copy()
if selected_season != "All Seasons":
    matches_v = matches_v[matches_v['season'] == selected_season]

v_stat = venues_df[venues_df['venue'] == selected_venue]
if v_stat.empty:
    st.warning(f"No aggregated stats available for {selected_venue}.")
    v_stat = pd.DataFrame([{
        'matches_played': len(matches_v),
        'average_runs_per_innings': 0,
        'highest_team_score': 0,
        'lowest_team_score': 0,
        'dot_ball_percentage': 0,
        'boundary_percentage': 0
    }])
    
v_stat_row = v_stat.iloc[0]

# Merge deliveries if venue/season not present
if not deliveries.empty:
    if 'venue' not in deliveries.columns or 'season' not in deliveries.columns:
        deliveries_merged = deliveries.merge(matches[['match_id', 'venue', 'season']], on='match_id', how='left')
    else:
        deliveries_merged = deliveries.copy()
        
    del_v = deliveries_merged[deliveries_merged['venue'] == selected_venue]
    if selected_season != "All Seasons":
        del_v = del_v[del_v['season'] == selected_season]
else:
    del_v = pd.DataFrame()

# Hero Section
hero_banner(
    title=selected_venue,
    subtitle="Venue Intelligence · Pitch Analytics",
    tag="Venue Profile"
)

# KPI Strip
col1, col2, col3, col4, col5, col6 = st.columns(6)

with col1:
    st.markdown(metric_card(
        title="Matches Played",
        value=f"{int(v_stat_row.get('matches_played', len(matches_v)))}",
        icon="🏟️"
    ), unsafe_allow_html=True)
    
with col2:
    val = v_stat_row.get('average_runs_per_innings', 0)
    st.markdown(metric_card(
        title="Avg Score",
        value=f"{val:.1f}" if pd.notna(val) else "N/A",
        icon="📈"
    ), unsafe_allow_html=True)
    
with col3:
    val = v_stat_row.get('highest_team_score', 0)
    st.markdown(metric_card(
        title="Highest Score",
        value=f"{int(val)}" if pd.notna(val) else "N/A",
        icon="🔥"
    ), unsafe_allow_html=True)

with col4:
    val = v_stat_row.get('lowest_team_score', 0)
    st.markdown(metric_card(
        title="Lowest Score",
        value=f"{int(val)}" if pd.notna(val) else "N/A",
        icon="📉"
    ), unsafe_allow_html=True)

with col5:
    val = v_stat_row.get('dot_ball_percentage', 0)
    st.markdown(metric_card(
        title="Dot Ball %",
        value=f"{val:.1f}%" if pd.notna(val) else "N/A",
        icon="🎯"
    ), unsafe_allow_html=True)

with col6:
    val = v_stat_row.get('boundary_percentage', 0)
    st.markdown(metric_card(
        title="Boundary %",
        value=f"{val:.1f}%" if pd.notna(val) else "N/A",
        icon="⚔️"
    ), unsafe_allow_html=True)
    
st.markdown("<br>", unsafe_allow_html=True)

# Section 1: Bat First vs Chase Analysis
st.markdown(f"<h3 style='color: {TEXT_PRIMARY};'>Bat First vs Chase Analysis</h3>", unsafe_allow_html=True)

bat_first_wins = v_stat_row.get('bat_first_wins', 0)
chase_wins = v_stat_row.get('chase_wins', 0)

if (pd.isna(bat_first_wins) or bat_first_wins == 0) and (pd.isna(chase_wins) or chase_wins == 0):
    # Calculate from matches_v using win_by_runs and win_by_wickets
    if not matches_v.empty:
        bat_first_wins = len(matches_v[matches_v['win_by_runs'] > 0])
        chase_wins = len(matches_v[matches_v['win_by_wickets'] > 0])
    else:
        bat_first_wins = 0
        chase_wins = 0

total_wins = bat_first_wins + chase_wins
bat_first_pct = (bat_first_wins / total_wins * 100) if total_wins > 0 else 0
chase_pct = (chase_wins / total_wins * 100) if total_wins > 0 else 0

col1, col2, col3 = st.columns([1, 1, 2])

with col1:
    st.markdown(metric_card(
        title="Batting First Wins",
        value=f"{int(bat_first_wins)}",
        icon="🏏",
        subtitle=f"{bat_first_pct:.1f}% Win Rate"
    ), unsafe_allow_html=True)
    
with col2:
    st.markdown(metric_card(
        title="Chasing Wins",
        value=f"{int(chase_wins)}",
        icon="🏃",
        subtitle=f"{chase_pct:.1f}% Win Rate"
    ), unsafe_allow_html=True)

with col3:
    if total_wins > 0:
        fig_toss = go.Figure(data=[go.Pie(
            labels=['Batting First', 'Chasing'],
            values=[bat_first_wins, chase_wins],
            hole=0.6,
            marker_colors=[PRIMARY, ACCENT],
            textinfo='label+percent'
        )])
        fig_toss.update_layout(
            margin=dict(t=20, b=20, l=20, r=20),
            showlegend=False,
            height=200
        )
        apply_chart_theme(fig_toss)
        st.plotly_chart(fig_toss, use_container_width=True)
    else:
        st.info("Not enough match data for win splits.")

st.markdown("<br>", unsafe_allow_html=True)

# Section 2: Scoring Profile
st.markdown(f"<h3 style='color: {TEXT_PRIMARY};'>Scoring Profile</h3>", unsafe_allow_html=True)
col1, col2 = st.columns(2)

with col1:
    avg_score = v_stat_row.get('average_runs_per_innings', 0)
    st.markdown(insight_card(
        title="Average Score Context",
        body=f"The average first innings score at {selected_venue} is **{avg_score:.1f}** runs. Assess pitch condition reports before matching this par score.",
        icon="📊",
        variant="info"
    ), unsafe_allow_html=True)
    
    # Show trend if available
    if not del_v.empty and 'match_id' in del_v.columns and 'total_runs' in del_v.columns:
        innings_totals = del_v.groupby(['match_id', 'inning'])['total_runs'].sum().reset_index()
        fig_dist = px.histogram(innings_totals, x="total_runs", nbins=15, 
                               title="Distribution of Innings Totals",
                               color_discrete_sequence=[PRIMARY])
        apply_chart_theme(fig_dist)
        st.plotly_chart(fig_dist, use_container_width=True)

with col2:
    fours = v_stat_row.get('total_fours', 0)
    sixes = v_stat_row.get('total_sixes', 0)
    
    if fours > 0 or sixes > 0:
        fig_bound = go.Figure(data=[go.Pie(
            labels=['Fours', 'Sixes'],
            values=[fours, sixes],
            hole=0.4,
            marker_colors=[ACCENT, SECONDARY],
            textinfo='label+percent'
        )])
        fig_bound.update_layout(
            title="Boundary Distribution",
            margin=dict(t=40, b=20, l=20, r=20)
        )
        apply_chart_theme(fig_bound)
        st.plotly_chart(fig_bound, use_container_width=True)
    else:
        st.info("Boundary data not available.")

st.markdown("<br>", unsafe_allow_html=True)

# Section 3: Seasonal Distribution
st.markdown(f"<h3 style='color: {TEXT_PRIMARY};'>Seasonal Distribution</h3>", unsafe_allow_html=True)
if not matches_v.empty:
    season_counts = matches_v['season'].value_counts().reset_index()
    season_counts.columns = ['Season', 'Matches']
    season_counts = season_counts.sort_values('Season')
    
    fig_season = px.bar(season_counts, x="Season", y="Matches", 
                        title="Matches Played per Season",
                        color_discrete_sequence=[PRIMARY])
    apply_chart_theme(fig_season)
    st.plotly_chart(fig_season, use_container_width=True)
else:
    st.info("No matches found.")

st.markdown("<br>", unsafe_allow_html=True)

# Section 4 & 5: Top Performers at Venue
col1, col2 = st.columns(2)

with col1:
    st.markdown(f"<h3 style='color: {TEXT_PRIMARY};'>Top Scorers</h3>", unsafe_allow_html=True)
    if not del_v.empty and 'batter' in del_v.columns and 'batter_runs' in del_v.columns:
        top_batters = del_v.groupby('batter')['batter_runs'].sum().reset_index()
        top_batters = top_batters.sort_values('batter_runs', ascending=False).head(10)
        
        fig_batters = px.bar(top_batters, x='batter_runs', y='batter', orientation='h',
                            color_discrete_sequence=[SECONDARY])
        fig_batters.update_layout(yaxis={'categoryorder': 'total ascending'}, margin=dict(l=0, r=0, t=30, b=0))
        apply_chart_theme(fig_batters)
        st.plotly_chart(fig_batters, use_container_width=True)
    else:
        st.info("No batter data available.")

with col2:
    st.markdown(f"<h3 style='color: {TEXT_PRIMARY};'>Top Wicket Takers</h3>", unsafe_allow_html=True)
    if not del_v.empty and 'bowler' in del_v.columns and 'is_wicket' in del_v.columns:
        valid_dismissals = ~del_v['dismissal_kind'].isin(['run out', 'retired hurt', 'obstructing the field'])
        wickets_df = del_v[ (del_v['is_wicket'] == 1) & valid_dismissals ]
        
        top_bowlers = wickets_df.groupby('bowler')['is_wicket'].sum().reset_index()
        top_bowlers.rename(columns={'is_wicket': 'wickets'}, inplace=True)
        top_bowlers = top_bowlers.sort_values('wickets', ascending=False).head(10)
        
        fig_bowlers = px.bar(top_bowlers, x='wickets', y='bowler', orientation='h',
                            color_discrete_sequence=[ACCENT])
        fig_bowlers.update_layout(yaxis={'categoryorder': 'total ascending'}, margin=dict(l=0, r=0, t=30, b=0))
        apply_chart_theme(fig_bowlers)
        st.plotly_chart(fig_bowlers, use_container_width=True)
    else:
        st.info("No bowler data available.")

st.markdown("<br>", unsafe_allow_html=True)

# Section 6: Economy at Venue by Phase
st.markdown(f"<h3 style='color: {TEXT_PRIMARY};'>Economy at Venue by Phase</h3>", unsafe_allow_html=True)
if not del_v.empty and 'phase' in del_v.columns and 'total_runs' in del_v.columns and 'is_legal_delivery' in del_v.columns:
    phase_stats = del_v.groupby('phase').agg(
        runs=('total_runs', 'sum'),
        legal_balls=('is_legal_delivery', 'sum')
    ).reset_index()
    
    phase_stats = phase_stats[phase_stats['legal_balls'] > 0]
    phase_stats['economy'] = (phase_stats['runs'] * 6) / phase_stats['legal_balls']
    
    # Sort phases logically if possible
    phase_order = ['Powerplay', 'Middle Overs', 'Death Overs']
    phase_stats['phase'] = pd.Categorical(phase_stats['phase'], categories=phase_order, ordered=True)
    phase_stats = phase_stats.sort_values('phase')
    
    fig_phase = px.bar(phase_stats, x='phase', y='economy', text=phase_stats['economy'].apply(lambda x: f"{x:.1f}"),
                      color='phase', color_discrete_sequence=PALETTE)
    fig_phase.update_traces(textposition='outside')
    fig_phase.update_layout(showlegend=False)
    apply_chart_theme(fig_phase)
    st.plotly_chart(fig_phase, use_container_width=True)
else:
    st.info("Phase data not available.")

st.markdown("<br>", unsafe_allow_html=True)

# Match History table
st.markdown(f"<h3 style='color: {TEXT_PRIMARY};'>Recent Matches History</h3>", unsafe_allow_html=True)
if not matches_v.empty:
    history_cols = ['date', 'team1', 'team2', 'toss_decision', 'winner', 'result_margin', 'player_of_match']
    available_cols = [c for c in history_cols if c in matches_v.columns]
    
    if 'date' in available_cols:
        matches_v = matches_v.sort_values('date', ascending=False)
        
    recent_matches = matches_v[available_cols].head(20)
    st.dataframe(recent_matches, use_container_width=True, hide_index=True)
else:
    st.info("No match history available.")
