# CURRENT_PROGRESS.md

# CPIS Development Progress

Version: 3.0

Last Updated: August 2026

---

# Project Status

Current Phase

Architecture Remediation + Premium Dashboard, Pass 2

Current Milestone

Milestone 4

Project Completion

Approximately 75%

Note: the previous version of this document (v2.0) significantly
overstated what was actually wired up and working — several items
marked complete were empty files, silently-broken filters, or logic
duplicated (with subtly different bugs) across every page. This version
reflects what was verified by actually running the code (pytest,
streamlit.testing.v1.AppTest, and direct execution), not what the code
was intended to do.

---

# Completed Milestone 1 — Data Pipeline

✅ Cricsheet JSON Dataset Collected (1,243 matches)

✅ JSON Parser — match/delivery/reference parsers, schema-validated

✅ Data Cleaning — franchise/venue standardization, feature derivation

✅ Raw Dataset Validation — `src/parsers/validator.py` (was a 0-byte
file in v2.0 despite being marked done; now real and wired into
`json_parser.py`'s `main()`)

---

# Completed Milestone 2 — Analytics Engine

✅ Centralized, on-demand analytics layer (`src/analytics/`):
`player_analytics.py`, `team_analytics.py`, `venue_analytics.py`,
`match_analytics.py` — pure functions, no Streamlit dependency, unit
tested. This is new in v3.0: in v2.0 every dashboard page independently
recalculated the same statistics inline, with inconsistent (sometimes
wrong) logic each time.

✅ Deterministic intelligence layer (`src/intelligence/`):
`rankings.py` and `insights.py` (qualified leaderboards and rules-based
league insights); `scouting.py`/`recommendation.py` are documented
`NotImplementedError` stubs, not silently empty files.

✅ Offline batch aggregate pipelines (`src/analytics/player_stats.py`,
`src/analytics/{batting,bowling}/*_stats.py`) — fixed broken imports and
an empty required function that made the bowling pipeline crash; kept
as a standalone reproducible export, not the dashboard's source of truth
for anything filterable.

---

# Completed Milestone 3 — Visualization & Design System

✅ Theme (`src/visualizations/theme.py`)

✅ Cards (`src/visualizations/cards.py`)

✅ Charts (`src/visualizations/charts.py`)

✅ Layout helpers (`src/visualizations/layouts.py`) — new in v3.0;
was a 0-byte file, so every page duplicated the same section-header
HTML block inline.

✅ Table/formatting helpers (`src/visualizations/tables.py`) — new in
v3.0; provides `format_number`/`format_percent` (render `None` as
"N/A", never a fabricated number) and CSV export.

---

# Completed Milestone 4 — Dashboard Pages

✅ Home Dashboard — dynamic season range (was hardcoded "2008 – 2026"
in three places), N/A-safe KPI strip.

✅ Player Analytics — Batting/Bowling tabs, phase splits, season
trends, match-by-match log with CSV export. Business logic (strike
rate, average, economy, role classification, impact score) moved out
of the page and into `player_analytics.py`.

✅ Batting Analytics / Bowling Analytics — rebuilt on qualified
leaderboards with minimum-balls thresholds; phase specialists (best
Powerplay/Middle/Death performers) added. Removed an undeclared
`matplotlib` dependency that crashed the Batting page on any
environment where matplotlib wasn't installed by accident.

✅ Team Analytics — win/loss record, head-to-head, toss impact, season
trends. Fixed a bug where every card function's return value (`None`)
was being double-wrapped in `st.markdown()`, leaving 8 stray literal
"None" blocks on the page.

✅ Venue Analytics — scoring profile, bat-first/chase split, phase
economy, top performers. Same "None" block bug fixed (9 instances).

✅ Match Explorer — scorecard, worm chart, Manhattan chart,
over-by-over table. Core scorecard math extracted to
`match_analytics.py`.

✅ Comparison — extended from a hardcoded 2-player-only comparison to
2–4 players via multiselect; fixed a bug where the season filter
affected the trend charts but silently left the headline comparison
table showing unfiltered career totals.

✅ AI Insights — rebuilt on the intelligence layer; fixed a dead
"Season Filter" control that was read but never used anywhere in the
page. Explicitly documents that there is no LLM behind it.

---

# Pending / Not Yet Built

Matches

⬜ Partnership breakdowns

⬜ Fall-of-wicket timeline (beyond the existing Manhattan chart)

Phases

⬜ Dedicated Powerplay/Middle/Death standalone pages — phase analytics
currently lives inside Player, Batting, Bowling, and Venue pages
rather than as separate top-level pages

Seasons

⬜ Dedicated era-comparison page (AI Insights currently surfaces
season-level insights, but there's no side-by-side era view)

AI

⬜ Actual RAG/LLM layer — `src/intelligence/rankings.py` returns
structured (list-of-dict) output specifically so a future natural-
language layer can consume it without needing pandas, but that layer
does not exist yet

⬜ `scouting.py` / `recommendation.py` real implementations (currently
documented interface stubs)

Infrastructure

⬜ DuckDB migration — not needed yet at this dataset size, but the
analytics layer already operates on DataFrames so this would be a
`data_loader.py` change, not an analytics rewrite

---

# Known Issues

None currently known to be broken. Validated via: 101 pytest tests
(analytical-correctness assertions, not just "does it run"),
`streamlit.testing.v1.AppTest` across every page (catches real
rendering exceptions and silent-garbage-output bugs that a plain script
execution can't), and a live `streamlit run` smoke test.

If you find something broken, it either regressed after this pass or
wasn't covered by the above — please add a test that would have caught
it before fixing it.

---

# Development Principles

Finish one page completely before starting the next.

Never duplicate analytics logic — if two pages need the same statistic,
it belongs in `src/analytics/`, not copy-pasted.

Always reuse visualization components.

Maintain consistent design language.

Every ratio/average with an undefined denominator returns `None`, never
a fabricated placeholder number.

Verify with a real test (pytest or AppTest) before marking anything
complete — the fastest way this document became inaccurate in v2.0 was
marking things "✅ done" based on the code existing, not on it having
been run.

---

# End of Current Progress
