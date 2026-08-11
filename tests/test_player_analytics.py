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


class TestBattingPercentiles:
    def test_unqualified_player_returns_none(self, toy_deliveries):
        assert pa.batting_percentiles(toy_deliveries, "Alice", min_balls=200) is None

    def test_unknown_player_returns_none(self, toy_deliveries):
        assert pa.batting_percentiles(toy_deliveries, "Nobody", min_balls=0) is None

    def test_percentile_ranks_against_qualified_peers(self, toy_deliveries):
        # Averages: Alice=5.0, Bob=undefined (never dismissed, excluded),
        # Yusuf=6.0. Alice's average is not beaten by anyone -> lowest rank;
        # Yusuf's is higher than Alice's -> beats exactly 1 of 2 valid peers.
        alice = pa.batting_percentiles(toy_deliveries, "Alice", min_balls=3)
        yusuf = pa.batting_percentiles(toy_deliveries, "Yusuf", min_balls=3)
        assert alice["average"] == pytest.approx(0.0)
        assert yusuf["average"] == pytest.approx(50.0)

    def test_strike_rate_ranking(self, toy_deliveries):
        # Bob has the highest SR of the three (233.3) -> beats both others.
        bob = pa.batting_percentiles(toy_deliveries, "Bob", min_balls=3)
        yusuf = pa.batting_percentiles(toy_deliveries, "Yusuf", min_balls=3)
        assert bob["strike_rate"] == pytest.approx(66.7, abs=0.1)
        assert yusuf["strike_rate"] == pytest.approx(0.0)  # slowest of the three


class TestBowlingPercentiles:
    def test_unqualified_player_returns_none(self, toy_deliveries):
        assert pa.bowling_percentiles(toy_deliveries, "Zack", min_balls=100) is None

    def test_economy_lower_is_better(self, toy_deliveries):
        # Xavier concedes 12 runs/over (worse), Zack concedes 6 (better),
        # both qualify at min_balls=6. Lower economy should rank higher.
        xavier = pa.bowling_percentiles(toy_deliveries, "Xavier", min_balls=6)
        zack = pa.bowling_percentiles(toy_deliveries, "Zack", min_balls=6)
        # Peer pool of 2 (Xavier, Zack) includes the player being ranked;
        # Zack's economy beats Xavier's (1 of 2 peers) -> 50th percentile.
        assert zack["economy"] == pytest.approx(50.0)
        assert xavier["economy"] == pytest.approx(0.0)  # beats nobody


class TestStrengthsAndWeaknesses:
    def test_splits_top_and_bottom_quartile(self):
        percentiles = {"average": 90.0, "strike_rate": 10.0, "boundary_pct": 50.0, "dot_ball_pct": None}
        labels = pa.BATTING_PERCENTILE_METRICS
        strengths, weaknesses = pa.strengths_and_weaknesses(percentiles, labels)
        assert strengths == ["Batting Average"]
        assert weaknesses == ["Strike Rate"]

    def test_middling_and_missing_metrics_omitted(self):
        percentiles = {"average": 50.0, "strike_rate": None}
        labels = {"average": "Batting Average", "strike_rate": "Strike Rate"}
        strengths, weaknesses = pa.strengths_and_weaknesses(percentiles, labels)
        assert strengths == []
        assert weaknesses == []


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


class TestBatterVsBowler:
    def test_head_to_head_uses_same_dismissal_semantics_as_career_summary(self, toy_deliveries):
        # Alice faces Xavier for 3 balls (4,1,0 = 5 runs), then is run out
        # at the non-striker's end on ball 4 (Bob on strike, still Xavier
        # bowling) -- this must still count as a dismissal in this matchup.
        h2h = pa.batter_vs_bowler(toy_deliveries, "Alice", "Xavier")
        assert h2h["batter"] == "Alice"
        assert h2h["bowler"] == "Xavier"
        assert h2h["batting"]["runs"] == 5
        assert h2h["batting"]["balls"] == 3
        assert h2h["batting"]["dismissals"] == 1
        assert h2h["batting"]["average"] == pytest.approx(5.0)

    def test_bowling_side_is_scoped_to_just_this_batter(self, toy_deliveries):
        # Xavier's figures narrowed to only the balls Alice faced from him
        # (3 balls, 5 runs) -- not his full-innings figures (6 balls, 12 runs).
        h2h = pa.batter_vs_bowler(toy_deliveries, "Alice", "Xavier")
        assert h2h["bowling"]["runs_conceded"] == 5
        assert h2h["bowling"]["balls"] == 3
        assert h2h["bowling"]["economy"] == pytest.approx(10.0)
        # Alice's dismissal happened on a ball Bob faced, so it's outside
        # this batter-scoped view -- correctly zero wickets here.
        assert h2h["bowling"]["wickets"] == 0

    def test_never_faced_pairing_returns_zeroed_not_a_crash(self, toy_deliveries):
        h2h = pa.batter_vs_bowler(toy_deliveries, "Alice", "Zack")
        assert h2h["batting"]["balls"] == 0
        assert h2h["batting"]["average"] is None


class TestBowlerCategoryMatchup:
    STYLE_MAP = {
        "PaceBowler": ("Right", "Pace", "Right-arm Fast"),
        "SpinBowler": ("Right", "Spin", "Right-arm Off Spin"),
    }

    @pytest.fixture
    def category_deliveries(self, deliveries_factory):
        rows = []
        # 6 balls vs PaceBowler: 10 runs, dismissed on the 6th ball.
        pace_runs = [4, 2, 0, 2, 2, 0]
        for i, r in enumerate(pace_runs):
            row = {"match_id": 1, "inning": 1, "over": 0, "ball": i + 1, "batting_team": "A",
                   "bowling_team": "B", "batter": "Hero", "bowler": "PaceBowler", "batter_runs": r}
            if i == 5:
                row.update({"is_wicket": 1, "dismissal_kind": "bowled", "player_out": "Hero"})
            rows.append(row)
        # 4 balls vs SpinBowler: 8 runs, no dismissal.
        for i, r in enumerate([2, 2, 2, 2]):
            rows.append({"match_id": 1, "inning": 1, "over": 1, "ball": i + 1, "batting_team": "A",
                        "bowling_team": "B", "batter": "Hero", "bowler": "SpinBowler", "batter_runs": r})
        # 3 balls vs an uncategorized bowler.
        for i, r in enumerate([1, 1, 3]):
            rows.append({"match_id": 1, "inning": 1, "over": 2, "ball": i + 1, "batting_team": "A",
                        "bowling_team": "B", "batter": "Hero", "bowler": "MysteryBowler", "batter_runs": r})
        return deliveries_factory(rows)

    def test_uncategorized_bowlers_excluded_from_every_row(self, category_deliveries):
        result = pa.batting_vs_bowler_category(category_deliveries, "Hero", self.STYLE_MAP)
        assert set(result["category"]) == {"Right-arm Fast", "Right-arm Off Spin"}
        assert result["balls"].sum() == 10  # 6 + 4, the 3 MysteryBowler balls excluded

    def test_per_category_stats_are_correct(self, category_deliveries):
        result = pa.batting_vs_bowler_category(category_deliveries, "Hero", self.STYLE_MAP)
        pace = result[result["category"] == "Right-arm Fast"].iloc[0]
        assert pace["runs"] == 10
        assert pace["balls"] == 6
        assert pace["dismissals"] == 1
        assert pace["average"] == pytest.approx(10.0)

        spin = result[result["category"] == "Right-arm Off Spin"].iloc[0]
        assert spin["runs"] == 8
        assert spin["balls"] == 4
        assert spin["dismissals"] == 0
        # DataFrame float columns store an undefined average as NaN (pandas
        # can't hold None in a float64 Series) -- still never a fabricated 0.
        assert pd.isna(spin["average"])

    def test_coverage_reports_partial_categorization_honestly(self, category_deliveries):
        coverage = pa.bowler_category_coverage(category_deliveries, "Hero", self.STYLE_MAP)
        assert coverage == pytest.approx(10 / 13 * 100, abs=0.1)

    def test_no_categorizable_deliveries_returns_empty_frame(self, deliveries_factory):
        rows = [{"match_id": 1, "inning": 1, "over": 0, "ball": 1, "batting_team": "A",
                "bowling_team": "B", "batter": "Hero", "bowler": "MysteryBowler", "batter_runs": 1}]
        result = pa.batting_vs_bowler_category(deliveries_factory(rows), "Hero", self.STYLE_MAP)
        assert result.empty
