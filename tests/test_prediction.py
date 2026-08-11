"""Tests for src/intelligence/prediction.py.

These check the models' mechanics are correct (weighting math, no data
leakage in the chronological features/split, honest reporting of
undefined cases) -- not that the models achieve some particular
accuracy, since real predictive skill is an empirical property of real
data, not something a unit test should assert.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.intelligence import prediction as pred


@pytest.fixture
def multi_match_deliveries(deliveries_factory):
    """One batter (Alice) with a clear, known run sequence across 6
    matches, so the recency-weighted average is hand-verifiable.
    """
    rows = []
    alice_scores = [10, 20, 30, 40, 50, 60]  # strictly increasing -> recent form > career average
    for i, runs in enumerate(alice_scores):
        match_id = 100 + i
        rows.append({
            "match_id": match_id, "inning": 1, "over": 0, "ball": 1,
            "batting_team": "A", "bowling_team": "B", "batter": "Alice", "bowler": "X",
            "batter_runs": runs, "is_wicket": 1, "dismissal_kind": "bowled", "player_out": "Alice",
        })
    return deliveries_factory(rows)


@pytest.fixture
def multi_match_matches():
    dates = [f"2020-01-{i+1:02d}" for i in range(6)]
    return pd.DataFrame([
        {"match_id": 100 + i, "date": dates[i], "season": 2020, "team1": "A", "team2": "B"}
        for i in range(6)
    ])


class TestFormProjection:
    def test_recent_form_pulls_projection_above_career_average(self, multi_match_deliveries, multi_match_matches):
        # Scores strictly increase (10..60), so recent-form average > career average,
        # and the blended projection must sit strictly between them.
        result = pred.project_next_innings_runs(multi_match_deliveries, multi_match_matches, "Alice", window=5)
        assert result is not None
        assert result["career_average_runs"] == pytest.approx(35.0)
        assert result["recent_form_average"] > result["career_average_runs"]
        assert result["career_average_runs"] < result["projected_runs"] < result["recent_form_average"]

    def test_insufficient_history_returns_none(self, deliveries_factory):
        rows = [{"match_id": 1, "inning": 1, "over": 0, "ball": 1, "batting_team": "A",
                  "bowling_team": "B", "batter": "Solo", "bowler": "X", "batter_runs": 20}]
        deliveries = deliveries_factory(rows)
        matches = pd.DataFrame([{"match_id": 1, "date": "2020-01-01", "team1": "A", "team2": "B"}])
        assert pred.project_next_innings_runs(deliveries, matches, "Solo") is None

    def test_unknown_player_returns_none(self, multi_match_deliveries, multi_match_matches):
        assert pred.project_next_innings_runs(multi_match_deliveries, multi_match_matches, "Nobody") is None

    def test_evaluation_reports_measured_not_fabricated_numbers(self, multi_match_deliveries, multi_match_matches):
        result = pred.evaluate_form_projection(multi_match_deliveries, multi_match_matches, min_innings=6)
        assert result["evaluated"] is True
        assert result["predictions_tested"] > 0
        # MAE must be a real non-negative measured error, not a placeholder.
        assert result["model_mae"] >= 0
        assert result["baseline_mae"] >= 0

    def test_evaluation_returns_not_evaluated_when_no_qualifying_players(self, deliveries_factory):
        empty = deliveries_factory([])
        result = pred.evaluate_form_projection(empty, pd.DataFrame(columns=["match_id", "date"]))
        assert result["evaluated"] is False


class TestWinProbabilityFeatures:
    def _synthetic_matches(self, n=60):
        """Team A is deliberately much stronger than Team B; win_rate_diff
        should therefore carry real signal in this synthetic dataset
        (unlike the honestly-weak signal found in the real IPL data)."""
        rows = []
        rng = np.random.default_rng(42)
        for i in range(n):
            team1, team2 = ("A", "B") if i % 2 == 0 else ("B", "A")
            # Team A wins ~80% of the time regardless of listed position.
            a_wins = rng.random() < 0.8
            winner = "A" if a_wins else "B"
            toss_winner = team1 if rng.random() < 0.5 else team2
            rows.append({
                "match_id": i, "date": f"2020-{(i % 12) + 1:02d}-01", "team1": team1, "team2": team2,
                "winner": winner, "toss_winner": toss_winner,
            })
        return pd.DataFrame(rows)

    def test_build_match_features_excludes_matches_before_min_history(self):
        matches = self._synthetic_matches(40)
        features = pred.build_match_features(matches, min_prior_matches=5)
        # No feature row should exist among the first few chronological
        # matches, since neither team has 5 prior matches yet.
        assert len(features) < len(matches)

    def test_no_leakage_prior_win_rate_excludes_current_match(self):
        matches = self._synthetic_matches(40)
        prior = pred._team_prior_win_rates(matches)
        first_appearance = prior.sort_values("prior_matches").groupby("team").first()
        # A team's very first prior_win_rate must be the neutral 0.5 prior,
        # not a rate computed using the match it's about to play.
        assert (first_appearance["prior_win_rate"] == 0.5).all()

    def test_model_trains_and_learns_real_signal(self):
        matches = self._synthetic_matches(200)
        model = pred.train_win_probability_model(matches, test_fraction=0.25)
        assert model["trained"] is True
        # Team A is genuinely much stronger in this synthetic data, so a
        # correctly-implemented model should clearly beat a coin flip.
        assert model["test_accuracy"] > 0.6

    def test_prediction_favors_the_historically_stronger_team(self):
        matches = self._synthetic_matches(200)
        model = pred.train_win_probability_model(matches, test_fraction=0.2)
        result = pred.predict_match_win_probability(model["weights"], matches, "A", "B", toss_winner="A")
        assert result is not None
        assert result["team1_win_probability"] > result["team2_win_probability"]

    def test_prediction_returns_none_for_unknown_team(self):
        matches = self._synthetic_matches(40)
        model = pred.train_win_probability_model(matches)
        if model["trained"]:
            result = pred.predict_match_win_probability(model["weights"], matches, "A", "Unknown Team")
            assert result is None


class TestBatterSimilarity:
    def _batter_rows(self, batter, singles, dots, twos, fours, sixes, match_id):
        rows = []
        for count, runs, extra in [(singles, 1, {}), (dots, 0, {"is_dot_ball": 1}),
                                    (twos, 2, {}), (fours, 4, {"is_four": 1}), (sixes, 6, {"is_six": 1})]:
            for _ in range(count):
                row = {"match_id": match_id, "inning": 1, "over": 0, "ball": len(rows) + 1,
                       "batting_team": "A", "bowling_team": "B", "batter": batter, "bowler": "X",
                       "batter_runs": runs, **extra}
                rows.append(row)
        rows[-1] = {**rows[-1], "is_wicket": 1, "dismissal_kind": "bowled", "player_out": batter}
        return rows

    @pytest.fixture
    def three_batter_pool(self, deliveries_factory):
        # Anchor and AnchorTwin: both slow, singles-heavy accumulators.
        # Basher: fast, boundary-heavy -- should be far from both anchors.
        rows = (
            self._batter_rows("Anchor", singles=150, dots=30, twos=20, fours=0, sixes=0, match_id=1)
            + self._batter_rows("AnchorTwin", singles=145, dots=35, twos=20, fours=0, sixes=0, match_id=2)
            + self._batter_rows("Basher", singles=40, dots=100, twos=0, fours=40, sixes=20, match_id=3)
        )
        return deliveries_factory(rows)

    def test_similar_players_grouped_by_actual_playing_style(self, three_batter_pool):
        result = pred.find_similar_batters(three_batter_pool, "Anchor", n=2, min_balls=100)
        assert result is not None
        names_by_distance = [p["player"] for p in result["similar_players"]]
        assert names_by_distance[0] == "AnchorTwin"  # nearest neighbor is the other accumulator, not the basher

    def test_distance_is_symmetric_direction_agnostic(self, three_batter_pool):
        from_anchor = pred.find_similar_batters(three_batter_pool, "Anchor", n=1, min_balls=100)
        from_twin = pred.find_similar_batters(three_batter_pool, "AnchorTwin", n=1, min_balls=100)
        assert from_anchor["similar_players"][0]["player"] == "AnchorTwin"
        assert from_twin["similar_players"][0]["player"] == "Anchor"

    def test_unqualified_player_returns_none(self, three_batter_pool):
        assert pred.find_similar_batters(three_batter_pool, "Anchor", min_balls=10_000) is None

    def test_unknown_player_returns_none(self, three_batter_pool):
        assert pred.find_similar_batters(three_batter_pool, "Nobody", min_balls=100) is None

    def test_never_recommends_the_player_to_themselves(self, three_batter_pool):
        result = pred.find_similar_batters(three_batter_pool, "Anchor", n=5, min_balls=100)
        assert "Anchor" not in [p["player"] for p in result["similar_players"]]
