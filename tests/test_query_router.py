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

    def test_full_first_name_does_not_falsely_match_a_different_players_initial(self):
        """Regression test: scorecard-abbreviated names ("T Kohli") must not
        spuriously match inside a full first name that happens to end in
        that initial ("virat kohli" contains "t kohli" as a substring
        spanning the word boundary -- "vira[t kohli]" -- which used to
        silently resolve queries about Virat Kohli to an unrelated "T
        Kohli"). Word-boundary anchoring means neither name matches here,
        which is the honest outcome since this player pool has no full
        "Virat Kohli" entry.
        """
        found = qr._find_entities(
            "compare virat kohli and rohit sharma", ["T Kohli", "V Kohli", "RG Sharma"]
        )
        assert found == []

    def test_exact_abbreviated_name_still_matches_at_a_word_boundary(self):
        found = qr._find_entities("how does t kohli perform", ["T Kohli", "V Kohli"])
        assert found == ["T Kohli"]

    def test_find_players_resolves_a_known_full_name_alias(self):
        players = ["V Kohli", "RG Sharma", "T Kohli"]
        found = qr._find_players("compare virat kohli and rohit sharma", players)
        assert found == ["V Kohli", "RG Sharma"]

    def test_find_players_ignores_alias_whose_target_is_not_in_the_current_pool(self):
        # "V Kohli" is a real alias target, but if the (possibly
        # season/team-scoped) player pool passed in doesn't contain it,
        # the alias must not fabricate a match.
        found = qr._find_players("how did virat kohli do", ["RG Sharma"])
        assert found == []

    def test_find_players_still_prefers_a_direct_exact_match_over_alias_lookup(self):
        # "V Kohli" is both a real player and an alias source's target;
        # a query naming it directly must resolve without needing the
        # alias table at all.
        found = qr._find_players("how does v kohli perform", ["V Kohli", "T Kohli"])
        assert found == ["V Kohli"]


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


class TestHeadToHead:
    def test_head_to_head_routes_to_batter_vs_bowler(self, toy_deliveries, toy_matches):
        result = qr.answer_query("head to head between Alice and Xavier", matches=toy_matches, deliveries=toy_deliveries)
        assert result["query_type"] == "head_to_head"
        assert result["data"]["batter"] == "Alice"
        assert result["data"]["bowler"] == "Xavier"
        assert result["data"]["batting"]["runs"] == 5

    def test_head_to_head_with_no_shared_deliveries_is_honest(self, toy_deliveries, toy_matches):
        result = qr.answer_query("head to head between Alice and Zack", matches=toy_matches, deliveries=toy_deliveries)
        assert result["matched"] is False
        assert "no recorded deliveries" in result["answer"]

    def test_plain_vs_still_routes_to_compare_not_head_to_head(self, toy_deliveries, toy_matches):
        # "vs" alone (no "head to head"/"h2h") must keep its existing
        # side-by-side compare_players behavior -- a real regression risk
        # when adding the new head-to-head phrasing.
        result = qr.answer_query("Alice vs Yusuf", matches=toy_matches, deliveries=toy_deliveries)
        assert result["query_type"] == "compare_players"


class TestBowlerTypeMatchup:
    @pytest.fixture
    def pace_vs_hero(self, deliveries_factory):
        rows = []
        for i in range(8):
            rows.append({"match_id": 1, "inning": 1, "over": 0, "ball": i + 1, "batting_team": "A",
                        "bowling_team": "B", "batter": "TestHero", "bowler": "JJ Bumrah", "batter_runs": 1,
                        "is_wicket": 1 if i == 7 else 0,
                        "dismissal_kind": "bowled" if i == 7 else None,
                        "player_out": "TestHero" if i == 7 else None})
        return deliveries_factory(rows)

    def test_routes_to_bowler_type_matchup(self, pace_vs_hero, toy_matches):
        result = qr.answer_query("how does TestHero perform against pace", matches=toy_matches, deliveries=pace_vs_hero)
        assert result["query_type"] == "bowler_type_matchup"
        assert "Right-arm Fast" in result["answer"]

    def test_no_categorized_bowlers_is_honest(self, toy_deliveries, toy_matches):
        # Toy fixture bowlers (Xavier, Zack) aren't in the curated style table.
        result = qr.answer_query("how does Alice perform against spin", matches=toy_matches, deliveries=toy_deliveries)
        assert result["matched"] is False
        assert result["query_type"] == "bowler_type_matchup"


class TestVenueAndPhaseScoping:
    @pytest.fixture
    def venue_variant_data(self, deliveries_factory):
        # Same ground, two inconsistent spellings -- must both be included
        # when the venue is queried by either spelling.
        matches = pd.DataFrame([
            {"match_id": 1, "season": 2023, "team1": "Team Alpha", "team2": "Team Beta", "venue": "M Chinnaswamy Stadium", "date": "2023-01-01"},
            {"match_id": 2, "season": 2023, "team1": "Team Alpha", "team2": "Team Beta", "venue": "M. Chinnaswamy Stadium, Bengaluru", "date": "2023-01-02"},
        ])
        rows = []
        for i in range(32):
            rows.append({"match_id": 1, "inning": 1, "over": i // 6, "ball": (i % 6) + 1, "batting_team": "Team Alpha",
                        "bowling_team": "Team Beta", "batter": "PlayerOne", "bowler": "X", "batter_runs": 2,
                        "is_wicket": 1 if i == 31 else 0,
                        "dismissal_kind": "bowled" if i == 31 else None,
                        "player_out": "PlayerOne" if i == 31 else None})
        for i in range(32):
            rows.append({"match_id": 2, "inning": 1, "over": i // 6, "ball": (i % 6) + 1, "batting_team": "Team Alpha",
                        "bowling_team": "Team Beta", "batter": "PlayerTwo", "bowler": "X", "batter_runs": 4,
                        "is_wicket": 1 if i == 31 else 0,
                        "dismissal_kind": "bowled" if i == 31 else None,
                        "player_out": "PlayerTwo" if i == 31 else None})
        return matches, deliveries_factory(rows)

    def test_venue_query_aggregates_all_spelling_variants(self, venue_variant_data):
        matches, deliveries = venue_variant_data
        result = qr.answer_query("best batsman at Chinnaswamy Stadium", matches=matches, deliveries=deliveries)
        assert result["query_type"] == "best_batsman"
        players_seen = {row["player"] for row in result["data"]}
        # Both PlayerOne (venue spelling #1) and PlayerTwo (spelling #2)
        # must appear -- proof both variants were included in the scope.
        assert players_seen == {"PlayerOne", "PlayerTwo"}

    def test_phase_scoped_best_batsman(self, deliveries_factory):
        rows = []
        for i in range(32):
            rows.append({"match_id": 1, "inning": 1, "over": 0, "ball": i + 1, "batting_team": "Team Alpha",
                        "bowling_team": "Team Beta", "batter": "PowerplayHero", "bowler": "X", "batter_runs": 1,
                        "phase": "Powerplay",
                        "is_wicket": 1 if i == 31 else 0,
                        "dismissal_kind": "bowled" if i == 31 else None,
                        "player_out": "PowerplayHero" if i == 31 else None})
        for i in range(32):
            rows.append({"match_id": 1, "inning": 1, "over": 9, "ball": i + 1, "batting_team": "Team Alpha",
                        "bowling_team": "Team Beta", "batter": "MiddleHero", "bowler": "X", "batter_runs": 2,
                        "phase": "Middle Overs",
                        "is_wicket": 1 if i == 31 else 0,
                        "dismissal_kind": "bowled" if i == 31 else None,
                        "player_out": "MiddleHero" if i == 31 else None})
        deliveries = deliveries_factory(rows)
        matches = pd.DataFrame([{"match_id": 1, "season": 2024, "team1": "Team Alpha", "team2": "Team Beta", "date": "2024-01-01"}])
        result = qr.answer_query("best batsman in the middle overs", matches=matches, deliveries=deliveries)
        assert result["query_type"] == "best_batsman"
        assert result["data"][0]["player"] == "MiddleHero"


class TestChaseDefendStrength:
    def test_chasing_strength_query(self, deliveries_factory):
        rows = [
            {"match_id": i, "team1": "A", "team2": "B", "winner": "A",
             "toss_winner": "A", "toss_decision": "field"}
            for i in range(12)
        ]
        matches = pd.DataFrame(rows)
        result = qr.answer_query("which team is strongest while chasing", matches=matches, deliveries=deliveries_factory([]))
        assert result["query_type"] == "chase_strength_rankings"
        assert result["data"][0]["team"] == "A"


class TestConversationalContext:
    def test_followup_resolves_last_player(self, toy_deliveries, toy_matches):
        first = qr.answer_query("profile of Alice", matches=toy_matches, deliveries=toy_deliveries)
        assert first["context"]["last_player"] == "Alice"

        followup = qr.answer_query("what about strike rate?", matches=toy_matches, deliveries=toy_deliveries, context=first["context"])
        assert followup["query_type"] == "player_stat"
        assert "Alice" in followup["answer"]
        assert "strike rate" in followup["answer"].lower()

    def test_leaderboard_result_sets_context_to_top_entry(self, deliveries_factory):
        rows = []
        for i in range(125):
            rows.append({"match_id": 1, "inning": 1, "over": i // 6, "ball": (i % 6) + 1, "batting_team": "Team Alpha",
                        "bowling_team": "Team Beta", "batter": "Bat1", "bowler": "TopBowler", "batter_runs": 0,
                        "is_wicket": 1 if i % 10 == 0 else 0,
                        "dismissal_kind": "bowled" if i % 10 == 0 else None,
                        "player_out": "Bat1" if i % 10 == 0 else None})
        matches = pd.DataFrame([{"match_id": 1, "season": 2024, "team1": "Team Alpha", "team2": "Team Beta", "date": "2024-01-01"}])
        result = qr.answer_query("top wicket takers", matches=matches, deliveries=deliveries_factory(rows))
        assert result["context"]["last_player"] == "TopBowler"

    def test_no_context_means_generic_leaderboard_not_a_player_stat(self, toy_deliveries, toy_matches):
        # With no prior context, a bare stat keyword can only be answered
        # as a generic leaderboard query -- it must NOT be misread as
        # referring to some player, since none was ever mentioned.
        result = qr.answer_query("what about strike rate?", matches=toy_matches, deliveries=toy_deliveries)
        assert result["query_type"] != "player_stat"


class TestSimilarPlayers:
    @pytest.fixture
    def similarity_pool(self, deliveries_factory):
        def rows_for(batter, singles, dots, fours, match_id):
            rows = []
            for _ in range(singles):
                rows.append({"match_id": match_id, "inning": 1, "over": 0, "ball": len(rows) + 1,
                            "batting_team": "A", "bowling_team": "B", "batter": batter, "bowler": "X", "batter_runs": 1})
            for _ in range(dots):
                rows.append({"match_id": match_id, "inning": 1, "over": 0, "ball": len(rows) + 1,
                            "batting_team": "A", "bowling_team": "B", "batter": batter, "bowler": "X",
                            "batter_runs": 0, "is_dot_ball": 1})
            for _ in range(fours):
                rows.append({"match_id": match_id, "inning": 1, "over": 0, "ball": len(rows) + 1,
                            "batting_team": "A", "bowling_team": "B", "batter": batter, "bowler": "X",
                            "batter_runs": 4, "is_four": 1})
            rows[-1] = {**rows[-1], "is_wicket": 1, "dismissal_kind": "bowled", "player_out": batter}
            return rows

        rows = (
            rows_for("Anchor", singles=180, dots=40, fours=0, match_id=1)
            + rows_for("AnchorTwin", singles=175, dots=45, fours=0, match_id=2)
            + rows_for("Basher", singles=60, dots=120, fours=60, match_id=3)
        )
        return deliveries_factory(rows)

    def test_similarity_query_routes_correctly(self, similarity_pool, toy_matches):
        result = qr.answer_query("players similar to Anchor", matches=toy_matches, deliveries=similarity_pool)
        assert result["query_type"] == "similar_players"
        assert result["data"][0]["player"] == "AnchorTwin"

    def test_unqualified_player_is_honest(self, similarity_pool, toy_matches, deliveries_factory):
        # min_balls defaults to 200 for an unscoped query -- this
        # deliberately-small batter never reaches it.
        tiny = deliveries_factory([
            {"match_id": 9, "inning": 1, "over": 0, "ball": 1, "batting_team": "A", "bowling_team": "B",
             "batter": "TinySample", "bowler": "X", "batter_runs": 1}
        ])
        deliveries = pd.concat([similarity_pool, tiny], ignore_index=True)
        result = qr.answer_query("similar to TinySample", matches=toy_matches, deliveries=deliveries)
        assert result["matched"] is False
        assert result["query_type"] == "similar_players"
