"""Analytical-correctness tests for src/analytics/venue_analytics.py."""

from __future__ import annotations

import pandas as pd
import pytest

from src.analytics import venue_analytics as va


class TestVenueSummary:
    def test_average_highest_lowest_score(self, toy_deliveries, toy_matches):
        summary = va.venue_summary(toy_matches, toy_deliveries)
        # Innings totals: innings 1 = 12 runs, innings 2 = 6 runs.
        assert summary["highest_score"] == 12
        assert summary["lowest_score"] == 6
        assert summary["average_score"] == pytest.approx(9.0)

    def test_bat_first_vs_chase_from_win_margin_columns(self, toy_deliveries, toy_matches):
        summary = va.venue_summary(toy_matches, toy_deliveries)
        assert summary["bat_first_wins"] == 1  # win_by_runs=5 > 0
        assert summary["chase_wins"] == 0
        assert summary["bat_first_win_pct"] == pytest.approx(100.0)

    def test_dot_ball_and_boundary_pct(self, toy_deliveries, toy_matches):
        summary = va.venue_summary(toy_matches, toy_deliveries)
        # 12 legal balls total.
        # Dot balls: ball3+ball4 (inn1, Alice/Bob) + ball4,5,6 (inn2, Yusuf) = 5.
        # Boundaries: 2 fours (ball1 inn1, ball3 inn2) + 1 six (ball5 inn1) = 3.
        assert summary["dot_ball_pct"] == pytest.approx(5 / 12 * 100, abs=0.01)
        assert summary["boundary_pct"] == pytest.approx(3 / 12 * 100, abs=0.01)

    def test_empty_matches_returns_none_not_zero(self):
        empty_matches = pd.DataFrame(columns=["match_id", "venue"])
        empty_deliveries = pd.DataFrame(columns=["match_id", "total_runs", "is_legal_delivery", "is_dot_ball", "is_four", "is_six"])
        summary = va.venue_summary(empty_matches, empty_deliveries)
        assert summary["matches_played"] == 0
        assert summary["average_score"] is None
        assert summary["dot_ball_pct"] is None


class TestVenuePhaseEconomy:
    def test_economy_by_phase(self, toy_deliveries):
        phase_econ = va.venue_phase_economy(toy_deliveries)
        pp = phase_econ[phase_econ["phase"] == "Powerplay"].iloc[0]
        assert pp["economy"] == pytest.approx(12.0)
        mid = phase_econ[phase_econ["phase"] == "Middle Overs"].iloc[0]
        assert mid["economy"] == pytest.approx(6.0)


class TestVenueSeasonDistribution:
    def test_matches_per_season(self, toy_matches):
        dist = va.venue_season_distribution(toy_matches)
        assert dist.iloc[0]["season"] == 2024
        assert dist.iloc[0]["matches"] == 1
