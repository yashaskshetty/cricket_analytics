import streamlit as st
import pandas as pd
import plotly.express as px
import textwrap
import numpy as np

from utils.data_loader import load_data
from src.visualizations.theme import (
    PRIMARY, SECONDARY, ACCENT, SUCCESS, WARNING, DANGER,
    TEXT_PRIMARY, TEXT_SECONDARY, BACKGROUND, SURFACE,
    inject_css, apply_chart_theme
)
from src.visualizations.cards import hero_banner, metric_card

st.set_page_config(
    page_title="Batting Analytics | CPIS",
    page_icon="🏏",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown(inject_css(), unsafe_allow_html=True)

def section_header(title, subtitle=None):
    st.markdown(f"""
        <div style="margin: 2rem 0 1rem 0; padding-bottom: 0.5rem; border-bottom: 1px solid {SURFACE};">
            <h2 style="color: {TEXT_PRIMARY}; margin: 0; font-size: 1.5rem; font-weight: 600;">{title}</h2>
            {f'<p style="color: {TEXT_SECONDARY}; margin: 0.25rem 0 0 0; font-size: 0.9rem;">{subtitle}</p>' if subtitle else ''}
        </div>
    """, unsafe_allow_html=True)

def main():
    data = load_data()
    matches = data.get("matches", pd.DataFrame())
    deliveries = data.get("deliveries", pd.DataFrame())
    batter_stats = data.get("batters", pd.DataFrame())
    
    if matches.empty or deliveries.empty or batter_stats.empty:
        st.error("Essential data is missing. Please check your data sources.")
        return

    # Process batter_stats to ensure numeric types
    for col in ["Runs", "Balls", "Innings", "Average", "Strike_Rate", "Sixes", "Fours", "Highest_Score", "Dot_Ball_%"]:
        if col in batter_stats.columns:
            batter_stats[col] = pd.to_numeric(batter_stats[col], errors='coerce').fillna(0)

    # Calculate Boundaries if missing
    if "Boundaries" not in batter_stats.columns:
        if "Fours" in batter_stats.columns and "Sixes" in batter_stats.columns:
            batter_stats["Boundaries"] = batter_stats["Fours"] + batter_stats["Sixes"]
        else:
            batter_stats["Boundaries"] = 0

    # SIDEBAR
    with st.sidebar:
        st.markdown(textwrap.dedent(f"""
            <div style="padding: 1rem 0; border-bottom: 1px solid {SURFACE}; margin-bottom: 1.5rem;">
                <h1 style="color: {PRIMARY}; margin: 0; font-size: 1.75rem; font-weight: 700; letter-spacing: -0.5px;">CPIS</h1>
                <p style="color: {TEXT_SECONDARY}; margin: 0.25rem 0 0 0; font-size: 0.85rem; font-weight: 500;">CRICKET PERFORMANCE<br/>INTELLIGENCE SYSTEM</p>
            </div>
        """), unsafe_allow_html=True)
        
        st.markdown("### Filters")
        
        # Season filter
        seasons = ["All Seasons"] + sorted([str(s) for s in matches['season'].dropna().unique()], reverse=True)
        selected_season = st.selectbox("Season", seasons)
        
        # Team filter
        teams = ["All Teams"] + sorted(list(set(matches['team1'].dropna()) | set(matches['team2'].dropna())))
        selected_team = st.selectbox("Team", teams)
        
        # Min innings
        min_innings = st.slider("Min Innings (Batter Stats)", min_value=1, max_value=50, value=10)
        
        # Phase filter
        phases = ["All Phases", "Powerplay", "Middle Overs", "Death Overs"]
        selected_phase = st.selectbox("Phase", phases)

    # Apply Filters
    filtered_matches = matches.copy()
    if selected_season != "All Seasons":
        filtered_matches = filtered_matches[filtered_matches['season'].astype(str) == selected_season]
    if selected_team != "All Teams":
        filtered_matches = filtered_matches[(filtered_matches['team1'] == selected_team) | (filtered_matches['team2'] == selected_team)]
        
    filtered_deliveries = deliveries[deliveries['match_id'].isin(filtered_matches['match_id'])].copy()
    
    if selected_team != "All Teams":
        filtered_deliveries = filtered_deliveries[filtered_deliveries['batting_team'] == selected_team]
        
    if selected_phase != "All Phases":
        if 'phase' in filtered_deliveries.columns:
            filtered_deliveries = filtered_deliveries[filtered_deliveries['phase'] == selected_phase]
            
    filtered_batter_stats = batter_stats[batter_stats['Innings'] >= min_innings].copy()
    
    # If Season/Team filter is applied, we'd ideally recompute batter_stats, but for now we just show global stats filtered by innings unless we recalculate. 
    # Recalculating batter stats on the fly based on deliveries filter:
    if selected_season != "All Seasons" or selected_team != "All Teams":
        # Recalculate basic stats for filtered batters
        agg_batters = filtered_deliveries.groupby('batter').agg(
            Runs=('batter_runs', 'sum'),
            Balls=('is_legal_delivery', 'sum'),
            Innings=('match_id', 'nunique'), # Approx
            Fours=('is_four', 'sum') if 'is_four' in filtered_deliveries.columns else ('batter_runs', lambda x: (x==4).sum()),
            Sixes=('is_six', 'sum') if 'is_six' in filtered_deliveries.columns else ('batter_runs', lambda x: (x==6).sum()),
            Dot_Balls=('is_dot_ball', 'sum') if 'is_dot_ball' in filtered_deliveries.columns else ('batter_runs', lambda x: (x==0).sum())
        ).reset_index()
        
        # Calculate derived metrics
        agg_batters['Strike_Rate'] = np.where(agg_batters['Balls'] > 0, (agg_batters['Runs'] / agg_batters['Balls']) * 100, 0)
        agg_batters['Dot_Ball_%'] = np.where(agg_batters['Balls'] > 0, (agg_batters['Dot_Balls'] / agg_batters['Balls']) * 100, 0)
        agg_batters['Boundaries'] = agg_batters['Fours'] + agg_batters['Sixes']
        # We don't have exact outs info easily without parsing wickets deeply, so we proxy Average as Runs for now if not available, or just use Runs/Innings
        agg_batters['Average'] = np.where(agg_batters['Innings'] > 0, agg_batters['Runs'] / agg_batters['Innings'], 0)
        
        filtered_batter_stats = agg_batters[agg_batters['Innings'] >= min_innings].copy()

    # HEADER
    hero_banner("Batting Analytics", "IPL Batting Intelligence · 2008–2026", "Batting")
    
    # KPI STRIP
    st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)
    kpi_cols = st.columns(6)
    
    total_batters = len(filtered_batter_stats)
    
    most_runs_val = filtered_batter_stats['Runs'].max() if not filtered_batter_stats.empty else 0
    most_runs_batter = filtered_batter_stats.loc[filtered_batter_stats['Runs'].idxmax()]['batter'] if most_runs_val > 0 else "N/A"
    
    best_avg_val = filtered_batter_stats['Average'].max() if not filtered_batter_stats.empty else 0
    best_avg_batter = filtered_batter_stats.loc[filtered_batter_stats['Average'].idxmax()]['batter'] if best_avg_val > 0 else "N/A"
    
    best_sr_val = filtered_batter_stats['Strike_Rate'].max() if not filtered_batter_stats.empty else 0
    best_sr_batter = filtered_batter_stats.loc[filtered_batter_stats['Strike_Rate'].idxmax()]['batter'] if best_sr_val > 0 else "N/A"
    
    most_sixes_val = filtered_batter_stats['Sixes'].max() if not filtered_batter_stats.empty else 0
    most_sixes_batter = filtered_batter_stats.loc[filtered_batter_stats['Sixes'].idxmax()]['batter'] if most_sixes_val > 0 else "N/A"
    
    most_bounds_val = filtered_batter_stats['Boundaries'].max() if not filtered_batter_stats.empty else 0
    most_bounds_batter = filtered_batter_stats.loc[filtered_batter_stats['Boundaries'].idxmax()]['batter'] if most_bounds_val > 0 else "N/A"
    
    with kpi_cols[0]: metric_card("Qualified Batters", f"{total_batters}", "🏏", f"Min {min_innings} innings")
    with kpi_cols[1]: metric_card("Most Runs", f"{most_runs_val:,.0f}", "🏆", most_runs_batter)
    with kpi_cols[2]: metric_card("Highest Average", f"{best_avg_val:.1f}", "📈", best_avg_batter)
    with kpi_cols[3]: metric_card("Best Strike Rate", f"{best_sr_val:.1f}", "⚡", best_sr_batter)
    with kpi_cols[4]: metric_card("Most Sixes", f"{most_sixes_val:,.0f}", "🎯", most_sixes_batter)
    with kpi_cols[5]: metric_card("Most Boundaries", f"{most_bounds_val:,.0f}", "🌟", most_bounds_batter)

    if filtered_batter_stats.empty:
        st.info(f"No batters found meeting the minimum {min_innings} innings criteria with current filters.")
        return

    # Section 1: Top 15 Run Scorers
    section_header(f"Top 15 Run Scorers (Min {min_innings} Innings)")
    top_runs = filtered_batter_stats.nlargest(15, 'Runs').sort_values('Runs', ascending=True)
    fig_runs = px.bar(
        top_runs, x='Runs', y='batter', orientation='h',
        color='Strike_Rate', color_continuous_scale='Viridis',
        labels={'batter': 'Batter', 'Runs': 'Total Runs', 'Strike_Rate': 'Strike Rate'}
    )
    apply_chart_theme(fig_runs)
    st.plotly_chart(fig_runs, use_container_width=True)

    # Section 2: Best Averages & Strike Rates
    section_header("Efficiency & Impact", "Best Batting Averages and Strike Rates")
    col2a, col2b = st.columns(2)
    
    with col2a:
        top_avg = filtered_batter_stats.nlargest(15, 'Average').sort_values('Average', ascending=True)
        fig_avg = px.bar(
            top_avg, x='Average', y='batter', orientation='h',
            color='Strike_Rate', color_continuous_scale='Plasma',
            labels={'batter': 'Batter', 'Average': 'Batting Average'}
        )
        apply_chart_theme(fig_avg)
        fig_avg.update_layout(title="Highest Batting Average")
        st.plotly_chart(fig_avg, use_container_width=True)
        
    with col2b:
        top_sr = filtered_batter_stats.nlargest(15, 'Strike_Rate').sort_values('Strike_Rate', ascending=True)
        fig_sr = px.bar(
            top_sr, x='Strike_Rate', y='batter', orientation='h',
            color='Runs', color_continuous_scale='Magma',
            labels={'batter': 'Batter', 'Strike_Rate': 'Strike Rate', 'Runs': 'Total Runs'}
        )
        apply_chart_theme(fig_sr)
        fig_sr.update_layout(title="Best Strike Rates")
        st.plotly_chart(fig_sr, use_container_width=True)

    # Section 3: Boundary Kings
    section_header("Boundary Kings", "Most Sixes and Fours")
    col3a, col3b = st.columns(2)
    
    with col3a:
        top_sixes = filtered_batter_stats.nlargest(15, 'Sixes').sort_values('Sixes', ascending=True)
        fig_six = px.bar(
            top_sixes, x='Sixes', y='batter', orientation='h',
            color_discrete_sequence=[ACCENT],
            labels={'batter': 'Batter', 'Sixes': 'Sixes'}
        )
        apply_chart_theme(fig_six)
        fig_six.update_layout(title="Most Sixes")
        st.plotly_chart(fig_six, use_container_width=True)
        
    with col3b:
        top_fours = filtered_batter_stats.nlargest(15, 'Fours').sort_values('Fours', ascending=True)
        fig_four = px.bar(
            top_fours, x='Fours', y='batter', orientation='h',
            color_discrete_sequence=[PRIMARY],
            labels={'batter': 'Batter', 'Fours': 'Fours'}
        )
        apply_chart_theme(fig_four)
        fig_four.update_layout(title="Most Fours")
        st.plotly_chart(fig_four, use_container_width=True)

    # Section 4: Seasonal Trends
    section_header("Seasonal Trends", "League-wide Batting Evolution")
    
    if not filtered_deliveries.empty and 'season' in filtered_matches.columns:
        # Merge to get season in deliveries if not there
        if 'season' not in filtered_deliveries.columns:
            season_map = filtered_matches[['match_id', 'season']].drop_duplicates()
            deliv_season = pd.merge(filtered_deliveries, season_map, on='match_id', how='inner')
        else:
            deliv_season = filtered_deliveries
            
        if not deliv_season.empty:
            season_agg = deliv_season.groupby('season').agg(
                Total_Runs=('batter_runs', 'sum'),
                Balls=('is_legal_delivery', 'sum')
            ).reset_index()
            season_agg['Avg_Strike_Rate'] = np.where(season_agg['Balls'] > 0, (season_agg['Total_Runs'] / season_agg['Balls']) * 100, 0)
            
            season_agg = season_agg.sort_values('season')
            
            col4a, col4b = st.columns(2)
            with col4a:
                fig_season_runs = px.area(
                    season_agg, x='season', y='Total_Runs',
                    markers=True, title="Total Runs per Season",
                    color_discrete_sequence=[PRIMARY]
                )
                fig_season_runs.update_xaxes(type='category')
                apply_chart_theme(fig_season_runs)
                st.plotly_chart(fig_season_runs, use_container_width=True)
                
            with col4b:
                fig_season_sr = px.line(
                    season_agg, x='season', y='Avg_Strike_Rate',
                    markers=True, title="Average League Strike Rate",
                    color_discrete_sequence=[ACCENT]
                )
                fig_season_sr.update_xaxes(type='category')
                apply_chart_theme(fig_season_sr)
                st.plotly_chart(fig_season_sr, use_container_width=True)
        else:
            st.info("Not enough data to compute seasonal trends.")
    else:
        st.info("Deliveries data not available for seasonal trends.")

    # Section 5: Phase-wise Analysis
    section_header("Phase-wise Batting Analysis", "Performance across Powerplay, Middle, and Death Overs")
    if not filtered_deliveries.empty and 'phase' in filtered_deliveries.columns:
        phase_stats = filtered_deliveries.groupby('phase').agg(
            Runs=('batter_runs', 'sum'),
            Balls=('is_legal_delivery', 'sum'),
        )
        if 'is_four' in filtered_deliveries.columns and 'is_six' in filtered_deliveries.columns:
            phase_stats['Boundaries'] = filtered_deliveries.groupby('phase')['is_four'].sum() + filtered_deliveries.groupby('phase')['is_six'].sum()
        else:
            phase_stats['Boundaries'] = filtered_deliveries[filtered_deliveries['batter_runs'].isin([4,6])].groupby('phase')['batter_runs'].count()
            
        phase_stats = phase_stats.reset_index()
        phase_stats['Strike_Rate'] = np.where(phase_stats['Balls'] > 0, (phase_stats['Runs'] / phase_stats['Balls']) * 100, 0)
        
        # Determine cols based on phases present
        pcols = st.columns(3)
        phases_ordered = ["Powerplay", "Middle Overs", "Death Overs"]
        
        for i, ph in enumerate(phases_ordered):
            ph_data = phase_stats[phase_stats['phase'] == ph]
            if not ph_data.empty:
                r = ph_data.iloc[0]['Runs']
                sr = ph_data.iloc[0]['Strike_Rate']
                b = ph_data.iloc[0]['Boundaries']
                with pcols[i]:
                    st.markdown(f"**{ph}**")
                    metric_card("Runs", f"{r:,.0f}", "🏏", f"SR: {sr:.1f} | Bounds: {b:,.0f}")
            else:
                with pcols[i]:
                    st.markdown(f"**{ph}**")
                    metric_card("Runs", "0", "🏏", "No Data")
                    
        fig_phase = px.bar(
            phase_stats, x='phase', y='Runs', color='phase',
            title="Runs by Match Phase",
            color_discrete_sequence=[PRIMARY, ACCENT, SECONDARY]
        )
        apply_chart_theme(fig_phase)
        st.plotly_chart(fig_phase, use_container_width=True)
    else:
        st.info("Phase data not available in deliveries dataset.")

    # Section 6: Dot Ball Analysis
    section_header("Dot Ball Analysis", "Best Batting Efficiency (Lowest Dot %)")
    if 'Dot_Ball_%' in filtered_batter_stats.columns:
        top_dot = filtered_batter_stats.nsmallest(15, 'Dot_Ball_%').sort_values('Dot_Ball_%', ascending=False)
        fig_dot = px.bar(
            top_dot, x='Dot_Ball_%', y='batter', orientation='h',
            color='Strike_Rate', color_continuous_scale='Teal',
            labels={'batter': 'Batter', 'Dot_Ball_%': 'Dot Ball %'},
            title=f"Lowest Dot Ball % (Min {min_innings} Innings)"
        )
        apply_chart_theme(fig_dot)
        st.plotly_chart(fig_dot, use_container_width=True)
    else:
        st.info("Dot ball data not available.")

    # Data Table
    section_header("Detailed Batting Records")
    table_cols = ['batter', 'Innings', 'Runs', 'Average', 'Strike_Rate']
    opt_cols = ['Highest_Score', 'Fifties', 'Hundreds', 'Fours', 'Sixes', 'Dot_Ball_%']
    for c in opt_cols:
        if c in filtered_batter_stats.columns:
            table_cols.append(c)
            
    df_display = filtered_batter_stats.nlargest(50, 'Runs')[table_cols].reset_index(drop=True)
    
    st.dataframe(
        df_display.style.format({
            "Average": "{:.2f}",
            "Strike_Rate": "{:.2f}",
            "Dot_Ball_%": "{:.1f}%"
        }).background_gradient(subset=['Runs', 'Strike_Rate'], cmap='Blues'),
        use_container_width=True,
        hide_index=True
    )

main()
