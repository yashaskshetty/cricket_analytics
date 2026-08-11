"""Analytical-correctness tests for src/analytics/team_analytics.py."""

from __future__ import annotations

import pandas as pd
import pytest

from src.analytics import team_analytics as ta


@pytest.fixture
def matches():
    return pd.DataFrame([
        {"match_id": 1, "season": 2023, "team1": "A", "team2": "B", "winner": "A", "result": "runs", "toss_winner": "A"},
        {"match_id": 2, "season": 2023, "team1": "A", "team2": "C", "winner": "C", "result": "wickets", "toss_winner": "C"},
        {"match_id": 3, "season": 2023, "team1": "B", "team2": "A", "winner": None, "result": "no result", "toss_winner": "A"},
        {"match_id": 4, "season": 2024, "team1": "A", "team2": "B", "winner": "A", "result": "runs", "toss_winner": "B"},
    ])


class TestTeamRecord:
    def test_no_result_excluded_from_win_pct_denominator(self, matches):
        record = ta.team_record(matches, "A")
        # A played 4 matches: won vs B, lost vs C, no-result vs B, won vs B.
        assert record["matches"] == 4
        assert record["wins"] == 2
        assert record["no_results"] == 1
        assert record["losses"] == 1
        assert record["win_pct"] == pytest.approx(2 / 3 * 100, abs=0.01)

    def test_team_with_no_matches(self, matches):
        record = ta.team_record(matches, "Z")
        assert record["matches"] == 0
        assert record["win_pct"] is None

    def test_opponent_derivation_regardless_of_team1_team2_position(self, matches):
        played = ta.team_matches(matches, "A")
        opponents = set(played["opponent"])
        assert opponents == {"B", "C"}


class TestHeadToHead:
    def test_win_pct_per_opponent(self, matches):
        h2h = ta.head_to_head(matches, "A")
        vs_b = h2h[h2h["opponent"] == "B"].iloc[0]
        assert vs_b["matches"] == 3
        assert vs_b["wins"] == 2
        assert vs_b["no_results"] == 1
        vs_c = h2h[h2h["opponent"] == "C"].iloc[0]
        assert vs_c["matches"] == 1
        assert vs_c["wins"] == 0
        assert vs_c["win_pct"] == 0.0


class TestTossImpact:
    def test_toss_won_vs_lost_split(self, matches):
        impact = ta.team_toss_impact(matches, "A")
        assert impact["toss_won_matches"] == 2  # match 1, match 3
        assert impact["toss_won_wins"] == 1      # won match 1, no-result match 3
        assert impact["toss_lost_matches"] == 2  # match 2, match 4
        assert impact["toss_lost_wins"] == 1     # lost match 2, won match 4


class TestSeasonRecord:
    def test_per_season_breakdown(self, matches):
        record = ta.team_season_record(matches, "A")
        assert list(record["season"]) == [2023, 2024]
        row_2023 = record[record["season"] == 2023].iloc[0]
        assert row_2023["matches"] == 3
        assert row_2023["wins"] == 1
