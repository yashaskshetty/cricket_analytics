# TECHNICAL_ARCHITECTURE.md

# CPIS Technical Architecture

Version: 2.0

Last Updated: August 2026

---

# Overview

CPIS (Cricket Performance Intelligence System) is designed as a modular analytics platform that separates data engineering, analytics, visualization, and presentation into independent layers.

The architecture prioritizes:

- Maintainability
- Scalability
- Reusability
- Performance
- Clean code
- Separation of concerns

Every module has a single responsibility.

Business logic must never be tightly coupled with the Streamlit UI.

---

# System Architecture

Raw IPL Data

↓

JSON Parser

↓

Interim CSV

↓

Data Cleaning

↓

Processed CSV

↓

Data Loader

↓

Analytics Engine

↓

Visualization Layer

↓

Dashboard Pages

---

# Layered Architecture

Presentation Layer

Responsible for:

- Streamlit pages
- Navigation
- Layout
- User interactions

Location

dashboard/

---

Visualization Layer

Responsible for:

- Plotly charts
- Metric cards
- Tables
- Reusable dashboard components

Location

src/visualizations/

---

Analytics Layer

Responsible for:

- Batting analytics
- Bowling analytics
- Player analytics
- Team analytics
- Venue analytics
- Match analytics

Location

src/analytics/

---

Business Logic Layer

Responsible for:

- Metric calculations
- Statistics
- Rankings
- Derived insights

Location

utils/

---

Data Layer

Responsible for:

- Loading datasets
- Validation
- Caching
- Future database access

Location

utils/data_loader.py

---

Storage Layer

Current

CSV

Future

DuckDB

---

# Folder Responsibilities

dashboard/

Contains the complete Streamlit application.

dashboard/pages/

Individual dashboard pages.

src/parsers/

Parses Cricsheet JSON.

src/analytics/

All cricket analytics calculations. Two kinds, deliberately kept
separate:

- player_analytics.py / team_analytics.py / venue_analytics.py /
  match_analytics.py: pure, on-demand functions over an already-loaded
  (and possibly already-filtered) DataFrame. No Streamlit dependency.
  This is what every dashboard page calls.
- player_stats.py, batting/*.py, bowling/*.py: offline batch pipelines
  that pre-aggregate career-long stats to CSV. Kept for reproducibility,
  not used by the dashboard for anything that needs to respond to a
  filter (a static CSV can't).

src/visualizations/

Reusable UI components: theme.py (colors/typography), cards.py
(metric/hero/insight cards), charts.py (Plotly chart builders),
layouts.py (section headers, spacers, empty states), tables.py
(N/A-safe number formatting, CSV export).

src/intelligence/

Deterministic rankings and insights (rankings.py, insights.py) built on
top of src/analytics/ -- rules-based aggregation, not a language model.
scouting.py and recommendation.py are documented interface stubs for
future work, not implemented functionality.

utils/

Shared helper functions.

data/raw/

Original Cricsheet data.

data/interim/

Intermediate parsed data.

data/processed/

Final cleaned datasets.

reports/

Reports and exports.

models/

Machine Learning models.

docs/

Project documentation.

---

# Dashboard Architecture

Every page follows the same hierarchy.

Page Header

↓

KPI Cards

↓

Hero Visualization

↓

Insight Card

↓

Secondary Charts

↓

Tables

↓

Detailed Analytics

---

# Data Flow

Raw JSON

↓

Parser

↓

Cleaning

↓

Feature Engineering

↓

Processed Dataset

↓

Caching

↓

Analytics

↓

Visualization

↓

Dashboard

---

# Analytics Modules

Player Analytics

Career

Season

Phase

Opponent

Venue

Recent Form

Batting Analytics

Runs

Strike Rate

Average

Boundary %

Consistency

Bowling Analytics

Economy

Strike Rate

Average

Dot Ball %

Phase Analysis

Team Analytics

Wins

Batting

Bowling

Home vs Away

Venue Analytics

Par Score

Average Score

Win %

Phase Behaviour

Match Analytics

Timeline

Momentum

Scorecard

Partnerships

---

# Visualization Standards

Every chart must answer a cricket question.

Avoid decorative charts.

Prefer:

Line

Bar

Area

Scatter

Heatmap

Radar

Sankey

Waterfall

Box Plot

Violin Plot

Treemap

Avoid unnecessary pie charts.

---

# Design Standards

Dark Theme

Premium appearance

Consistent spacing

Consistent typography

Reusable cards

Responsive layout

Professional animations

---

# Coding Standards

PEP8

Small reusable functions

No duplicate logic

Type hints where practical

Meaningful names

Proper documentation

No hardcoded paths

No repeated calculations

Reuse analytics modules

---

# Performance Strategy

Use Streamlit cache.

Cache processed datasets.

Reuse Plotly templates.

Avoid recalculating metrics.

Load only required datasets.

Minimize dataframe copies.

---

# Scalability Strategy

Future migration

CSV

↓

DuckDB

↓

PostgreSQL

Visualization layer should remain unchanged.

Analytics layer should remain reusable.

---

# Intelligence Layer Status

Shipped: deterministic rankings/insights (src/intelligence/insights.py,
rankings.py), a deterministic pattern-based natural-language query
router (src/intelligence/query_router.py), a from-scratch recency-
weighted form-projection model, and a from-scratch logistic-regression
match win-probability model (both in src/intelligence/prediction.py,
trained/evaluated on real historical data with leakage-safe
chronological splits) -- all surfaced on dashboard/pages/intelligence.py.

Still future work: an actual LLM integration behind query_router.py's
CPIS_LLM_PROVIDER seam (currently inert -- the router always falls back
to its deterministic path), and player scouting reports / matchup
recommendations (scouting.py / recommendation.py are documented
NotImplementedError stubs describing the intended design).

Win Probability

Fantasy Team Optimizer

Scouting Engine (scouting.py stub exists, not implemented)

LLM Assistant

---

# Project Principles

Modularity

Maintainability

Readability

Performance

Professional UI

Reusable Components

Story-driven Analytics

Commercial Product Quality

---

# Architecture Rules

Do not place analytics inside Streamlit pages.

Do not create duplicate calculations.

Every chart should have a reusable function.

Every page should reuse components.

All data loading must go through data_loader.py.

Business logic must remain independent from UI.

Analytics modules should never depend on Streamlit.

---

# End of Technical Architecture