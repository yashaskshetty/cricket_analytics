# AI_CONTEXT.md

# CPIS (Cricket Performance Intelligence System)

Version: 2.0

Last Updated: August 2026

---

# Project Overview

CPIS (Cricket Performance Intelligence System) is a premium cricket analytics platform focused on Indian Premier League (IPL) analytics.

The project is inspired by the quality and usability of:

- Cricbuzz
- CREX
- CricViz
- ESPN Cricinfo StatsGuru
- SofaScore
- TradingView

The objective is NOT to copy these platforms.

The objective is to build an original, modern, production-quality cricket analytics platform that demonstrates professional software engineering, data analytics, visualization, and AI capabilities.

CPIS should feel like a commercial sports analytics product instead of a college dashboard.

---

# Project Vision

Build one of the most comprehensive IPL analytics platforms using open cricket data.

The platform should provide meaningful insights instead of simply displaying statistics.

Every page should answer real cricket questions through interactive visualizations and analytics.

---

# Primary Objectives

The project should demonstrate:

- Software Engineering
- Data Engineering
- Data Analytics
- Sports Analytics
- Data Visualization
- UI / UX Design
- Modular Software Architecture
- Machine Learning (Future)
- AI Generated Insights (Future)

---

# Target Users

CPIS is designed for:

- Cricket Fans
- Analysts
- Commentators
- Data Scientists
- Recruiters
- Students
- IPL Teams
- Coaches
- Scouts

---

# Technology Stack

## Frontend

- Streamlit

## Backend

- Python

## Data Processing

- Pandas
- NumPy

## Visualization

- Plotly

## Dataset

- Cricsheet IPL Ball-by-Ball Dataset (2008–2026)

## Database

Current
- CSV

Future
- DuckDB

---

# Dataset Summary

Seasons
2008–2026

Matches
1243

Deliveries
295,732

Players
807

Teams
16

Venues
58

---

# Project Structure

dashboard/

Contains the Streamlit application.

dashboard/app.py

Main Home Dashboard.

dashboard/pages/

Contains all analytics pages.

src/

Contains business logic.

src/analytics/

Cricket analytics calculations.

src/parsers/

JSON parsing modules.

src/visualizations/

Reusable Plotly charts and UI components.

src/intelligence/

Future AI insights and recommendation engine.

utils/

Shared helper modules.

data/

Raw, interim and processed datasets.

database/

Future database implementation.

reports/

Project reports.

docs/

Project documentation.

---

# Architecture

The project follows a modular architecture.

Presentation Layer

Streamlit Dashboard

↓

Visualization Layer

Reusable Plotly Components

↓

Analytics Layer

Cricket Analytics Modules

↓

Utility Layer

Data Loading

↓

Processed Dataset

↓

Raw Dataset

---

# Data Flow

Cricsheet JSON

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

Dashboard

---

# Design Philosophy

CPIS is a read-first, click-second analytics platform.

The dashboard should explain the league before requiring user interaction.

Analytics should tell stories rather than simply display charts.

The interface should feel premium, modern and minimal.

Professional UI is preferred over adding unnecessary features.

---

# Product Principles

Every chart should answer a cricket question.

Every metric should provide context.

Every page should have one Hero Visualization.

Every Hero Visualization should have an Insight Card.

Tables should support the visualizations rather than replace them.

Navigation should follow entities:

Players

Teams

Venues

Matches

Seasons

Phases

Comparisons

AI

---

# Current Features

Implemented

- Data Parsing
- Data Cleaning
- Data Loader
- Dashboard Metrics
- League Statistics
- Team Statistics
- Venue Statistics
- Player Analytics
- Home Dashboard Version 1

In Progress

- Home Dashboard Version 2

Pending

- Batting Analytics
- Bowling Analytics
- Team Analytics
- Venue Analytics
- Match Analytics
- Comparison Dashboard
- AI Assistant

---

# Reusable Components

Metric Cards

Charts

Filters

Tables

Insight Cards

Section Headers

Navigation Components

Plotly Theme

Color Palette

Typography

---

# Coding Standards

Follow PEP8.

Use descriptive variable names.

Keep functions modular.

Avoid duplicate code.

Reuse existing modules.

Separate analytics from presentation.

Keep visualization logic inside visualization modules.

Avoid hardcoded values.

Document complex functions.

---

# Development Rules

Always read this document before making changes.

Always follow UX_BLUEPRINT.md.

Reuse analytics modules whenever possible.

Create reusable components.

Do not redesign the architecture.

Do not create duplicate implementations.

Maintain consistency across pages.

Keep the project modular.

---

# Current Milestone

Milestone 3

Premium Dashboard Development

Current Focus

Redesign Home Dashboard according to the UX Blueprint.

After Home Dashboard completion:

Player Dashboard

Team Dashboard

Venue Dashboard

Match Dashboard

Comparison Dashboard

AI Assistant

---

# Future Roadmap

Phase 1

Premium Dashboard

Phase 2

Advanced Analytics

Phase 3

Player Comparison

Phase 4

AI Insights

Phase 5

Predictive Models

Phase 6

DuckDB Integration

Phase 7

Deployment

---

# AI Instructions

Treat this file as the primary project context.

Before writing code:

Read:

- AI_CONTEXT.md
- UX_BLUEPRINT.md
- TECHNICAL_ARCHITECTURE.md
- CURRENT_PROGRESS.md
- TASK.md

The UX Blueprint is the design authority.

The Technical Architecture defines the engineering structure.

Do not redesign the project unless explicitly instructed.

Prefer improving existing modules over creating new ones.

Maintain production-quality code.

After every implementation:

- List every modified file.
- List every newly created file.
- Explain every change.
- Highlight any breaking changes.
- Suggest testing steps.
- Wait for approval before continuing.

---

# End of AI Context