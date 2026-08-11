"""Analytical-correctness tests for src/analytics/match_analytics.py."""

from __future__ import annotations

import pytest

from src.analytics import match_analytics as ma


class TestInningsSummary:
    def test_runs_wickets_run_rate(self, toy_deliveries):
        inn1 = toy_deliveries[toy_deliveries["inning"] == 1]
        summary = ma.innings_summary(inn1, "Team A")
        assert summary["runs"] == 12
        assert summary["wickets"] == 1  # Alice's run out counts toward team wickets lost
        assert summary["run_rate"] == pytest.approx(12.0)

    def test_empty_innings_returns_none_run_rate_not_zero(self, toy_deliveries):
        empty = toy_deliveries.iloc[0:0]
        summary = ma.innings_summary(empty, "Team A")
        assert summary["runs"] == 0
        assert summary["run_rate"] is None


class TestBattingPerformances:
    def test_per_batter_aggregation(self, toy_deliveries):
        perf = ma.batting_performances(toy_deliveries)
        alice = perf[perf["batter"] == "Alice"].iloc[0]
        assert alice["runs"] == 5
        assert alice["balls"] == 3
        assert alice["strike_rate"] == pytest.approx(5 / 3 * 100, abs=0.05)


class TestBowlingPerformances:
    def test_per_bowler_aggregation(self, toy_deliveries):
        perf = ma.bowling_performances(toy_deliveries)
        zack = perf[perf["bowler"] == "Zack"].iloc[0]
        assert zack["wickets"] == 1
        assert zack["runs_conceded"] == 6
        assert zack["economy"] == pytest.approx(6.0)
