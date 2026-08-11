"""Tests for src/intelligence/{rankings,insights}.py."""

from __future__ import annotations

import pandas as pd

from src.intelligence import insights as ins
from src.intelligence import rankings as rk


class TestRankings:
    def test_top_run_scorers_respects_min_balls(self, toy_deliveries):
        assert rk.top_run_scorers(toy_deliveries, n=5, min_balls=10) == []
        top = rk.top_run_scorers(toy_deliveries, n=5, min_balls=0)
        assert top[0]["player"] == "Bob"  # 7 runs, highest in toy data

    def test_top_wicket_takers(self, toy_deliveries):
        top = rk.top_wicket_takers(toy_deliveries, n=5, min_balls=0)
        assert top[0]["player"] == "Zack"
        assert top[0]["wickets"] == 1

    def test_team_win_rankings_shape(self, toy_matches):
        rankings = rk.team_win_rankings(toy_matches, min_matches=1)
        assert {"team", "matches", "wins", "win_pct"}.issubset(rankings[0].keys())

    def test_venue_rankings_shape(self, toy_matches, toy_deliveries):
        rankings = rk.venue_rankings(toy_matches, toy_deliveries, min_matches=1)
        assert rankings[0]["venue"] == "Toy Stadium"
        assert rankings[0]["average_score"] is not None

    def test_chase_defend_rankings_sorted_and_qualified(self):
        # Team A: always bats first when it wins the toss and chooses "bat"
        # -> all "defend" role, and always wins -> defend_win_pct=100.
        # Team B: always the opponent, always batting second (chasing),
        # always losing -> chase_win_pct=0.
        rows = [
            {"match_id": i, "team1": "A", "team2": "B", "winner": "A",
             "toss_winner": "A", "toss_decision": "bat"}
            for i in range(12)
        ]
        matches = pd.DataFrame(rows)
        chase_ranks = rk.team_chase_defend_rankings(matches, mode="chase", min_matches=10)
        team_b = next(r for r in chase_ranks if r["team"] == "B")
        assert team_b["chase_win_pct"] == 0.0

        defend_ranks = rk.team_chase_defend_rankings(matches, mode="defend", min_matches=10)
        team_a = next(r for r in defend_ranks if r["team"] == "A")
        assert team_a["defend_win_pct"] == 100.0

    def test_chase_defend_rankings_excludes_unqualified_teams(self, toy_matches):
        # toy_matches has exactly 1 match -- nowhere near the default
        # min_matches=10 threshold for either role.
        assert rk.team_chase_defend_rankings(toy_matches, mode="chase") == []


class TestInsights:
    def test_generates_expected_insight_titles(self, toy_matches, toy_deliveries):
        generated = ins.generate_league_insights(toy_matches, toy_deliveries)
        titles = {item["title"] for item in generated}
        assert "Highest Scoring Season" in titles
        assert "Most Successful Team" in titles

    def test_statements_reference_real_computed_values(self, toy_matches, toy_deliveries):
        generated = ins.generate_league_insights(toy_matches, toy_deliveries)
        season_insight = next(i for i in generated if i["title"] == "Highest Scoring Season")
        assert "2024" in season_insight["statement"]

    def test_empty_data_returns_empty_list_not_fabricated_insights(self):
        import pandas as pd
        empty_matches = pd.DataFrame(columns=["match_id", "season", "winner", "venue"])
        empty_deliveries = pd.DataFrame(columns=["match_id", "total_runs", "is_legal_delivery"])
        generated = ins.generate_league_insights(empty_matches, empty_deliveries)
        assert generated == []
