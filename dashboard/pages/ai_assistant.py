import streamlit as st
import pandas as pd
import plotly.express as px
import textwrap

from utils.data_loader import load_data
from src.visualizations.theme import apply_chart_theme, inject_css, PRIMARY, SECONDARY, ACCENT
from src.visualizations.cards import hero_banner, metric_card, insight_card

st.set_page_config(page_title="AI Insights | CPIS", page_icon="🤖", layout="wide")
st.markdown(inject_css(), unsafe_allow_html=True)

# Load data
data = load_data()
deliveries = data.get('deliveries', pd.DataFrame())
matches = data.get('matches', pd.DataFrame())
players = data.get('players', pd.DataFrame())
batter_stats = data.get('batters', pd.DataFrame())
bowler_stats = data.get('bowlers', pd.DataFrame())
team_stats = data.get('teams', pd.DataFrame())
venue_stats = data.get('venues', pd.DataFrame())

# Handle empty data
if matches.empty or deliveries.empty:
    st.warning("Data could not be loaded. Please check data files.")
    st.stop()

# Ensure we have required columns for batters and bowlers if missing
if not batter_stats.empty and 'Highest_Score' not in batter_stats.columns:
    batter_stats['Highest_Score'] = batter_stats.get('highest_score', 0)
if not batter_stats.empty and 'Fifties' not in batter_stats.columns:
    batter_stats['Fifties'] = batter_stats.get('fifties', 0)
if not batter_stats.empty and 'Hundreds' not in batter_stats.columns:
    batter_stats['Hundreds'] = batter_stats.get('hundreds', 0)

# Sidebar
with st.sidebar:
    st.markdown(textwrap.dedent("""
        <div style="text-align: center; margin-bottom: 2rem;">
            <h2>🤖 AI Insights</h2>
            <p style="color: #64748B;">Data-driven intelligence</p>
        </div>
    """), unsafe_allow_html=True)
    
    category = st.selectbox(
        "Insight Category",
        ['All Insights', 'Batting Records', 'Bowling Records', 'Team Intelligence', 'Venue Intelligence', 'Season Analysis']
    )
    
    seasons = sorted(matches['season'].dropna().unique().tolist()) if 'season' in matches.columns else []
    selected_season = st.selectbox("Season Filter", ['All Seasons'] + seasons)

# Hero section
hero_banner(
    title='Cricket Intelligence Insights',
    subtitle='Data-Driven Analytics · IPL 2008–2026',
    tag='AI Insights'
)

# Architecture note
with st.expander("ℹ️ About this Insights Engine"):
    st.write("This Insights Engine computes statistical intelligence from IPL ball-by-ball data (2008-2026). It is architected to support future LLM/RAG integration for natural language query answering.")

# Global metrics for bottom card
total_seasons = len(seasons)
total_matches = len(matches)
total_deliveries = len(deliveries)
total_players = len(players) if not players.empty else len(set(deliveries['batter'].unique()) | set(deliveries['bowler'].unique()))

# Helper to filter by season (if needed for trends/records)
# (Note: batter_stats, etc. are global stats. To filter by season, we'd need to recompute or use deliveries/matches)
# For simplicity, if a season is selected, we compute season-specific metrics where possible, or just show global if 'All Seasons'

show_all = category == 'All Insights'

# SECTION 1: League Records
if show_all or category == 'Batting Records' or category == 'Bowling Records':
    st.markdown("### 🏆 League Records")
    
    col1, col2, col3, col4 = st.columns(4)
    
    top_scorer, top_runs = "N/A", 0
    if not batter_stats.empty and 'Runs' in batter_stats.columns:
        top_row = batter_stats.loc[batter_stats['Runs'].idxmax()]
        top_scorer = top_row['batter']
        top_runs = top_row['Runs']
        
    top_wicket_taker, top_wickets = "N/A", 0
    if not bowler_stats.empty and 'Wickets' in bowler_stats.columns:
        top_row = bowler_stats.loc[bowler_stats['Wickets'].idxmax()]
        top_wicket_taker = top_row['bowler']
        top_wickets = top_row['Wickets']
        
    best_avg_batter, best_avg = "N/A", 0.0
    if not batter_stats.empty and 'Innings' in batter_stats.columns and 'Average' in batter_stats.columns:
        min_inns = batter_stats[batter_stats['Innings'] >= 30]
        if not min_inns.empty:
            top_row = min_inns.loc[min_inns['Average'].idxmax()]
            best_avg_batter = top_row['batter']
            best_avg = top_row['Average']
            
    best_econ_bowler, best_econ = "N/A", 0.0
    if not bowler_stats.empty and 'Overs' in bowler_stats.columns and 'Economy' in bowler_stats.columns:
        min_overs = bowler_stats[bowler_stats['Overs'] >= 50]
        if not min_overs.empty:
            top_row = min_overs.loc[min_overs['Economy'].idxmin()]
            best_econ_bowler = top_row['bowler']
            best_econ = top_row['Economy']
            
    most_sixes_batter, most_sixes = "N/A", 0
    if not batter_stats.empty and 'Sixes' in batter_stats.columns:
        top_row = batter_stats.loc[batter_stats['Sixes'].idxmax()]
        most_sixes_batter = top_row['batter']
        most_sixes = top_row['Sixes']
        
    hs_batter, hs_score = "N/A", 0
    if not batter_stats.empty and 'Highest_Score' in batter_stats.columns:
        top_row = batter_stats.loc[batter_stats['Highest_Score'].idxmax()]
        hs_batter = top_row['batter']
        hs_score = top_row['Highest_Score']
        
    most_100s_batter, most_100s = "N/A", 0
    if not batter_stats.empty and 'Hundreds' in batter_stats.columns:
        top_row = batter_stats.loc[batter_stats['Hundreds'].idxmax()]
        most_100s_batter = top_row['batter']
        most_100s = top_row['Hundreds']
        
    most_50s_batter, most_50s = "N/A", 0
    if not batter_stats.empty and 'Fifties' in batter_stats.columns:
        top_row = batter_stats.loc[batter_stats['Fifties'].idxmax()]
        most_50s_batter = top_row['batter']
        most_50s = top_row['Fifties']

    with col1:
        metric_card("Top Run Scorer", f"{top_scorer}", "🏏", f"{top_runs:,} runs")
    with col2:
        metric_card("Leading Wicket Taker", f"{top_wicket_taker}", "🎯", f"{top_wickets} wickets")
    with col3:
        metric_card("Best Average (Min 30)", f"{best_avg_batter}", "📈", f"{best_avg:.2f}")
    with col4:
        metric_card("Best Economy (Min 50)", f"{best_econ_bowler}", "📉", f"{best_econ:.2f}")
        
    st.markdown("<br>", unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        metric_card("Most Sixes", f"{most_sixes_batter}", "💥", f"{most_sixes} sixes")
    with c2:
        metric_card("Highest Score", f"{hs_batter}", "🔥", f"{hs_score}")
    with c3:
        metric_card("Most Centuries", f"{most_100s_batter}", "💯", f"{most_100s}")
    with c4:
        metric_card("Most Fifties", f"{most_50s_batter}", "🏏", f"{most_50s}")
    
    st.markdown("---")

# SECTION 2: Team Intelligence
if show_all or category == 'Team Intelligence':
    st.markdown("### 🏢 Team Intelligence")
    
    if not team_stats.empty:
        top_wins = team_stats.loc[team_stats['wins'].idxmax()]
        
        min_matches = team_stats[team_stats['matches_played'] >= 50]
        if not min_matches.empty:
            best_win_pct = min_matches.loc[min_matches['win_percentage'].idxmax()]
        else:
            best_win_pct = top_wins # fallback
            
        most_nr = team_stats.loc[team_stats['no_results'].idxmax()]
        
        col1, col2, col3 = st.columns(3)
        with col1:
            insight_card("Most Successful Team", f"{top_wins['team']} leads with {top_wins['wins']} victories in {top_wins['matches_played']} matches.", "🏆", "success")
        with col2:
            insight_card("Highest Win Rate (Min 50)", f"{best_win_pct['team']} has a win percentage of {best_win_pct['win_percentage']:.1f}%.", "📈", "info")
        with col3:
            insight_card("Most No Results", f"{most_nr['team']} has experienced {most_nr['no_results']} matches without a result.", "🌧️", "warning")
            
        fig = px.bar(
            team_stats.sort_values('win_percentage', ascending=True),
            x='win_percentage', y='team', orientation='h',
            title='Team Win Percentages',
            labels={'win_percentage': 'Win Percentage (%)', 'team': 'Team'}
        )
        apply_chart_theme(fig)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Team stats not available.")
    
    st.markdown("---")

# SECTION 3: Batting Trends
if show_all or category == 'Season Analysis':
    st.markdown("### 📈 Batting Trends")
    
    if 'match_id' in deliveries.columns and 'match_id' in matches.columns:
        dm = pd.merge(deliveries, matches[['match_id', 'season']], on='match_id', how='left')
        if not dm.empty and 'season' in dm.columns:
            season_runs = dm.groupby('season')['batter_runs'].sum().reset_index()
            season_sixes = dm.groupby('season')['is_six'].sum().reset_index()
            
            # SR = runs / legal balls * 100
            season_sr = dm.groupby('season').agg(
                runs=('batter_runs', 'sum'),
                legal_balls=('is_legal_delivery', 'sum')
            ).reset_index()
            season_sr['sr'] = (season_sr['runs'] / season_sr['legal_balls'] * 100).fillna(0)
            
            top_runs_season = season_runs.loc[season_runs['batter_runs'].idxmax()]
            top_sixes_season = season_sixes.loc[season_sixes['is_six'].idxmax()]
            top_sr_season = season_sr.loc[season_sr['sr'].idxmax()]
            
            c1, c2, c3 = st.columns(3)
            with c1:
                metric_card("Highest Scoring Season", f"{top_runs_season['season']}", "🔥", f"{int(top_runs_season['batter_runs']):,} runs")
            with c2:
                metric_card("Most Sixes Season", f"{top_sixes_season['season']}", "💥", f"{int(top_sixes_season['is_six']):,} sixes")
            with c3:
                metric_card("Highest SR Season", f"{top_sr_season['season']}", "⚡", f"{top_sr_season['sr']:.1f}")
                
            fig = px.line(
                season_runs, x='season', y='batter_runs', markers=True,
                title='Total Runs Trend by Season',
                labels={'batter_runs': 'Total Runs', 'season': 'Season'}
            )
            apply_chart_theme(fig)
            st.plotly_chart(fig, use_container_width=True)
    
    st.markdown("---")

# SECTION 4: Bowling Trends
if show_all or category == 'Season Analysis':
    st.markdown("### 🎯 Bowling Trends")
    
    if 'match_id' in deliveries.columns and 'match_id' in matches.columns:
        dm = pd.merge(deliveries, matches[['match_id', 'season']], on='match_id', how='left')
        if not dm.empty and 'season' in dm.columns and 'is_wicket' in dm.columns:
            
            # Most wickets in a single season by bowler
            bowler_season_w = dm[dm['is_wicket'] == 1].groupby(['season', 'bowler'])['is_wicket'].sum().reset_index()
            if not bowler_season_w.empty:
                top_w_bowler = bowler_season_w.loc[bowler_season_w['is_wicket'].idxmax()]
                
                # Most economical bowler in single season (min 20 overs = 120 legal deliveries)
                bowler_season_econ = dm.groupby(['season', 'bowler']).agg(
                    runs=('total_runs', 'sum'),
                    legal_balls=('is_legal_delivery', 'sum')
                ).reset_index()
                bowler_season_econ = bowler_season_econ[bowler_season_econ['legal_balls'] >= 120]
                bowler_season_econ['econ'] = (bowler_season_econ['runs'] / (bowler_season_econ['legal_balls']/6.0)).fillna(0)
                
                top_econ_bowler = bowler_season_econ.loc[bowler_season_econ['econ'].idxmin()] if not bowler_season_econ.empty else None
                
                # Season with most wickets overall
                season_wickets = dm.groupby('season')['is_wicket'].sum().reset_index()
                top_w_season = season_wickets.loc[season_wickets['is_wicket'].idxmax()]
                
                c1, c2, c3 = st.columns(3)
                with c1:
                    metric_card("Most Wickets (Season)", f"{top_w_bowler['bowler']} ({top_w_bowler['season']})", "🏏", f"{int(top_w_bowler['is_wicket'])} wkts")
                with c2:
                    if top_econ_bowler is not None:
                        metric_card("Best Economy (Season)", f"{top_econ_bowler['bowler']} ({top_econ_bowler['season']})", "📉", f"{top_econ_bowler['econ']:.2f}")
                    else:
                        metric_card("Best Economy (Season)", "N/A", "📉", "N/A")
                with c3:
                    metric_card("Highest Wicket Season", f"{top_w_season['season']}", "🎯", f"{int(top_w_season['is_wicket'])} wkts")
    
    st.markdown("---")

# SECTION 5: Venue Intelligence
if show_all or category == 'Venue Intelligence':
    st.markdown("### 🏟️ Venue Intelligence")
    
    if not venue_stats.empty:
        best_bat_venue = venue_stats.loc[venue_stats['average_runs_per_innings'].idxmax()]
        best_bowl_venue = venue_stats.loc[venue_stats['average_runs_per_innings'].idxmin()]
        most_matches_venue = venue_stats.loc[venue_stats['matches_played'].idxmax()]
        
        # fallback to handle 'highest_team_score' if it doesn't exist
        highest_score_col = 'highest_team_score' if 'highest_team_score' in venue_stats.columns else 'average_runs_per_innings'
        highest_score_venue = venue_stats.loc[venue_stats[highest_score_col].idxmax()]
        
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            metric_card("Best Batting Venue", f"{best_bat_venue['venue']}", "🏏", f"{best_bat_venue['average_runs_per_innings']:.1f} avg")
        with c2:
            metric_card("Best Bowling Venue", f"{best_bowl_venue['venue']}", "🎯", f"{best_bowl_venue['average_runs_per_innings']:.1f} avg")
        with c3:
            metric_card("Most Matches Hosted", f"{most_matches_venue['venue']}", "🏟️", f"{int(most_matches_venue['matches_played'])} matches")
        with c4:
            hs = highest_score_venue.get('highest_team_score', highest_score_venue.get('average_runs_per_innings', 0))
            metric_card("Highest Score Hosted", f"{highest_score_venue['venue']}", "🔥", f"{hs}")
            
        fig = px.bar(
            venue_stats.sort_values('average_runs_per_innings', ascending=False).head(20),
            x='venue', y='average_runs_per_innings',
            title='Top 20 Venues by Average Runs per Innings',
            labels={'venue': 'Venue', 'average_runs_per_innings': 'Avg Score'}
        )
        apply_chart_theme(fig)
        st.plotly_chart(fig, use_container_width=True)
    
    st.markdown("---")

# SECTION 6: Player Performance Spotlights
if show_all:
    st.markdown("### 🌟 Player Spotlights")
    
    t1, t2 = st.tabs(['Top Batters', 'Top Bowlers'])
    
    with t1:
        if not batter_stats.empty and 'Runs' in batter_stats.columns:
            top_5_batters = batter_stats.nlargest(5, 'Runs')
            cols = st.columns(5)
            for idx, (_, row) in enumerate(top_5_batters.iterrows()):
                with cols[idx]:
                    insight_card(
                        f"{row['batter']}",
                        f"Runs: {row['Runs']}<br>Avg: {row.get('Average', 0):.2f}<br>SR: {row.get('Strike_Rate', 0):.1f}<br>HS: {row.get('Highest_Score', 0)}",
                        "🏏", "info"
                    )
                    
    with t2:
        if not bowler_stats.empty and 'Wickets' in bowler_stats.columns:
            top_5_bowlers = bowler_stats.nlargest(5, 'Wickets')
            cols = st.columns(5)
            for idx, (_, row) in enumerate(top_5_bowlers.iterrows()):
                with cols[idx]:
                    insight_card(
                        f"{row['bowler']}",
                        f"Wkts: {row['Wickets']}<br>Econ: {row.get('Economy', 0):.2f}<br>Avg: {row.get('Bowling_Average', 0):.2f}<br>SR: {row.get('Strike_Rate', 0):.1f}",
                        "🎯", "info"
                    )

# Bottom info card
st.markdown("<br><br>", unsafe_allow_html=True)
insight_card(
    "Data Source",
    f"This system is built on IPL ball-by-ball data from Cricsheet covering {total_seasons} seasons, {total_matches} matches, {total_deliveries:,} deliveries, and {total_players} players.",
    "📊", "info"
)
