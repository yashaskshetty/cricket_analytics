import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import textwrap
import numpy as np

# Use absolute imports or adjust according to the structure
from src.visualizations.theme import (
    inject_css, apply_chart_theme, PRIMARY, SECONDARY, ACCENT, 
    SURFACE, TEXT_PRIMARY, TEXT_SECONDARY, SUCCESS, WARNING, DANGER,
    PALETTE
)
from src.visualizations.cards import hero_banner, metric_card, insight_card
from utils.data_loader import load_data

st.set_page_config(page_title="Comparison Analytics | CPIS", layout="wide")
st.markdown(inject_css(), unsafe_allow_html=True)

# Load data
data = load_data()
deliveries = data.get('deliveries', pd.DataFrame())
matches = data.get('matches', pd.DataFrame())
player_stats = data.get('players', pd.DataFrame())
team_stats = data.get('teams', pd.DataFrame())

# ----------------- SIDEBAR -----------------
with st.sidebar:
    st.markdown(textwrap.dedent(f"""
        <div style="text-align: center; margin-bottom: 2rem;">
            <h2 style="margin-bottom: 0; color: {PRIMARY};">CPIS</h2>
            <p style="color: #64748B; font-size: 0.9rem;">Comparison Analytics</p>
        </div>
    """), unsafe_allow_html=True)

    mode = st.radio("Comparison Mode", ["Player vs Player", "Team vs Team"])
    
    season_list = ["All Seasons"]
    if not matches.empty and 'season' in matches.columns:
        season_list += sorted(matches['season'].dropna().unique().tolist())
    
    if mode == "Player vs Player":
        players = []
        if not player_stats.empty and 'player' in player_stats.columns:
            players = sorted(player_stats['player'].dropna().unique().tolist())
        
        player_a = st.selectbox("Player A", players, index=0 if len(players) > 0 else None)
        player_b = st.selectbox("Player B", players, index=1 if len(players) > 1 else 0)
        
    else:
        teams = []
        if not team_stats.empty and 'team' in team_stats.columns:
            teams = sorted(team_stats['team'].dropna().unique().tolist())
            
        team_a = st.selectbox("Team A", teams, index=0 if len(teams) > 0 else None)
        team_b = st.selectbox("Team B", teams, index=1 if len(teams) > 1 else 0)

    selected_season = st.selectbox("Season", season_list)

# ----------------- HERO SECTION -----------------
subtitle = f"Comparing {player_a} and {player_b}" if mode == "Player vs Player" else f"Comparing {team_a} and {team_b}"
hero_banner(
    title="Head-to-Head Comparison",
    subtitle=subtitle,
    tag="Comparison"
)

# ----------------- HELPER FUNCTIONS -----------------
def get_better_color(val1, val2, higher_is_better=True):
    try:
        v1, v2 = float(val1), float(val2)
    except (ValueError, TypeError):
        return "", ""
    
    if v1 == v2:
        return "", ""
        
    if higher_is_better:
        return ("color: #00ffff;" if v1 > v2 else ""), ("color: #00ffff;" if v2 > v1 else "")
    else:
        return ("color: #00ffff;" if v1 < v2 else ""), ("color: #00ffff;" if v2 < v1 else "")

def format_metric(val):
    if pd.isna(val): return "0"
    if isinstance(val, (int, np.integer)): return str(val)
    return f"{val:.2f}" if val % 1 != 0 else str(int(val))

# Filter matches and deliveries for season if needed
filtered_matches = matches.copy()
if selected_season != "All Seasons" and not filtered_matches.empty:
    filtered_matches = filtered_matches[filtered_matches['season'] == selected_season]

filtered_deliveries = deliveries.copy()
if selected_season != "All Seasons" and not filtered_deliveries.empty and not matches.empty:
    # Need to get match_ids for the season to filter deliveries
    season_match_ids = filtered_matches['match_id'].unique()
    filtered_deliveries = filtered_deliveries[filtered_deliveries['match_id'].isin(season_match_ids)]


# ----------------- MAIN CONTENT -----------------
if mode == "Player vs Player":
    if not player_a or not player_b:
        st.warning("Please select both players.")
        st.stop()
        
    p1_stats = player_stats[player_stats['player'] == player_a].iloc[0] if not player_stats.empty and not player_stats[player_stats['player'] == player_a].empty else None
    p2_stats = player_stats[player_stats['player'] == player_b].iloc[0] if not player_stats.empty and not player_stats[player_stats['player'] == player_b].empty else None
    
    if p1_stats is None or p2_stats is None:
        st.warning("Could not load stats for selected players.")
        st.stop()

    st.markdown("### Career Statistics")
    
    metrics_to_compare = [
        ("Runs", 'runs', True),
        ("Innings", 'innings', True),
        ("Average", 'average', True),
        ("Strike Rate", 'strike_rate', True),
        ("Highest Score", 'highest_score', True),
        ("Fours", 'fours', True),
        ("Sixes", 'sixes', True),
        ("Fifties", 'fifties', True),
        ("Hundreds", 'hundreds', True),
        ("Wickets", 'wickets', True),
        ("Economy", 'economy', False),
        ("Bowling Average", 'bowling_average', False)
    ]
    
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"<h4 style='text-align:center; color: {PRIMARY}'>{player_a}</h4>", unsafe_allow_html=True)
    with c2:
        st.markdown(f"<h4 style='text-align:center; color: {ACCENT}'>{player_b}</h4>", unsafe_allow_html=True)
        
    for label, key, higher_better in metrics_to_compare:
        v1 = p1_stats.get(key, 0)
        v2 = p2_stats.get(key, 0)
        
        c1_style, c2_style = get_better_color(v1, v2, higher_better)
        
        col1, col2 = st.columns(2)
        with col1:
            subtitle_html = f"<span style='{c1_style}'>{label}</span>"
            metric_card(label, format_metric(v1), "🏏", subtitle_html)
        with col2:
            subtitle_html = f"<span style='{c2_style}'>{label}</span>"
            metric_card(label, format_metric(v2), "🏏", subtitle_html)
            
    st.markdown("<br>", unsafe_allow_html=True)
    
    # --- Chart 1: Batting KPI Radar Chart ---
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### Batting Profile (Normalized)")
        
        # Calculate normalized metrics (simple max normalization)
        radar_metrics = ['runs', 'average', 'strike_rate', 'fours', 'sixes']
        labels = ['Runs', 'Average', 'Strike Rate', 'Fours', 'Sixes']
        
        p1_vals = [float(p1_stats.get(m, 0)) for m in radar_metrics]
        p2_vals = [float(p2_stats.get(m, 0)) for m in radar_metrics]
        
        max_vals = [max(v1, v2) if max(v1, v2) > 0 else 1 for v1, v2 in zip(p1_vals, p2_vals)]
        
        p1_norm = [v / m * 100 for v, m in zip(p1_vals, max_vals)]
        p2_norm = [v / m * 100 for v, m in zip(p2_vals, max_vals)]
        
        fig = go.Figure()
        fig.add_trace(go.Scatterpolar(
            r=p1_norm + [p1_norm[0]],
            theta=labels + [labels[0]],
            fill='toself',
            name=player_a,
            line_color=PRIMARY
        ))
        fig.add_trace(go.Scatterpolar(
            r=p2_norm + [p2_norm[0]],
            theta=labels + [labels[0]],
            fill='toself',
            name=player_b,
            line_color=ACCENT
        ))
        fig.update_layout(
            polar=dict(radialaxis=dict(visible=False, range=[0, 100])),
            showlegend=True,
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        apply_chart_theme(fig)
        st.plotly_chart(fig, use_container_width=True)
        
    with col2:
        st.markdown("### Season-wise Runs Comparison")
        if not deliveries.empty and not matches.empty:
            merged = pd.merge(deliveries, matches[['match_id', 'season']], on='match_id', how='left')
            
            p_runs = merged[merged['batter'].isin([player_a, player_b])].groupby(['season', 'batter'])['batter_runs'].sum().reset_index()
            
            if not p_runs.empty:
                fig = px.bar(p_runs, x='season', y='batter_runs', color='batter', barmode='group',
                             color_discrete_map={player_a: PRIMARY, player_b: ACCENT})
                apply_chart_theme(fig)
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("No season runs data available.")
        else:
            st.info("Data not available.")
            
    # --- Chart 3: Phase Performance ---
    col3, col4 = st.columns(2)
    with col3:
        st.markdown("### Runs by Match Phase")
        if not filtered_deliveries.empty and 'phase' in filtered_deliveries.columns:
            phase_runs = filtered_deliveries[filtered_deliveries['batter'].isin([player_a, player_b])].groupby(['phase', 'batter'])['batter_runs'].sum().reset_index()
            
            if not phase_runs.empty:
                fig = px.bar(phase_runs, x='phase', y='batter_runs', color='batter', barmode='group',
                             color_discrete_map={player_a: PRIMARY, player_b: ACCENT})
                apply_chart_theme(fig)
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("No phase data available for selected players.")
        else:
            st.info("Phase data not available.")
            
    # --- Chart 4: Bowling Comparison ---
    with col4:
        st.markdown("### Bowling Profile (Normalized)")
        w1 = float(p1_stats.get('wickets', 0))
        w2 = float(p2_stats.get('wickets', 0))
        
        if w1 > 0 or w2 > 0:
            bowl_metrics = [('wickets', True), ('economy', False), ('bowling_average', False), ('bowling_strike_rate', False)]
            labels = ['Wickets', 'Economy', 'Average', 'Strike Rate']
            
            p1_vals = [float(p1_stats.get(m[0], 0)) for m in bowl_metrics]
            p2_vals = [float(p2_stats.get(m[0], 0)) for m in bowl_metrics]
            
            p1_norm = []
            p2_norm = []
            
            for i, (m, higher_better) in enumerate(bowl_metrics):
                v1 = p1_vals[i]
                v2 = p2_vals[i]
                if v1 == 0 and v2 == 0:
                    p1_norm.append(0)
                    p2_norm.append(0)
                    continue
                
                # For inverse metrics (economy, average), lower is better. 
                # To normalize where outer edge is better, we invert them.
                if higher_better:
                    max_v = max(v1, v2) if max(v1, v2) > 0 else 1
                    p1_norm.append(v1/max_v * 100)
                    p2_norm.append(v2/max_v * 100)
                else:
                    # Invert: replace 0 with a large number for inversion
                    v1_inv = 1/v1 if v1 > 0 else 0
                    v2_inv = 1/v2 if v2 > 0 else 0
                    max_v = max(v1_inv, v2_inv) if max(v1_inv, v2_inv) > 0 else 1
                    p1_norm.append(v1_inv/max_v * 100)
                    p2_norm.append(v2_inv/max_v * 100)
            
            fig = go.Figure()
            fig.add_trace(go.Scatterpolar(
                r=p1_norm + [p1_norm[0]],
                theta=labels + [labels[0]],
                fill='toself',
                name=player_a,
                line_color=PRIMARY
            ))
            fig.add_trace(go.Scatterpolar(
                r=p2_norm + [p2_norm[0]],
                theta=labels + [labels[0]],
                fill='toself',
                name=player_b,
                line_color=ACCENT
            ))
            fig.update_layout(
                polar=dict(radialaxis=dict(visible=False, range=[0, 100])),
                showlegend=True,
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )
            apply_chart_theme(fig)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Neither player has significant bowling stats.")


elif mode == "Team vs Team":
    if not team_a or not team_b:
        st.warning("Please select both teams.")
        st.stop()
        
    t1_stats = team_stats[team_stats['team'] == team_a].iloc[0] if not team_stats.empty and not team_stats[team_stats['team'] == team_a].empty else None
    t2_stats = team_stats[team_stats['team'] == team_b].iloc[0] if not team_stats.empty and not team_stats[team_stats['team'] == team_b].empty else None
    
    if t1_stats is None or t2_stats is None:
        st.warning("Could not load stats for selected teams.")
        st.stop()
        
    st.markdown("### Career Statistics")
    
    metrics_to_compare = [
        ("Matches Played", 'matches_played', True),
        ("Wins", 'wins', True),
        ("Win Percentage", 'win_percentage', True),
        ("Losses", 'losses', False),
        ("No Results", 'no_results', False)
    ]
    
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"<h4 style='text-align:center; color: {PRIMARY}'>{team_a}</h4>", unsafe_allow_html=True)
    with c2:
        st.markdown(f"<h4 style='text-align:center; color: {ACCENT}'>{team_b}</h4>", unsafe_allow_html=True)
        
    for label, key, higher_better in metrics_to_compare:
        v1 = t1_stats.get(key, 0)
        v2 = t2_stats.get(key, 0)
        
        c1_style, c2_style = get_better_color(v1, v2, higher_better)
        
        col1, col2 = st.columns(2)
        with col1:
            subtitle_html = f"<span style='{c1_style}'>{label}</span>"
            metric_card(label, format_metric(v1), "🏆", subtitle_html)
        with col2:
            subtitle_html = f"<span style='{c2_style}'>{label}</span>"
            metric_card(label, format_metric(v2), "🏆", subtitle_html)
            
    st.markdown("<br>", unsafe_allow_html=True)
    
    # --- Head to Head matches ---
    if not filtered_matches.empty:
        h2h = filtered_matches[
            ((filtered_matches['team1'] == team_a) & (filtered_matches['team2'] == team_b)) |
            ((filtered_matches['team1'] == team_b) & (filtered_matches['team2'] == team_a))
        ]
        
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("### Head-to-Head Record")
            if not h2h.empty:
                t1_wins = len(h2h[h2h['winner'] == team_a])
                t2_wins = len(h2h[h2h['winner'] == team_b])
                nr = len(h2h) - t1_wins - t2_wins
                
                df_h2h = pd.DataFrame({
                    'Result': [f'{team_a} Wins', f'{team_b} Wins', 'No Result'],
                    'Count': [t1_wins, t2_wins, nr]
                })
                df_h2h = df_h2h[df_h2h['Count'] > 0]
                
                fig = px.pie(df_h2h, values='Count', names='Result', hole=0.5,
                             color='Result', color_discrete_map={
                                 f'{team_a} Wins': PRIMARY,
                                 f'{team_b} Wins': ACCENT,
                                 'No Result': SECONDARY
                             })
                apply_chart_theme(fig)
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("No head-to-head matches found.")
                
        with col2:
            st.markdown("### Season Wins Comparison")
            
            # Use all matches if we want season comparison, irrespective of selected_season to show trend
            # If selected_season is specific, it might just be a point, but we'll show all if they want a comparison over time. 
            # The prompt says: "If season selected: filter deliveries and matches for that season". 
            # Let's group by season from filtered_matches.
            
            t1_season_wins = filtered_matches[filtered_matches['winner'] == team_a].groupby('season').size().reset_index(name='wins')
            t1_season_wins['team'] = team_a
            
            t2_season_wins = filtered_matches[filtered_matches['winner'] == team_b].groupby('season').size().reset_index(name='wins')
            t2_season_wins['team'] = team_b
            
            season_wins = pd.concat([t1_season_wins, t2_season_wins])
            
            if not season_wins.empty:
                fig = px.line(season_wins, x='season', y='wins', color='team', markers=True,
                              color_discrete_map={team_a: PRIMARY, team_b: ACCENT})
                apply_chart_theme(fig)
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("No season wins data found.")
                
        # --- Chart 3: Win Percentage Trend by Season ---
        st.markdown("### Win Percentage Trend by Season")
        
        # Calculate win percentage per season
        def get_season_win_pct(team):
            team_matches = filtered_matches[(filtered_matches['team1'] == team) | (filtered_matches['team2'] == team)]
            season_counts = team_matches.groupby('season').size().reset_index(name='played')
            team_wins = filtered_matches[filtered_matches['winner'] == team].groupby('season').size().reset_index(name='wins')
            merged = pd.merge(season_counts, team_wins, on='season', how='left').fillna(0)
            merged['win_pct'] = (merged['wins'] / merged['played']) * 100
            merged['team'] = team
            return merged
            
        t1_pct = get_season_win_pct(team_a)
        t2_pct = get_season_win_pct(team_b)
        season_pct = pd.concat([t1_pct, t2_pct])
        
        if not season_pct.empty:
            fig = px.line(season_pct, x='season', y='win_pct', color='team', markers=True,
                          color_discrete_map={team_a: PRIMARY, team_b: ACCENT})
            fig.update_layout(yaxis_title="Win %", yaxis=dict(range=[0, 100]))
            apply_chart_theme(fig)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No season win percentage data found.")
            
    
    insight_card(
        "Comparison Summary",
        f"A detailed head-to-head analysis between {team_a} and {team_b}. "
        f"Use the Head-to-Head record and season trends to understand their historical dominance and performance trajectories.",
        "📊",
        "primary"
    )

if mode == "Player vs Player":
    insight_card(
        "Player Matchup Summary",
        f"A direct comparison between {player_a} and {player_b} across career and season metrics. "
        f"Notice the strengths of each player highlighted in the radar and phase charts.",
        "🔍",
        "primary"
    )
