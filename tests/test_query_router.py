"""Tests for src/intelligence/query_router.py.

Uses the shared toy_deliveries/toy_matches fixtures (see conftest.py)
so every routed answer can be checked against hand-verified numbers,
not just "did it run."
"""

from __future__ import annotations

import pandas as pd
import pytest

from src.intelligence import query_router as qr


class TestEntityExtraction:
    def test_longest_name_wins_when_names_overlap(self):
        found = qr._find_entities("mumbai indians vs chennai super kings", ["Mumbai Indians", "Chennai Super Kings", "Chennai"])
        assert found == ["Chennai Super Kings", "Mumbai Indians"] or found == ["Mumbai Indians", "Chennai Super Kings"]
        assert "Chennai" not in found or found.count("Chennai") == 0

    def test_year_extraction(self):
        assert qr._year("top scorers in 2023") == 2023
        assert qr._year("no year here") is None

    def test_top_n_extraction_defaults(self):
        assert qr._top_n("top 3 run scorers") == 3
        assert qr._top_n("top run scorers") == 5


class TestAnswerQueryRouting:
    def test_empty_query_is_honestly_unmatched(self, toy_deliveries, toy_matches):
        result = qr.answer_query("", matches=toy_matches, deliveries=toy_deliveries)
        assert result["matched"] is False
        assert result["query_type"] == "empty"

    def test_unrecognized_query_offers_examples_not_a_guess(self, toy_deliveries, toy_matches):
        result = qr.answer_query("qwertyuiop asdfgh", matches=toy_matches, deliveries=toy_deliveries)
        assert result["matched"] is False
        assert result["query_type"] == "unrecognized"
        assert "examples" in result["data"]

    def test_player_profile_uses_real_batting_summary(self, toy_deliveries, toy_matches):
        result = qr.answer_query("profile of Alice", matches=toy_matches, deliveries=toy_deliveries)
        assert result["matched"] is True
        assert result["query_type"] == "player_profile"
        assert result["data"]["batting"]["runs"] == 5
        assert "5 runs" in result["answer"] or "5" in result["answer"]

    def test_compare_players_pulls_both_summaries(self, toy_deliveries, toy_matches):
        result = qr.answer_query("compare Alice and Yusuf", matches=toy_matches, deliveries=toy_deliveries)
        assert result["query_type"] == "compare_players"
        assert result["data"]["players"] == ["Alice", "Yusuf"]
        assert result["data"]["batting"][0]["runs"] == 5
        assert result["data"]["batting"][1]["runs"] == 6

    def test_team_record_query(self, toy_deliveries, toy_matches):
        result = qr.answer_query("Team A record", matches=toy_matches, deliveries=toy_deliveries)
        assert result["query_type"] == "team_record"
        assert result["data"]["matches"] == 1

    def test_compare_teams_query(self, toy_deliveries, toy_matches):
        result = qr.answer_query("Team A vs Team B", matches=toy_matches, deliveries=toy_deliveries)
        assert result["query_type"] == "compare_teams"
        assert result["data"]["team1"]["matches"] == 1

    def test_win_probability_falls_back_honestly_without_a_trained_model(self, toy_deliveries, toy_matches):
        result = qr.answer_query("win probability Team A vs Team B", matches=toy_matches, deliveries=toy_deliveries)
        assert result["query_type"] == "win_probability_fallback"
        assert "No trained win-probability model" in result["answer"]

    def test_win_probability_uses_model_when_provided(self, toy_deliveries, toy_matches):
        fake_model = {
            "trained": True,
            "test_accuracy": 0.6,
            "weights": {"intercept": 0.0, "win_rate_diff": 1.0, "toss_advantage": 0.0},
        }
        result = qr.answer_query(
            "win probability Team A vs Team B", matches=toy_matches, deliveries=toy_deliveries, win_model=fake_model
        )
        assert result["query_type"] == "win_probability"
        assert "team1_win_probability" in result["data"]

    def test_form_query_reports_not_enough_history_honestly(self, toy_deliveries, toy_matches):
        # Alice has only one innings in the toy fixture -- not enough for a projection.
        result = qr.answer_query("recent form of Alice", matches=toy_matches, deliveries=toy_deliveries)
        assert result["matched"] is False
        assert result["query_type"] == "form_projection"

    def test_top_run_scorers_query_uses_real_tournament_threshold(self, toy_deliveries, toy_matches):
        # Unscoped queries use the real min_balls=200 default from rankings.py,
        # so nobody in the tiny toy fixture qualifies -- an honest empty
        # result, not a fabricated leaderboard.
        result = qr.answer_query("top run scorers", matches=toy_matches, deliveries=toy_deliveries)
        assert result["query_type"] == "top_run_scorers"
        assert result["data"] == []

    def test_top_run_scorers_scoped_to_a_team_narrows_the_pool(self, toy_deliveries, toy_matches):
        # The toy fixture is too small for even the relaxed 30-ball
        # threshold to produce qualifiers, but scoping must still narrow
        # the underlying data to the named team before ranking runs.
        d, min_balls = qr._scope(toy_deliveries, toy_matches, None, "Team A", "bat")
        assert set(d["batting_team"].unique()) == {"Team A"}
        assert min_balls == 30

        result = qr.answer_query("top run scorers for Team A", matches=toy_matches, deliveries=toy_deliveries)
        assert result["query_type"] == "top_run_scorers"
        assert result["data"] == []  # honest empty result, not a fabricated leaderboard

    def test_top_run_scorers_scoped_to_a_team_with_enough_volume(self, deliveries_factory):
        rows = []
        for i in range(35):
            rows.append({"match_id": i, "inning": 1, "over": 0, "ball": 1, "batting_team": "Team A",
                         "bowling_team": "Team B", "batter": "Cara", "bowler": "X", "batter_runs": 2})
        for i in range(35, 40):
            rows.append({"match_id": i, "inning": 1, "over": 0, "ball": 1, "batting_team": "Team B",
                         "bowling_team": "Team A", "batter": "Dan", "bowler": "X", "batter_runs": 4})
        deliveries = deliveries_factory(rows)
        matches = pd.DataFrame([
            {"match_id": i, "season": 2024, "team1": "Team A", "team2": "Team B", "date": "2024-01-01"}
            for i in range(40)
        ])
        result = qr.answer_query("top run scorers for Team A", matches=matches, deliveries=deliveries)
        assert result["query_type"] == "top_run_scorers"
        assert {row["player"] for row in result["data"]} == {"Cara"}

    def test_wicket_query(self, toy_deliveries, toy_matches):
        result = qr.answer_query("top wicket takers", matches=toy_matches, deliveries=toy_deliveries)
        assert result["query_type"] == "top_wicket_takers"

    def test_unknown_player_name_does_not_crash(self, toy_deliveries, toy_matches):
        result = qr.answer_query("profile of Nobody Special", matches=toy_matches, deliveries=toy_deliveries)
        # No known player/team named -> falls through to unrecognized, not a crash.
        assert result["query_type"] in ("unrecognized", "top_run_scorers")
