"""Analytical-correctness tests for src/analytics/player_analytics.py.

Uses the `toy_deliveries` fixture (see conftest.py) which is small enough
to hand-verify every number by reading its docstring.
"""

from __future__ import annotations

import pandas as pd
import pytest

from src.analytics import player_analytics as pa


class TestBattingSummary:
    def test_basic_runs_balls(self, toy_deliveries):
        alice = pa.batting_summary(toy_deliveries, "Alice")
        assert alice["runs"] == 5
        assert alice["balls"] == 3
        assert alice["fours"] == 1
        assert alice["sixes"] == 0

    def test_non_striker_run_out_is_counted_as_a_dismissal(self, toy_deliveries):
        """Alice is run out on a ball she did not face (batter == 'Bob').
        A naive implementation that only checks rows where batter == player
        would miss this dismissal entirely.
        """
        alice = pa.batting_summary(toy_deliveries, "Alice")
        assert alice["dismissals"] == 1
        assert alice["average"] == 5.0  # 5 runs / 1 dismissal

    def test_never_dismissed_player_has_no_average(self, toy_deliveries):
        """Bob faces balls but is never dismissed in this data -- average is
        mathematically undefined and must be None, not runs-as-average or 0.
        """
        bob = pa.batting_summary(toy_deliveries, "Bob")
        assert bob["dismissals"] == 0
        assert bob["not_outs"] == 1
        assert bob["average"] is None
        assert bob["runs"] == 7
        assert bob["balls"] == 3

    def test_strike_rate(self, toy_deliveries):
        alice = pa.batting_summary(toy_deliveries, "Alice")
        assert alice["strike_rate"] == pytest.approx(5 / 3 * 100, abs=0.01)

    def test_highest_score_not_out_flag(self, toy_deliveries):
        yusuf = pa.batting_summary(toy_deliveries, "Yusuf")
        assert yusuf["highest_score"] == 6
        assert yusuf["highest_score_not_out"] is False  # bowled

    def test_unknown_player_returns_zeroed_dict_not_a_crash(self, toy_deliveries):
        result = pa.batting_summary(toy_deliveries, "Nobody")
        assert result["matches"] == 0
        assert result["average"] is None
        assert result["strike_rate"] is None

    def test_empty_deliveries_frame(self, deliveries_factory):
        empty = deliveries_factory([])
        result = pa.batting_summary(empty, "Anyone")
        assert result["runs"] == 0
        assert result["average"] is None


class TestBowlingSummary:
    def test_run_out_not_credited_to_bowler(self, toy_deliveries):
        """Xavier concedes runs but Alice's dismissal was a run out --
        standard cricket convention gives Xavier 0 wickets for it.
        """
        xavier = pa.bowling_summary(toy_deliveries, "Xavier")
        assert xavier["wickets"] == 0
        assert xavier["runs_conceded"] == 12  # 4+1+0+0+6+1
        assert xavier["bowling_average"] is None  # undefined at 0 wickets
        assert xavier["bowling_strike_rate"] is None
        assert xavier["economy"] == pytest.approx(12.0)

    def test_bowled_dismissal_is_credited(self, toy_deliveries):
        zack = pa.bowling_summary(toy_deliveries, "Zack")
        assert zack["wickets"] == 1
        assert zack["runs_conceded"] == 6
        assert zack["bowling_average"] == pytest.approx(6.0)
        assert zack["bowling_strike_rate"] == pytest.approx(6.0)
        assert zack["best_figures"] == "1/6"

    def test_economy_needs_only_balls_not_wickets(self, toy_deliveries):
        xavier = pa.bowling_summary(toy_deliveries, "Xavier")
        assert xavier["economy"] is not None

    def test_zero_balls_bowled_gives_none_economy(self, toy_deliveries):
        result = pa.bowling_summary(toy_deliveries, "Nobody")
        assert result["balls"] == 0
        assert result["economy"] is None


class TestLeaderboardConsistency:
    """Regression guard: batting_leaderboard's dismissal count must match
    batting_summary's for the same player -- this is exactly the bug found
    and fixed during this cleanup (leaderboard undercounted non-striker
    run-outs relative to summary, or vice versa).
    """

    def test_dismissal_counts_agree_with_batting_summary(self, toy_deliveries):
        summary = pa.batting_summary(toy_deliveries, "Alice")
        board = pa.batting_leaderboard(toy_deliveries, min_balls=0)
        row = board[board["player"] == "Alice"].iloc[0]
        assert int(row["dismissals"]) == summary["dismissals"]
        assert row["average"] == summary["average"]

    def test_min_balls_threshold_excludes_unqualified_players(self, toy_deliveries):
        board = pa.batting_leaderboard(toy_deliveries, min_balls=10)
        assert board.empty  # nobody in the toy data faced 10+ balls

    def test_min_balls_threshold_includes_qualified_players(self, toy_deliveries):
        board = pa.batting_leaderboard(toy_deliveries, min_balls=3)
        assert set(board["player"]) == {"Alice", "Bob", "Yusuf"}

    def test_bowling_leaderboard_min_balls(self, toy_deliveries):
        board = pa.bowling_leaderboard(toy_deliveries, min_balls=6)
        assert set(board["player"]) == {"Xavier", "Zack"}


class TestPhaseSplit:
    def test_batting_phase_split_attributes_dismissal_to_correct_phase(self, toy_deliveries):
        split = pa.batting_phase_split(toy_deliveries, "Alice")
        assert len(split) == 1
        row = split.iloc[0]
        assert row["phase"] == "Powerplay"
        assert row["runs"] == 5
        assert row["dismissals"] == 1

    def test_bowling_phase_split(self, toy_deliveries):
        split = pa.bowling_phase_split(toy_deliveries, "Zack")
        assert len(split) == 1
        row = split.iloc[0]
        assert row["phase"] == "Middle Overs"
        assert row["wickets"] == 1
        assert row["economy"] == pytest.approx(6.0)


class TestSeasonTrend:
    def test_batting_season_trend(self, toy_deliveries, toy_matches):
        trend = pa.batting_season_trend(toy_deliveries, toy_matches, "Alice")
        assert len(trend) == 1
        assert trend.iloc[0]["season"] == 2024
        assert trend.iloc[0]["runs"] == 5


class TestClassifyRole:
    def test_all_rounder_threshold(self):
        role = pa.classify_role({"runs": 400}, {"wickets": 20})
        assert role == "All-Rounder"

    def test_pure_batter(self):
        role = pa.classify_role({"runs": 500}, {"wickets": 0})
        assert role == "Batter"

    def test_unclassified_with_no_data(self):
        role = pa.classify_role({"runs": 0}, {"wickets": 0})
        assert role == "Unclassified"


class TestCompositeIndex:
    def test_consistency_none_without_average(self):
        index = pa.composite_index({"runs": 10, "sixes": 0, "average": None, "strike_rate": None}, {"wickets": 0, "dot_balls": 0})
        assert index["consistency_score"] is None

    def test_impact_score_is_deterministic_and_documented(self):
        batting = {"runs": 100, "sixes": 5, "average": 50.0, "strike_rate": 150.0}
        bowling = {"wickets": 2, "dot_balls": 10}
        index = pa.composite_index(batting, bowling)
        expected = round(0.1 * 100 + 2 * 5 + 12 * 2 + 0.5 * 10, 1)
        assert index["impact_score"] == expected
