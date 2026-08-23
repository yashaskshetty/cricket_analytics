# CPIS — Cricket Performance Intelligence System

An IPL analytics platform built on ball-by-ball Cricsheet data (2008–2026), with a Streamlit
dashboard, a from-scratch data pipeline (raw JSON → cleaned → aggregated), and a centralized
analytics layer shared by every page.

## Project Overview

CPIS parses Cricsheet's IPL match JSON files into ball-by-ball and match-level datasets, cleans
and standardizes them (franchise renames, venue name normalization, phase classification), and
serves the result through a multi-page Streamlit dashboard covering players, batting, bowling,
teams, venues, matches, head-to-head comparison, and deterministic league insights.

The current dataset: **1,243 matches**, **295,732 deliveries**, **15 teams**, **37 venues**,
seasons **2008–2026**.

## Features

- **Home** — league-wide KPIs, run/wicket/toss trends, dynamic insight callouts.
- **Players** — career/filtered batting & bowling profiles, phase splits, season trends,
  match logs with CSV export.
- **Batting / Bowling Analytics** — qualified leaderboards (minimum-balls thresholds so small
  samples can't produce misleading rankings), phase specialists, seasonal trends.
- **Teams** — win/loss record, head-to-head, toss impact, season-by-season form.
- **Venues** — scoring profile, bat-first vs. chase splits, phase economy, top performers.
- **Matches** — single-match scorecard, worm chart, Manhattan chart, over-by-over breakdown.
- **Comparison** — 2–4 player comparison with radar charts, or team-vs-team head-to-head.
- **AI Insights** — deterministic, rules-based league insights and rankings. **There is no
  language model behind this page** (see [AI Insights honesty](#ai-insights-honesty) below);
  it's architected so a future RAG/LLM layer could consume the same structured outputs.

## Architecture

```
data/raw/json/  (Cricsheet source)
        │  src/json_parser.py + src/parsers/*.py
        ▼
data/interim/*.csv
        │  src/data_cleaning.py
        ▼
data/processed/*.csv  (matches_cleaned, deliveries_cleaned, + aggregate CSVs)
        │  utils/data_loader.py  (cached load)
        ▼
src/analytics/*.py   (pure, on-demand, filter-aware statistics — no Streamlit import)
        │
        ├── src/intelligence/*.py   (rankings/insights built on the analytics layer)
        │
        ▼
src/visualizations/*.py  (theme, cards, charts, layouts, tables — no business logic)
        ▼
dashboard/pages/*.py   (Streamlit presentation only)
```

**The rule that matters most in this codebase:** dashboard pages never compute a statistic
themselves — they call a function in `src/analytics/` (or `src/intelligence/` for rankings and
insights) and render the result. This was the single biggest architecture problem found during
the last cleanup pass (every page independently recalculating strike rate, averages, economy,
etc., with subtly different — sometimes wrong — logic each time) and is now the load-bearing
convention. If you're adding a new statistic, it belongs in an analytics module with a unit
test, not inline in a page.

| Layer | Location | Responsibility |
|---|---|---|
| Ingestion | `src/parsers/`, `src/json_parser.py` | Parse Cricsheet JSON → flat records |
| Validation | `src/parsers/validator.py` | Schema/sanity checks on parser output |
| Cleaning | `src/data_cleaning.py` | Dedup, standardize names, derive features (phase, boundaries, dot balls) |
| Analytics | `src/analytics/*.py` | Pure, on-demand statistics; no Streamlit dependency; unit-testable |
| Intelligence | `src/intelligence/*.py` | Rankings and deterministic insights built on the analytics layer |
| Visualization | `src/visualizations/*.py` | Theme, reusable cards/charts/layout/table helpers |
| Presentation | `dashboard/*.py` | Streamlit pages — layout and filtering only |
| Business logic (legacy) | `utils/metrics.py` | Home-page KPI helpers (older module, same no-fabrication rules apply) |

### On-demand vs. batch analytics

There are two kinds of analytics code in this repo, and they exist for different reasons:

- **`src/analytics/{player,team,venue,match}_analytics.py`** — pure functions that take an
  already-loaded (and possibly already-filtered by season/venue/opponent) DataFrame and return
  statistics. This is what every dashboard page calls, because it has to respond to whatever
  filters the user has selected.
- **`src/analytics/player_stats.py`, `src/analytics/{batting,bowling}/*.py`** — offline batch
  pipelines that pre-aggregate career-long stats to `data/processed/{player,batter,bowler}_stats.csv`.
  These are kept for reproducibility and as a standalone reference export, but the dashboard
  does not depend on them for anything filterable — a static CSV can't respond to a season
  filter, which is exactly the bug this cleanup found and fixed in several pages.

## Dataset

Source: [Cricsheet](https://cricsheet.org/) IPL ball-by-ball JSON, one file per match.

| File | Rows | Description |
|---|---|---|
| `data/processed/matches_cleaned.csv` | 1,243 | One row per match |
| `data/processed/deliveries_cleaned.csv` | 295,732 | One row per legal/illegal delivery |
| `data/processed/player_stats.csv` | ~816 | Career batting/bowling/fielding aggregate |
| `data/processed/batter_stats.csv` / `bowler_stats.csv` | ~738 / ~577 | Career batting/bowling aggregate (offline pipeline, see above) |
| `data/processed/team_stats.csv` | 15 | Career team record |
| `data/processed/venue_stats.csv` | 58 | Career venue scoring profile |

`data/raw/json/` and `data/interim/` are **not** committed to git (see `.gitignore`) — they're
~137MB combined and fully reproducible by re-running the pipeline against a Cricsheet download.
`data/processed/` **is** committed so the dashboard runs immediately after cloning.

## Technology Stack

- **Python 3.13/3.14**, **pandas 3.0.3**, **NumPy 2.4.6** — data pipeline and analytics
- **Streamlit 1.58.0** — dashboard
- **Plotly 6.8.0** — charts
- **pytest 9.1.1** — test suite

Exact pins live in `dashboard/requirements.txt` (runtime) and `requirements-dev.txt` (+ pytest).

## Installation

```bash
git clone <this-repo>
cd cricket_analytics
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r dashboard/requirements.txt
# for running the test suite too:
pip install -r requirements-dev.txt
```

If your platform doesn't have `venv`/`pip` preinstalled (e.g. a bare Debian/Ubuntu container),
you'll need `python3-venv`/`python3-pip` from your system package manager first, or bootstrap
pip manually with `curl https://bootstrap.pypa.io/get-pip.py | python3 -`.

## Running Locally

```bash
streamlit run dashboard/app.py
```

Then open the URL Streamlit prints (defaults to `http://localhost:8501`). The sidebar page list
covers Players, Batting, Bowling, Teams, Venues, Matches, Comparison, and AI Insights.

The dashboard reads directly from `data/processed/*.csv`. If you want to regenerate that data
from raw Cricsheet JSON (e.g. after adding new seasons), run the pipeline in order from `src/`:

```bash
cd src
python3 json_parser.py            # raw JSON -> data/interim/
python3 data_cleaning.py          # data/interim/ -> data/processed/{matches,deliveries}_cleaned.csv
python3 -m analytics.player_stats     # -> player_stats.csv
python3 -m analytics.team_stats       # -> team_stats.csv
python3 -m analytics.venue_stats      # -> venue_stats.csv
python3 -m analytics.batting.batter_stats   # -> batter_stats.csv
python3 -m analytics.bowling.bowler_stats   # -> bowler_stats.csv
```

Note the two different invocation styles: `json_parser.py` and `data_cleaning.py` use
`from parsers.match_parser import ...`-style imports and are meant to be run directly from
inside `src/`. The `analytics/` submodules use fully package-qualified imports
(`from analytics.batting.batting_base import ...`) and must be run with `python3 -m` from
inside `src/` so `analytics` resolves as a package.

## Dashboard Pages

| Page | File | What it shows |
|---|---|---|
| Home | `dashboard/app.py` | Product identity hero, live dataset readout, data-derived intelligence feed, league trend/win/toss charts |
| Players | `dashboard/pages/players.py` | Tabbed intelligence profile: overview + scouting summary, batting/bowling deep dives (season, phase, venue, opposition), percentile ranking, model-generated form projection |
| Batting Analytics | `dashboard/pages/batting.py` | Qualified leaderboards, phase heatmap, average-vs-strike-rate quadrant |
| Bowling Analytics | `dashboard/pages/bowling.py` | Qualified leaderboards, phase heatmap, economy-vs-average quadrant |
| Teams | `dashboard/pages/teams.py` | Win/loss record, six-axis strength radar (batting/bowling/powerplay/death/chase/defend), head-to-head, toss impact |
| Venues | `dashboard/pages/venues.py` | Scoring profile, bat-first/chase split, phase economy |
| Matches | `dashboard/pages/matches.py` | Tabbed match-analysis workflow: progression (worm/Manhattan/run-rate), performances, wickets & overs, match details |
| Comparison | `dashboard/pages/comparison.py` | Player-vs-player or team-vs-team, rendered as visual vs-bars rather than a table |
| Intelligence Layer | `dashboard/pages/intelligence.py` | Rankings (deterministic); model-generated form projection, match win-probability, and batter similarity with real evaluation metrics; **Ask CPIS** — a natural-language query interface (head-to-head, bowler-type matchups, venue/season/phase-scoped superlatives, chase/defend strength, conversational follow-ups) rendered as a structured, multi-turn intelligence feed |

## Analytics Methodology

Cricket-correctness conventions applied consistently across the analytics layer:

- **Balls faced/bowled** always means legal deliveries (`is_legal_delivery == 1`); wides and
  no-balls are excluded.
- **Bowling wickets** exclude run-outs and retirements (`NON_BOWLER_DISMISSALS` in
  `player_analytics.py`) — standard cricket convention credits those to the fielding side, not
  the bowler.
- **Batting dismissals** are counted from `player_out` directly, not from rows where the player
  was the one facing the ball — a run-out at the non-striker's end still ends that batter's
  innings even though the delivery's `batter` column is the other player. (This was a real bug
  found and fixed during the last cleanup: it undercounted dismissals and inflated averages.)
- **Undefined ratios return `None`, never a fabricated number.** A batting average with zero
  dismissals, an economy rate with zero balls bowled, a win percentage with zero decided
  matches — all `None`, rendered as "N/A" by the UI layer (`format_number`/`format_percent` in
  `src/visualizations/tables.py`). Nothing in this codebase should ever show a placeholder
  number that looks like real data.
- **Qualification thresholds** (minimum balls faced/bowled, minimum matches/overs) gate every
  leaderboard and "best X" ranking so a two-ball cameo can't produce a 300 strike rate at the
  top of a chart.
- **Match phases**: Powerplay (overs 1–6), Middle Overs (7–15), Death Overs (16–20) — fixed T20
  boundaries, appropriate here since the dataset is 100% T20 (IPL).

### Intelligence layer honesty

The Intelligence Layer page (`dashboard/pages/intelligence.py`) draws on two genuinely different
kinds of output, and never blurs them:

- **Deterministic, rules-based** (`src/intelligence/{insights,rankings,query_router,
  bowler_styles,player_aliases}.py`): rankings, league insights, and the natural-language query
  router (Ask CPIS). No model, no randomness — every number traces back to a real aggregation in
  `src/analytics/*.py`. The router recognizes head-to-head matchups, bowler-type breakdowns,
  venue/season/phase-scoped superlatives (including centuries, fifties, sixes, fours, highest
  individual score, and single-innings bowling figures), chase/defend team strength, and
  conversational follow-ups ("what about strike rate?" resolves against whichever player/team was
  last discussed), calling a real function for each; unrecognized or genuinely ambiguous questions
  say so honestly rather than guessing. Players resolve from bare surnames too ("Kohli", "Dhoni") —
  if a surname is shared by several players, it resolves to whichever has overwhelmingly more
  career activity in this dataset (a real, computed margin, not a coin-flip guess) and otherwise
  declines rather than picking one; a small blocklist stops common English words that happen to
  collide with a surname ("more", "head", "root", ...) from being misread as a player. Teams
  resolve from common abbreviations and pre-rename names too (`TEAM_ALIASES` in
  `query_router.py`: "CSK", "MI", "RCB", "Delhi Daredevils", ...). Bowler-type analysis
  (`bowler_styles.py`) uses a small curated reference table
  for bowling arm/type — Cricsheet's ball-by-ball data has no such metadata at all — with
  coverage always reported so partial categorization is never presented as complete. Player-name
  resolution (`player_aliases.py`) uses a similarly curated reference table (~150 players, drawn
  from this dataset's real top run-scorers and wicket-takers) mapping well-known players' full
  names ("Virat Kohli") to Cricsheet's scorecard-abbreviated form ("V Kohli"), since
  the raw data carries no full names at all (checked directly against `info.registry.people` in
  the raw match JSON); every alias target is re-verified against the current player pool at
  lookup time, so an alias can never resolve to a player who isn't actually there. This
  deterministic path is the fallback: when `CPIS_LLM_PROVIDER` is set (e.g. `CPIS_LLM_PROVIDER=anthropic`,
  with `pip install anthropic` and `ANTHROPIC_API_KEY` set — see `query_router.py`), Ask CPIS
  instead routes through Claude with tool-calling against the same real analytics functions, so it
  can handle free-form phrasing beyond the fixed pattern set while still being unable to cite a
  number it didn't get from a tool result. If the LLM call fails for any reason, the page falls
  back to this pattern router automatically.
- **Model-generated** (`src/intelligence/prediction.py`): a from-scratch (no scikit-learn)
  recency-weighted form projection, a logistic-regression match win-probability model, and an
  unsupervised nearest-neighbor batter-similarity model. The two supervised models are trained
  and evaluated on real historical data with leakage-safe, chronological train/test splits, and
  every prediction is shown next to its actually-measured evaluation metric (MAE vs. baseline;
  accuracy and log-loss vs. a coin-flip baseline) — including the honest, unflattering result
  that the win-probability model does not clearly beat a majority-class baseline on this dataset
  (team win-rate differential and toss outcome carry genuinely weak signal for T20 outcomes;
  verified via raw feature correlation, not assumed). The similarity model is unsupervised, so it
  deliberately reports no accuracy figure — there's no ground-truth "correct" similar player to
  measure against, and fabricating one would violate this project's "never fabricate" rule more
  than the honest omission does. Nothing here fabricates a confidence or accuracy figure.

`src/intelligence/scouting.py` and `recommendation.py` are documented, `NotImplementedError`
stubs describing an intended future design (percentile-based scouting reports, phase-split
matchup analysis) — not fake functionality, and not silently empty either.

## Data Pipeline

```
data/raw/json/*.json  (Cricsheet, 1,243 match files)
        │  src/parsers/{match,delivery,reference}_parser.py + src/json_parser.py
        │  src/parsers/validator.py validates schema before writing output
        ▼
data/interim/{matches,deliveries}.csv
        │  src/data_cleaning.py
        │    - drops duplicate/invalid rows (missing match_id, orphan deliveries,
        │      impossible over/ball/innings numbers)
        │    - standardizes franchise names (e.g. Delhi Daredevils -> Delhi Capitals;
        │      genuinely different franchises like Gujarat Lions / Gujarat Titans are
        │      never merged) and venue/city names (e.g. "Eden Gardens" / "Eden Gardens,
        │      Kolkata" and three raw spellings of M Chinnaswamy Stadium all collapse to
        │      one canonical string per ground -- see VENUE_NAME_REPLACEMENTS -- so a
        │      ground's matches are never silently split across rows by spelling alone)
        │    - derives is_four/is_six/is_boundary/is_dot_ball/is_legal_delivery, phase,
        │      chasing/defending team, win margins, season_year
        ▼
data/processed/{matches,deliveries}_cleaned.csv
        │  src/analytics/{player_stats,team_stats,venue_stats}.py,
        │  src/analytics/{batting,bowling}/*_stats.py
        ▼
data/processed/{player,batter,bowler,team,venue}_stats.csv
```

## Testing

```bash
pip install -r requirements-dev.txt
pytest
```

186 tests across `tests/`, organized by module (`test_player_analytics.py`,
`test_team_analytics.py`, `test_venue_analytics.py`, `test_match_analytics.py`,
`test_data_cleaning.py`, `test_parsers.py`, `test_metrics.py`, `test_rankings_insights.py`,
`test_validator.py`, `test_prediction.py`, `test_query_router.py`). Every test asserts a specific, hand-computed expected value against a
small synthetic fixture (`tests/conftest.py`) — none of them just check "does it run without
crashing." Coverage includes division-by-zero/undefined-ratio handling, empty datasets, missing
columns, invalid records, and two real regression tests for bugs found and fixed during the
last cleanup (a batting-average dismissal-counting bug, and a parser schema mismatch that left
several match fields silently empty in production).

Dashboard pages are separately validated with `streamlit.testing.v1.AppTest`, which runs a page
in a real simulated Streamlit session (unlike a plain script execution, this catches rendering
bugs — e.g. a helper that returns `None` after already rendering itself internally, which
silently left literal "None" text blocks on two pages until AppTest caught it).

## Future Scope

- Wire `src/intelligence/scouting.py` and `recommendation.py` up to real percentile-based /
  phase-split analysis (interfaces and docstrings already describe the intended design).
- Partnership breakdowns and fall-of-wicket timelines on the Match Explorer page (currently:
  worm chart, Manhattan chart, top performers, over-by-over table).
- Migrate `data/processed/` from CSV to DuckDB if dataset size or query complexity grows enough
  to justify it; the analytics layer already operates on DataFrames, so this is a data_loader.py
  change, not an analytics-layer rewrite.

## Known Limitations

- `target_runs`/`target_overs` are not populated at the delivery level (the Cricsheet field
  exists but isn't wired through `delivery_parser.py`); IPL targets can be derived from the
  first innings' `total_match_runs` instead.
- `country` (per-match) is not populated — Cricsheet doesn't reliably supply it for a
  single-country domestic league like the IPL.
- `home_team`/`away_team` are intentionally always empty — IPL venues are frequently neutral,
  and inventing a home/away label would be a fabricated statistic, which this project
  deliberately avoids everywhere else.
- The offline batch pipelines in `src/analytics/{batting,bowling}/` have some functions that
  are written but not wired into their `main()` (`batting_context.py`'s opposition/venue splits,
  `bowling_context.py`'s match-result split) because the wiring wasn't load-bearing for any
  dashboard page and completing every combination was out of scope for this pass.
