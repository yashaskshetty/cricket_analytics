"""Shared pytest fixtures for the CPIS test suite.

Puts both the project root (for `src.*` / `utils.*` imports) and
`src/` (for `src/json_parser.py`'s own `from parsers.match_parser import
...` style imports, which assume src/ is on sys.path) on sys.path.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
for path in (PROJECT_ROOT, SRC_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))


DELIVERY_DEFAULTS = {
    "byes": 0,
    "legbyes": 0,
    "wides": 0,
    "noballs": 0,
    "penalty": 0,
    "is_four": 0,
    "is_six": 0,
    "is_boundary": 0,
    "is_dot_ball": 0,
    "is_extra": 0,
    "is_wicket": 0,
    "is_legal_delivery": 1,
    "dismissal_kind": None,
    "player_out": None,
    "non_striker": None,
    "phase": "Powerplay",
    "extras_runs": 0,
}


def make_deliveries(rows: list[dict]) -> pd.DataFrame:
    """Build a deliveries-shaped DataFrame, filling any unspecified columns
    (and any unspecified cells in a partially-specified column, e.g. only
    some rows setting `phase`) with cricket-neutral defaults so tests only
    need to spell out what actually matters for the scenario under test.
    """
    columns = ["match_id", "inning", "over", "ball", "batting_team", "bowling_team",
               "batter", "bowler", "batter_runs", *DELIVERY_DEFAULTS.keys()]
    frame = pd.DataFrame(rows, columns=columns)
    for column, default in DELIVERY_DEFAULTS.items():
        if column not in frame.columns:
            frame[column] = default
        else:
            frame[column] = frame[column].where(frame[column].notna(), default)
    if "batter_runs" not in frame.columns:
        frame["batter_runs"] = 0
    if "total_runs" not in frame.columns:
        frame["total_runs"] = frame["batter_runs"] + frame["extras_runs"]
    return frame


@pytest.fixture
def deliveries_factory():
    return make_deliveries


@pytest.fixture
def toy_deliveries() -> pd.DataFrame:
    """A small, hand-verifiable two-innings match.

    Match 1001, Innings 1 (Team A bat, Team B bowl), Powerplay over 1:
      - Alice faces 3 legal balls: 4, 1, 0 (dot) = 5 runs off 3 balls.
      - Alice is run out attempting a second run while Bob is on strike
        for the 4th ball (Bob's own delivery: dot ball, but player_out
        is Alice, the non-striker) -- this is the exact scenario that
        undercounts dismissals if you only look at rows where
        `batter == player`.
      - Bob faces 2 legal balls after Alice's run-out: 6, 1 = 7 runs.
      - Bowler: Xavier for all of innings 1.

    Innings 2 (Team B bat, Team A bowl), Middle Overs (over_display 10):
      - Yusuf faces 6 legal balls, is bowled by Zack on the 6th (a real
        bowler-credited wicket): 1, 1, 4, 0, 0, 0 = 6 runs off 6 balls,
        3 of them dot balls.
    """
    rows = [
        # Innings 1 -- Alice batting, Bob non-striker, Xavier bowling
        {"match_id": 1001, "inning": 1, "over": 0, "ball": 1, "batting_team": "Team A",
         "bowling_team": "Team B", "batter": "Alice", "bowler": "Xavier",
         "batter_runs": 4, "is_four": 1},
        {"match_id": 1001, "inning": 1, "over": 0, "ball": 2, "batting_team": "Team A",
         "bowling_team": "Team B", "batter": "Alice", "bowler": "Xavier",
         "batter_runs": 1},
        {"match_id": 1001, "inning": 1, "over": 0, "ball": 3, "batting_team": "Team A",
         "bowling_team": "Team B", "batter": "Alice", "bowler": "Xavier",
         "batter_runs": 0, "is_dot_ball": 1},
        # Bob is on strike, but Alice (non-striker) is run out attempting a run.
        {"match_id": 1001, "inning": 1, "over": 0, "ball": 4, "batting_team": "Team A",
         "bowling_team": "Team B", "batter": "Bob", "bowler": "Xavier",
         "batter_runs": 0, "is_dot_ball": 1, "is_wicket": 1,
         "dismissal_kind": "run out", "player_out": "Alice"},
        {"match_id": 1001, "inning": 1, "over": 0, "ball": 5, "batting_team": "Team A",
         "bowling_team": "Team B", "batter": "Bob", "bowler": "Xavier",
         "batter_runs": 6, "is_six": 1},
        {"match_id": 1001, "inning": 1, "over": 0, "ball": 6, "batting_team": "Team A",
         "bowling_team": "Team B", "batter": "Bob", "bowler": "Xavier",
         "batter_runs": 1},
        # Innings 2 -- Yusuf batting, Zack bowling, Middle Overs
        {"match_id": 1001, "inning": 2, "over": 9, "ball": 1, "batting_team": "Team B",
         "bowling_team": "Team A", "batter": "Yusuf", "bowler": "Zack",
         "batter_runs": 1, "phase": "Middle Overs"},
        {"match_id": 1001, "inning": 2, "over": 9, "ball": 2, "batting_team": "Team B",
         "bowling_team": "Team A", "batter": "Yusuf", "bowler": "Zack",
         "batter_runs": 1, "phase": "Middle Overs"},
        {"match_id": 1001, "inning": 2, "over": 9, "ball": 3, "batting_team": "Team B",
         "bowling_team": "Team A", "batter": "Yusuf", "bowler": "Zack",
         "batter_runs": 4, "is_four": 1, "phase": "Middle Overs"},
        {"match_id": 1001, "inning": 2, "over": 9, "ball": 4, "batting_team": "Team B",
         "bowling_team": "Team A", "batter": "Yusuf", "bowler": "Zack",
         "batter_runs": 0, "is_dot_ball": 1, "phase": "Middle Overs"},
        {"match_id": 1001, "inning": 2, "over": 9, "ball": 5, "batting_team": "Team B",
         "bowling_team": "Team A", "batter": "Yusuf", "bowler": "Zack",
         "batter_runs": 0, "is_dot_ball": 1, "phase": "Middle Overs"},
        {"match_id": 1001, "inning": 2, "over": 9, "ball": 6, "batting_team": "Team B",
         "bowling_team": "Team A", "batter": "Yusuf", "bowler": "Zack",
         "batter_runs": 0, "is_dot_ball": 1, "is_wicket": 1,
         "dismissal_kind": "bowled", "player_out": "Yusuf", "phase": "Middle Overs"},
    ]
    return make_deliveries(rows)


@pytest.fixture
def toy_matches() -> pd.DataFrame:
    return pd.DataFrame([
        {
            "match_id": 1001, "season": 2024, "team1": "Team A", "team2": "Team B",
            "venue": "Toy Stadium", "winner": "Team A", "result": "runs",
            "result_type": "runs", "result_margin": 5, "toss_winner": "Team A",
            "toss_decision": "bat", "win_by_runs": 5, "win_by_wickets": 0,
            "date": "2024-04-01",
        },
    ])
