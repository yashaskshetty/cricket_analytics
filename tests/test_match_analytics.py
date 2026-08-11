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


class TestFallOfWickets:
    def test_single_wicket_recorded_correctly(self, toy_deliveries):
        inn1 = toy_deliveries[toy_deliveries["inning"] == 1]
        fow = ma.fall_of_wickets(inn1)
        assert len(fow) == 1
        row = fow.iloc[0]
        assert row["wicket_number"] == 1
        assert row["score"] == 5  # 4 + 1 + 0 + 0 runs before/at the wicket ball
        assert row["over_ball"] == "1.4"  # over 0 (1-indexed: 1), ball 4
        assert row["player_out"] == "Alice"
        assert row["dismissal_kind"] == "run out"

    def test_no_wickets_returns_empty_not_a_crash(self, toy_deliveries):
        inn2 = toy_deliveries[(toy_deliveries["inning"] == 2) & (toy_deliveries["is_wicket"] == 0)]
        fow = ma.fall_of_wickets(inn2)
        assert fow.empty

    def test_empty_innings(self, toy_deliveries):
        fow = ma.fall_of_wickets(toy_deliveries.iloc[0:0])
        assert fow.empty


class TestRunRateProgression:
    def test_cumulative_run_rate(self, toy_deliveries):
        inn1 = toy_deliveries[toy_deliveries["inning"] == 1]
        progression = ma.run_rate_progression(inn1)
        assert len(progression) == 1  # single over in the fixture
        row = progression.iloc[0]
        assert row["over_number"] == 1
        assert row["cumulative_runs"] == 12
        assert row["run_rate"] == pytest.approx(12.0)

    def test_empty_innings_returns_empty(self, toy_deliveries):
        progression = ma.run_rate_progression(toy_deliveries.iloc[0:0])
        assert progression.empty


class TestPartnershipBreakdown:
    def test_missing_non_striker_returns_empty_not_misleading(self, toy_deliveries):
        """The shared toy_deliveries fixture doesn't set non_striker; this
        must return an empty frame rather than fabricate partnership pairs.
        """
        inn1 = toy_deliveries[toy_deliveries["inning"] == 1]
        breakdown = ma.partnership_breakdown(inn1)
        assert breakdown.empty

    def test_partnership_split_at_each_wicket(self, deliveries_factory):
        """Alice & Bob bat balls 1-4 (Alice run out on ball 4); Bob & Charlie
        bat balls 5-6. Two partnerships, split exactly at the wicket ball.
        """
        rows = [
            {"match_id": 1, "inning": 1, "over": 0, "ball": 1, "batting_team": "A", "bowling_team": "B",
             "batter": "Alice", "bowler": "X", "non_striker": "Bob", "batter_runs": 4, "is_four": 1},
            {"match_id": 1, "inning": 1, "over": 0, "ball": 2, "batting_team": "A", "bowling_team": "B",
             "batter": "Alice", "bowler": "X", "non_striker": "Bob", "batter_runs": 1},
            {"match_id": 1, "inning": 1, "over": 0, "ball": 3, "batting_team": "A", "bowling_team": "B",
             "batter": "Alice", "bowler": "X", "non_striker": "Bob", "batter_runs": 0, "is_dot_ball": 1},
            {"match_id": 1, "inning": 1, "over": 0, "ball": 4, "batting_team": "A", "bowling_team": "B",
             "batter": "Bob", "bowler": "X", "non_striker": "Alice", "batter_runs": 0, "is_dot_ball": 1,
             "is_wicket": 1, "dismissal_kind": "run out", "player_out": "Alice"},
            {"match_id": 1, "inning": 1, "over": 0, "ball": 5, "batting_team": "A", "bowling_team": "B",
             "batter": "Bob", "bowler": "X", "non_striker": "Charlie", "batter_runs": 6, "is_six": 1},
            {"match_id": 1, "inning": 1, "over": 0, "ball": 6, "batting_team": "A", "bowling_team": "B",
             "batter": "Bob", "bowler": "X", "non_striker": "Charlie", "batter_runs": 1},
        ]
        deliveries = deliveries_factory(rows)
        breakdown = ma.partnership_breakdown(deliveries)

        assert len(breakdown) == 2
        first, second = breakdown.iloc[0], breakdown.iloc[1]
        assert first["batters"] == "Alice & Bob"
        assert first["runs"] == 5  # 4 + 1 + 0 + 0
        assert first["balls"] == 4
        assert second["batters"] == "Bob & Charlie"
        assert second["runs"] == 7  # 6 + 1
        assert second["balls"] == 2
