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


@pytest.fixture
def matches_with_toss():
    """Team A: 3 matches batting first (defend, 2 wins), 2 matches
    batting second (chase, 2 wins) -- batting order derived from
    toss_winner/toss_decision, exercising both "won toss and chose X"
    and "opponent won toss and chose X" branches.
    """
    return pd.DataFrame([
        {"match_id": 1, "team1": "A", "team2": "B", "winner": "A", "result": "runs",
         "toss_winner": "A", "toss_decision": "bat"},          # A bats first (own choice), wins
        {"match_id": 2, "team1": "A", "team2": "B", "winner": "A", "result": "runs",
         "toss_winner": "B", "toss_decision": "field"},        # B fields -> A bats first, wins
        {"match_id": 3, "team1": "A", "team2": "B", "winner": "B", "result": "wickets",
         "toss_winner": "A", "toss_decision": "bat"},          # A bats first (own choice), loses
        {"match_id": 4, "team1": "A", "team2": "B", "winner": "A", "result": "wickets",
         "toss_winner": "A", "toss_decision": "field"},        # A fields -> A bats second, wins
        {"match_id": 5, "team1": "A", "team2": "B", "winner": "A", "result": "wickets",
         "toss_winner": "B", "toss_decision": "bat"},          # B bats -> A bats second, wins
    ])


class TestBattingOrderRecord:
    def test_defend_vs_chase_split(self, matches_with_toss):
        order = ta.team_batting_order_record(matches_with_toss, "A")
        assert order["defend_matches"] == 3
        assert order["defend_wins"] == 2
        assert order["defend_win_pct"] == pytest.approx(2 / 3 * 100, abs=0.01)
        assert order["chase_matches"] == 2
        assert order["chase_wins"] == 2
        assert order["chase_win_pct"] == pytest.approx(100.0)

    def test_no_matches_returns_none_rates_not_zero(self, matches_with_toss):
        order = ta.team_batting_order_record(matches_with_toss, "Z")
        assert order["defend_matches"] == 0
        assert order["defend_win_pct"] is None
        assert order["chase_win_pct"] is None


class TestTeamRateMetrics:
    def test_batting_run_rate(self, deliveries_factory):
        rows = [
            {"match_id": 1, "inning": 1, "over": 0, "ball": i, "batting_team": "A", "bowling_team": "B",
             "batter": "P", "bowler": "X", "batter_runs": 1}
            for i in range(1, 7)
        ]
        deliveries = deliveries_factory(rows)
        # 6 runs off 6 legal balls -> run rate 6.0
        assert ta.team_batting_run_rate(deliveries, "A") == pytest.approx(6.0)
        assert ta.team_batting_run_rate(deliveries, "Z") is None

    def test_bowling_economy_excludes_byes_and_legbyes(self, deliveries_factory):
        rows = [
            {"match_id": 1, "inning": 1, "over": 0, "ball": 1, "batting_team": "A", "bowling_team": "B",
             "batter": "P", "bowler": "X", "batter_runs": 4, "is_four": 1},
            {"match_id": 1, "inning": 1, "over": 0, "ball": 2, "batting_team": "A", "bowling_team": "B",
             "batter": "P", "bowler": "X", "batter_runs": 0, "byes": 4, "extras_runs": 4, "total_runs": 4},
        ]
        deliveries = deliveries_factory(rows)
        # 4 batter runs + 4 byes = 8 total runs off 2 balls, but byes aren't
        # charged to the bowler -> economy reflects only the 4 batter runs.
        assert ta.team_bowling_economy(deliveries, "B") == pytest.approx(4 * 6 / 2)

    def test_phase_run_rate(self, deliveries_factory):
        rows = [
            {"match_id": 1, "inning": 1, "over": 0, "ball": 1, "batting_team": "A", "bowling_team": "B",
             "batter": "P", "bowler": "X", "batter_runs": 6, "is_six": 1, "phase": "Powerplay"},
            {"match_id": 1, "inning": 1, "over": 15, "ball": 1, "batting_team": "A", "bowling_team": "B",
             "batter": "P", "bowler": "X", "batter_runs": 1, "phase": "Death Overs"},
        ]
        deliveries = deliveries_factory(rows)
        assert ta.team_phase_run_rate(deliveries, "A", "Powerplay") == pytest.approx(36.0)
        assert ta.team_phase_run_rate(deliveries, "A", "Death Overs") == pytest.approx(6.0)
        assert ta.team_phase_run_rate(deliveries, "A", "Middle Overs") is None


class TestTeamStrengthProfile:
    def test_unqualified_team_returns_none(self, matches_with_toss, deliveries_factory):
        profile = ta.team_strength_profile(deliveries_factory([]), matches_with_toss, "A", min_matches=100)
        assert profile is None

    def test_qualified_team_returns_all_axes(self, deliveries_factory):
        # Two teams, each with plenty of matches and deliveries so both qualify.
        matches_rows = []
        for i in range(12):
            matches_rows.append({
                "match_id": i, "team1": "A", "team2": "B", "winner": "A" if i % 2 == 0 else "B",
                "result": "runs", "toss_winner": "A", "toss_decision": "bat",
            })
        matches = pd.DataFrame(matches_rows)

        deliv_rows = []
        for i in range(12):
            for ball in range(1, 7):
                deliv_rows.append({"match_id": i, "inning": 1, "over": 0, "ball": ball,
                                    "batting_team": "A", "bowling_team": "B", "batter": "P", "bowler": "X",
                                    "batter_runs": 1, "phase": "Powerplay"})
                deliv_rows.append({"match_id": i, "inning": 2, "over": 15, "ball": ball,
                                    "batting_team": "B", "bowling_team": "A", "batter": "Q", "bowler": "Y",
                                    "batter_runs": 1, "phase": "Death Overs"})
        deliveries = deliveries_factory(deliv_rows)

        profile = ta.team_strength_profile(deliveries, matches, "A", min_matches=10)
        assert profile is not None
        assert profile["qualified_teams"] == 2
        for axis in ta.STRENGTH_AXES:
            assert axis in profile
