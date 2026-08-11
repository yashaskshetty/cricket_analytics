"""Regression tests for utils/metrics.py -- specifically that it no longer
fabricates placeholder statistics when data is missing or malformed.
"""

from __future__ import annotations

import pandas as pd
import pytest

from utils.metrics import (
    dashboard_metrics,
    league_records,
    league_statistics,
    batting_records,
    bowling_records,
)


class TestLeagueStatisticsNoFabrication:
    def test_empty_deliveries_returns_none_not_hardcoded_numbers(self):
        """This is the core regression test for the removed 165.5/152.3/...
        hardcoded fallback -- every value must be None, not a fake number.
        """
        empty = pd.DataFrame(columns=["inning", "match_id", "total_runs", "is_wicket", "is_legal_delivery"])
        matches = pd.DataFrame(columns=["match_id", "season"])
        stats = league_statistics(matches, empty)
        assert stats == {
            "first_innings_avg": None,
            "second_innings_avg": None,
            "average_runs_per_match": None,
            "average_wickets_per_match": None,
            "average_run_rate": None,
        }

    def test_missing_required_column_returns_none(self):
        deliveries = pd.DataFrame({"match_id": [1], "total_runs": [10]})  # missing inning/is_wicket/is_legal_delivery
        matches = pd.DataFrame({"match_id": [1], "season": [2024]})
        stats = league_statistics(matches, deliveries)
        assert stats["average_run_rate"] is None

    def test_real_data_computes_correctly(self, toy_deliveries, toy_matches):
        stats = league_statistics(toy_matches, toy_deliveries)
        assert stats["first_innings_avg"] == pytest.approx(12.0)
        assert stats["second_innings_avg"] == pytest.approx(6.0)
        assert stats["average_run_rate"] == pytest.approx((12 + 6) * 6 / 12, abs=0.01)


class TestLeagueRecordsNoCrashOnAllNaN:
    def test_all_nan_winner_returns_none_not_a_crash(self):
        matches = pd.DataFrame({
            "match_id": [1, 2], "winner": [None, None], "venue": [None, None], "season": [2024, 2024],
        })
        deliveries = pd.DataFrame(columns=["match_id", "total_runs"])
        records = league_records(matches, deliveries)
        assert records["best_team"] is None
        assert records["most_used_venue"] is None

    def test_real_data(self, toy_deliveries, toy_matches):
        records = league_records(toy_matches, toy_deliveries)
        assert records["best_team"] == "Team A"


class TestDashboardMetrics:
    def test_counts_from_toy_data(self, toy_deliveries, toy_matches):
        metrics = dashboard_metrics(toy_matches, toy_deliveries)
        assert metrics["matches"] == 1
        assert metrics["teams"] == 2
        assert metrics["deliveries"] == len(toy_deliveries)

    def test_empty_frames_return_zero_not_a_crash(self):
        empty_matches = pd.DataFrame(columns=["match_id", "team1", "team2", "venue"])
        empty_deliveries = pd.DataFrame(columns=["batter"])
        metrics = dashboard_metrics(empty_matches, empty_deliveries)
        assert metrics["matches"] == 0
        assert metrics["teams"] == 0


class TestBattingBowlingRecordsEdgeCases:
    def test_batting_records_on_empty_deliveries_does_not_crash(self):
        result = batting_records(pd.DataFrame())
        assert result["top_run_scorer"] is None
        assert result["batting_summary"].empty

    def test_bowling_records_on_empty_deliveries_does_not_crash(self):
        result = bowling_records(pd.DataFrame())
        assert result["most_wickets"] is None

    def test_batting_records_real_data(self, toy_deliveries):
        result = batting_records(toy_deliveries, min_balls=1)
        assert result["top_run_scorer"] == "Bob"  # 7 runs, highest
        assert result["most_fours"] in ("Alice", "Yusuf")  # both hit exactly 1 four
