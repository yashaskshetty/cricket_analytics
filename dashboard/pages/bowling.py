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
    PALETTE
)
from src.visualizations.cards import metric_card, insight_card, hero_banner

# ──────────────────────────────────────────────────────────────
# Page Setup
# ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="CPIS | Bowling Analytics",
    page_icon="🎳",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(inject_css(), unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Data Ingestion
# ──────────────────────────────────────────────────────────────

datasets = load_data()
matches_raw = datasets.get("matches", pd.DataFrame())
deliveries_raw = datasets.get("deliveries", pd.DataFrame())
bowlers_raw = datasets.get("bowlers", pd.DataFrame())

# ──────────────────────────────────────────────────────────────
# Sidebar Filters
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
                ">🎳 Bowling Analytics</p>
                <p style="
                    font-size: 10px;
                    color: {TEXT_MUTED};
                    margin: 4px 0 0 0;
                    letter-spacing: 0.1em;
                    text-transform: uppercase;
                    font-weight: 600;
                ">Bowling Intelligence Suite</p>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )
    
    st.markdown(
        f"<p style='font-size:11px; color:{TEXT_MUTED}; text-transform:uppercase; letter-spacing:0.1em; font-weight:700; margin:14px 0 8px 0;'>Performance Filters</p>",
        unsafe_allow_html=True,
    )

    if not matches_raw.empty:
        raw_seasons = matches_raw["season"].dropna().unique()
        season_list = ["All Seasons"] + sorted([int(s) for s in raw_seasons])
        
        teams_list = ["All Teams"] + sorted(list(set(matches_raw["team1"].dropna()).union(set(matches_raw["team2"].dropna()))))
    else:
        season_list = ["All Seasons"]
        teams_list = ["All Teams"]

    selected_season = st.selectbox("Season", season_list, key="bowl_season")
    selected_team = st.selectbox("Bowling Team", teams_list, key="bowl_team")

    phase_list = ["All Phases", "Powerplay", "Middle Overs", "Death Overs"]
    selected_phase = st.selectbox("Match Phase", phase_list, key="bowl_phase")
    
    st.markdown(
        f"<p style='font-size:11px; color:{TEXT_MUTED}; text-transform:uppercase; letter-spacing:0.1em; font-weight:700; margin:14px 0 8px 0;'>Thresholds</p>",
        unsafe_allow_html=True,
    )
    min_wickets = st.slider("Min Wickets", min_value=1, max_value=50, value=10, key="bowl_min_wickets")

# ──────────────────────────────────────────────────────────────
# Data Filtering Engine
# ──────────────────────────────────────────────────────────────

del_df = deliveries_raw.copy()

if not del_df.empty and not matches_raw.empty:
    del_df = del_df.merge(matches_raw[['match_id', 'team1', 'team2', 'season']], on='match_id', how='left')
    del_df['bowling_team'] = np.where(del_df['batting_team'] == del_df['team1'], del_df['team2'], del_df['team1'])
    
    if selected_season != "All Seasons":
        del_df = del_df[del_df['season'] == int(selected_season)]
        
    if selected_team != "All Teams":
        del_df = del_df[del_df['bowling_team'] == selected_team]
        
    if selected_phase != "All Phases" and "phase" in del_df.columns:
        del_df = del_df[del_df['phase'] == selected_phase]

def calc_bowler_stats(df):
    if df.empty:
        return pd.DataFrame()
    
    df['is_valid_wicket'] = ((df['is_wicket'] == 1) & (~df['dismissal_kind'].astype(str).str.lower().isin(['run out', 'retired hurt']))).astype(int)
    df['is_valid_dot'] = ((df['is_dot_ball'] == 1) & (df['is_legal_delivery'] == 1)).astype(int)
    
    if 'byes' not in df.columns: df['byes'] = 0
    if 'legbyes' not in df.columns: df['legbyes'] = 0
    
    df['byes'] = pd.to_numeric(df['byes']).fillna(0)
    df['legbyes'] = pd.to_numeric(df['legbyes']).fillna(0)
    df['runs_conceded_ball'] = df['total_runs'] - df['byes'] - df['legbyes']
    
    b_stats = df.groupby('bowler').agg(
        Wickets=('is_valid_wicket', 'sum'),
        Balls=('is_legal_delivery', 'sum'),
        Runs_Conceded=('runs_conceded_ball', 'sum'),
        Dot_Balls=('is_valid_dot', 'sum')
    ).reset_index()
    
    b_stats['Overs'] = (b_stats['Balls'] / 6).round(1)
    b_stats['Economy'] = np.where(b_stats['Balls'] > 0, (b_stats['Runs_Conceded'] * 6) / b_stats['Balls'], 0.0).round(2)
    b_stats['Bowling_Average'] = np.where(b_stats['Wickets'] > 0, b_stats['Runs_Conceded'] / b_stats['Wickets'], 9999.0).round(2)
    b_stats['Strike_Rate'] = np.where(b_stats['Wickets'] > 0, b_stats['Balls'] / b_stats['Wickets'], 9999.0).round(2)
    b_stats['Dot_Ball_Percentage'] = np.where(b_stats['Balls'] > 0, (b_stats['Dot_Balls'] / b_stats['Balls']) * 100, 0.0).round(2)
    
    return b_stats

if selected_season == "All Seasons" and selected_team == "All Teams" and selected_phase == "All Phases" and not bowlers_raw.empty:
    bowler_stats = bowlers_raw.copy()
    if 'Bowling_Average' in bowler_stats.columns:
        bowler_stats['Bowling_Average'] = bowler_stats['Bowling_Average'].fillna(9999.0)
    if 'Strike_Rate' in bowler_stats.columns:
        bowler_stats['Strike_Rate'] = bowler_stats['Strike_Rate'].fillna(9999.0)
else:
    bowler_stats = calc_bowler_stats(del_df)

if not bowler_stats.empty:
    filtered_bowlers = bowler_stats[bowler_stats['Wickets'] >= min_wickets].copy()
else:
    filtered_bowlers = pd.DataFrame()

# ──────────────────────────────────────────────────────────────
# Page Layout — Flagship Hero & Profile Summary
# ──────────────────────────────────────────────────────────────

hero_banner(
    title="Bowling Analytics",
    subtitle="IPL Bowling Intelligence · 2008–2026",
    tag="Bowling"
)

# Profile Summary KPI Strip
if not filtered_bowlers.empty:
    tot_bowlers = len(filtered_bowlers)
    
    most_wkts_row = filtered_bowlers.sort_values('Wickets', ascending=False).iloc[0]
    
    econ_pool = filtered_bowlers[filtered_bowlers['Overs'] >= 20]
    if econ_pool.empty:
        econ_pool = filtered_bowlers
    best_econ_row = econ_pool.sort_values('Economy', ascending=True).iloc[0]
    
    best_avg_row = filtered_bowlers.sort_values('Bowling_Average', ascending=True).iloc[0]
    most_dots_row = filtered_bowlers.sort_values('Dot_Balls', ascending=False).iloc[0]
    best_sr_row = filtered_bowlers.sort_values('Strike_Rate', ascending=True).iloc[0]
else:
    tot_bowlers = 0
    most_wkts_row = pd.Series({'bowler': '-', 'Wickets': 0})
    best_econ_row = pd.Series({'bowler': '-', 'Economy': 0})
    best_avg_row = pd.Series({'bowler': '-', 'Bowling_Average': 0})
    most_dots_row = pd.Series({'bowler': '-', 'Dot_Balls': 0})
    best_sr_row = pd.Series({'bowler': '-', 'Strike_Rate': 0})

k1, k2, k3, k4, k5, k6 = st.columns(6)

with k1:
    metric_card("Total Bowlers", f"{tot_bowlers}", icon="👥", subtitle=f"≥ {min_wickets} Wickets")
with k2:
    val = most_wkts_row['Wickets']
    metric_card("Most Wickets", f"{val}" if val != 0 else "0", icon="🎳", subtitle=most_wkts_row['bowler'])
with k3:
    val = best_econ_row['Economy']
    metric_card("Best Economy", f"{val:.2f}" if val != 0 else "0", icon="🎯", subtitle=best_econ_row['bowler'])
with k4:
    val = best_avg_row['Bowling_Average']
    metric_card("Best Average", f"{val:.2f}" if val != 9999 else "0", icon="📉", subtitle=best_avg_row['bowler'])
with k5:
    val = most_dots_row['Dot_Balls']
    metric_card("Most Dot Balls", f"{val}" if val != 0 else "0", icon="🛑", subtitle=most_dots_row['bowler'])
with k6:
    val = best_sr_row['Strike_Rate']
    metric_card("Best Strike Rate", f"{val:.2f}" if val != 9999 else "0", icon="⚡", subtitle=best_sr_row['bowler'])

st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Section 1: Top Wicket Takers Leaderboard
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">🏆 Top Wicket Takers</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Highest Impact Bowlers</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

if not filtered_bowlers.empty:
    top_15_wkts = filtered_bowlers.sort_values('Wickets', ascending=False).head(15).sort_values('Wickets', ascending=True)
    
    fig_wkts = px.bar(
        top_15_wkts,
        x='Wickets',
        y='bowler',
        orientation='h',
        color='Economy',
        text='Wickets',
        color_continuous_scale=[[0, SUCCESS], [1, WARNING]],
        title=f"Top 15 Wicket Takers (Min {min_wickets} Wickets)"
    )
    fig_wkts.update_traces(textposition='outside')
    fig_wkts.update_layout(height=450, yaxis_title="")
    st.plotly_chart(apply_chart_theme(fig_wkts), use_container_width=True)
else:
    st.info("No bowler data available for current filters.")

st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Section 2: Economy & Average
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">🎯 Efficiency & Impact</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Economy and Average Ranks</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

col_e1, col_e2 = st.columns(2)

with col_e1:
    if not filtered_bowlers.empty:
        top_15_econ = econ_pool.sort_values('Economy', ascending=True).head(15).sort_values('Economy', ascending=False)
        fig_econ = px.bar(
            top_15_econ,
            x='Economy',
            y='bowler',
            orientation='h',
            color='Wickets',
            text='Economy',
            color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
            title="Best Economy Rates (Min 20 Overs)"
        )
        fig_econ.update_traces(textposition='outside')
        fig_econ.update_layout(height=450, yaxis_title="")
        st.plotly_chart(apply_chart_theme(fig_econ), use_container_width=True)
    else:
        st.info("No data available.")

with col_e2:
    if not filtered_bowlers.empty:
        # Exclude 9999 from averages
        valid_avgs = filtered_bowlers[filtered_bowlers['Bowling_Average'] < 9999]
        if not valid_avgs.empty:
            top_15_avg = valid_avgs.sort_values('Bowling_Average', ascending=True).head(15).sort_values('Bowling_Average', ascending=False)
            fig_avg = px.bar(
                top_15_avg,
                x='Bowling_Average',
                y='bowler',
                orientation='h',
                color='Wickets',
                text='Bowling_Average',
                color_continuous_scale=[[0, SECONDARY], [1, ACCENT]],
                title="Best Bowling Averages"
            )
            fig_avg.update_traces(textposition='outside')
            fig_avg.update_layout(height=450, yaxis_title="")
            st.plotly_chart(apply_chart_theme(fig_avg), use_container_width=True)
        else:
            st.info("No average data available.")
    else:
        st.info("No data available.")

st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Section 3: Dot Ball Analysis
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">🛑 Pressure Builders</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Dot Ball Frequency</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

if not filtered_bowlers.empty:
    top_15_dots = filtered_bowlers.sort_values('Dot_Ball_Percentage', ascending=False).head(15).sort_values('Dot_Ball_Percentage', ascending=True)
    fig_dots = px.bar(
        top_15_dots,
        x='Dot_Ball_Percentage',
        y='bowler',
        orientation='h',
        color='Wickets',
        text='Dot_Ball_Percentage',
        color_continuous_scale=[[0, SURFACE], [1, PRIMARY]],
        title="Top Dot Ball Bowlers (%)"
    )
    fig_dots.update_traces(textposition='outside', texttemplate='%{text}%')
    fig_dots.update_layout(height=450, yaxis_title="", xaxis_title="Dot Ball %")
    st.plotly_chart(apply_chart_theme(fig_dots), use_container_width=True)
else:
    st.info("No dot ball data available.")

st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Section 4: Seasonal Trends
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">📈 Seasonal Trends</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Bowling Performance Over Time</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

col_t1, col_t2 = st.columns(2)

if not del_df.empty and 'season' in del_df.columns:
    valid_wkts_df = del_df[(del_df['is_wicket'] == 1) & (~del_df['dismissal_kind'].astype(str).str.lower().isin(['run out', 'retired hurt']))]
    wkts_season = valid_wkts_df.groupby('season')['is_wicket'].count().reset_index(name='Total Wickets')
    wkts_season['season'] = wkts_season['season'].astype(int)

    del_df['byes'] = pd.to_numeric(del_df.get('byes', 0)).fillna(0)
    del_df['legbyes'] = pd.to_numeric(del_df.get('legbyes', 0)).fillna(0)
    
    runs_season = del_df.groupby('season').agg(
        Balls=('is_legal_delivery', 'sum'),
        Total_Runs=('total_runs', 'sum'),
        Byes=('byes', 'sum'),
        Legbyes=('legbyes', 'sum')
    ).reset_index()
    runs_season['season'] = runs_season['season'].astype(int)
    runs_season['Runs_Conceded'] = runs_season['Total_Runs'] - runs_season['Byes'] - runs_season['Legbyes']
    runs_season['Avg Economy'] = np.where(runs_season['Balls'] > 0, (runs_season['Runs_Conceded'] * 6) / runs_season['Balls'], 0.0).round(2)
    
    with col_t1:
        if not wkts_season.empty:
            fig_st1 = px.bar(
                wkts_season,
                x='season',
                y='Total Wickets',
                text='Total Wickets',
                color='Total Wickets',
                color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
                title="Total Wickets Per Season"
            )
            fig_st1.update_traces(textposition='outside')
            fig_st1.update_layout(height=400, xaxis=dict(type='category', title=""))
            st.plotly_chart(apply_chart_theme(fig_st1), use_container_width=True)
        else:
            st.info("No seasonal wicket data.")

    with col_t2:
        if not runs_season.empty:
            fig_st2 = px.line(
                runs_season,
                x='season',
                y='Avg Economy',
                markers=True,
                title="Average Economy Rate Per Season",
            )
            fig_st2.update_traces(line_color=ACCENT, marker=dict(size=8))
            fig_st2.update_layout(height=400, xaxis=dict(type='category', title=""))
            st.plotly_chart(apply_chart_theme(fig_st2), use_container_width=True)
        else:
            st.info("No seasonal economy data.")
else:
    st.info("Seasonal trends unavailable.")

st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Section 5: Phase-wise Bowling
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">⚡ Match Phase Performance</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Powerplay vs Middle Overs vs Death</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

def calc_phase_stats(df, phase):
    if 'phase' not in df.columns:
        return 0, 0, 0
    pdf = df[df['phase'] == phase]
    if pdf.empty:
        return 0, 0, 0
    
    w = pdf[(pdf['is_wicket'] == 1) & (~pdf['dismissal_kind'].astype(str).str.lower().isin(['run out', 'retired hurt']))].shape[0]
    balls = pdf['is_legal_delivery'].sum()
    runs = (pdf['total_runs'] - pd.to_numeric(pdf.get('byes', 0)).fillna(0) - pd.to_numeric(pdf.get('legbyes', 0)).fillna(0)).sum()
    dots = pdf[(pdf['is_dot_ball'] == 1) & (pdf['is_legal_delivery'] == 1)].shape[0]
    
    econ = round((runs * 6) / balls, 2) if balls > 0 else 0.0
    dot_pct = round((dots / balls) * 100, 2) if balls > 0 else 0.0
    return w, econ, dot_pct

pp_w, pp_e, pp_d = calc_phase_stats(del_df, "Powerplay")
mo_w, mo_e, mo_d = calc_phase_stats(del_df, "Middle Overs")
do_w, do_e, do_d = calc_phase_stats(del_df, "Death Overs")

p1, p2, p3 = st.columns(3)
with p1:
    metric_card("Powerplay", f"{pp_w} Wickets", icon="⚔️", subtitle=f"Econ: {pp_e} | Dot: {pp_d}%")
with p2:
    metric_card("Middle Overs", f"{mo_w} Wickets", icon="⚖️", subtitle=f"Econ: {mo_e} | Dot: {mo_d}%")
with p3:
    metric_card("Death Overs", f"{do_w} Wickets", icon="☠️", subtitle=f"Econ: {do_e} | Dot: {do_d}%")

phase_w_df = pd.DataFrame({
    'Phase': ['Powerplay', 'Middle Overs', 'Death Overs'],
    'Wickets': [pp_w, mo_w, do_w]
})

if phase_w_df['Wickets'].sum() > 0:
    fig_pw = px.bar(
        phase_w_df,
        x='Phase',
        y='Wickets',
        color='Phase',
        text='Wickets',
        color_discrete_sequence=[SECONDARY, PRIMARY, ACCENT],
        title="Total Wickets by Match Phase"
    )
    fig_pw.update_traces(textposition='outside')
    fig_pw.update_layout(height=400, xaxis_title="", showlegend=False)
    st.plotly_chart(apply_chart_theme(fig_pw), use_container_width=True)
else:
    st.info("No phase data available.")

st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Section 6: Dismissal Analysis
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">🎯 Dismissal Breakdown</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Types of Wickets Taken</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

if not del_df.empty:
    dismissals = del_df[(del_df['is_wicket'] == 1) & (~del_df['dismissal_kind'].astype(str).str.lower().isin(['retired hurt']))]
    if not dismissals.empty:
        diss_counts = dismissals['dismissal_kind'].value_counts().reset_index()
        diss_counts.columns = ['Dismissal Type', 'Count']
        
        fig_diss = px.pie(
            diss_counts,
            names='Dismissal Type',
            values='Count',
            hole=0.55,
            color_discrete_sequence=PALETTE,
            title="Dismissal Types Breakdown"
        )
        fig_diss.update_traces(textinfo="percent+label")
        fig_diss.update_layout(height=450)
        st.plotly_chart(apply_chart_theme(fig_diss), use_container_width=True)
    else:
        st.info("No dismissal data available.")

st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Section 7: Data Table
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">📋 Complete Bowler Statistics</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Top 50 Filtered Profile</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

if not filtered_bowlers.empty:
    table_cols = ["bowler", "Wickets", "Overs", "Economy", "Bowling_Average", "Strike_Rate", "Dot_Balls", "Dot_Ball_Percentage"]
    
    # Replace 9999 with NaN or None for clean display
    display_df = filtered_bowlers.sort_values('Wickets', ascending=False).head(50)[table_cols].copy()
    display_df['Bowling_Average'] = display_df['Bowling_Average'].replace(9999.0, np.nan)
    display_df['Strike_Rate'] = display_df['Strike_Rate'].replace(9999.0, np.nan)
    
    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
    )
else:
    st.info("No data for table display.")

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
            CPIS &nbsp;·&nbsp; Bowling Intelligence Suite &nbsp;·&nbsp; Powered by Cricsheet Engine
        </p>
        """
    ),
    unsafe_allow_html=True,
)
