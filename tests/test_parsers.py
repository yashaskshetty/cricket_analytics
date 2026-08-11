"""Correctness tests for src/parsers/*.py and src/json_parser.py's wiring.

Includes regression tests for two real bugs found and fixed during this
cleanup: match_parser.py emitting dict keys that didn't match the
downstream schema (date/teams/scheduled_overs/etc were always empty in
production), and delivery_parser.py never computing bowling_team at all.
"""

from __future__ import annotations

import pytest

from parsers.match_parser import parse_match
from parsers.delivery_parser import parse_deliveries, parse_delivery
from parsers.reference_parser import parse_reference, parse_players, parse_registry


@pytest.fixture
def toy_match_data():
    """A minimal but structurally realistic Cricsheet-shaped match document."""
    return {
        "meta": {"data_version": "1.1.0", "created": "2024-04-02", "revision": 1},
        "info": {
            "season": "2024",
            "dates": ["2024-04-01"],
            "city": "Toy City",
            "venue": "Toy Stadium",
            "match_type": "T20",
            "gender": "male",
            "team_type": "club",
            "balls_per_over": 6,
            "overs": 20,
            "teams": ["Team A", "Team B"],
            "toss": {"winner": "Team A", "decision": "bat"},
            "outcome": {"winner": "Team A", "by": {"runs": 5}},
            "player_of_match": ["Alice"],
            "event": {"name": "Toy League", "match_number": 1, "stage": "League"},
            "officials": {
                "umpires": ["Ump One", "Ump Two"],
                "tv_umpires": ["TV Ump"],
                "reserve_umpires": [],
                "match_referees": ["Referee One"],
            },
            "players": {"Team A": ["Alice", "Bob"], "Team B": ["Yusuf", "Zack"]},
            "registry": {"people": {"Alice": "id-alice", "Bob": "id-bob"}},
        },
        "innings": [
            {
                "team": "Team A",
                "overs": [
                    {
                        "over": 0,
                        "deliveries": [
                            {"batter": "Alice", "bowler": "Xavier", "non_striker": "Bob",
                             "runs": {"batter": 4, "extras": 0, "total": 4}},
                            {"batter": "Alice", "bowler": "Xavier", "non_striker": "Bob",
                             "runs": {"batter": 0, "extras": 0, "total": 0},
                             "wickets": [{"kind": "run out", "player_out": "Alice",
                                          "fielders": [{"name": "Zack"}]}]},
                        ],
                    }
                ],
            },
            {
                "team": "Team B",
                "overs": [
                    {
                        "over": 0,
                        "deliveries": [
                            {"batter": "Yusuf", "bowler": "Bob", "non_striker": "Zack",
                             "runs": {"batter": 1, "extras": 0, "total": 1}},
                        ],
                    }
                ],
            },
        ],
    }


class TestParseMatchSchema:
    """Regression tests for the match_parser.py field-name mismatch bug."""

    def test_date_is_populated(self, toy_match_data):
        record = parse_match(toy_match_data, match_id="1")
        assert record["date"] == "2024-04-01"

    def test_teams_joined_string_is_populated(self, toy_match_data):
        record = parse_match(toy_match_data, match_id="1")
        assert record["teams"] == "Team A | Team B"

    def test_scheduled_overs_uses_canonical_column_name(self, toy_match_data):
        record = parse_match(toy_match_data, match_id="1")
        assert record["scheduled_overs"] == 20
        assert "overs" not in record  # old, non-canonical key must not leak through

    def test_event_match_number_and_stage(self, toy_match_data):
        record = parse_match(toy_match_data, match_id="1")
        assert record["event_match_number"] == 1
        assert record["event_stage"] == "League"

    def test_umpires_split_into_umpire1_umpire2(self, toy_match_data):
        record = parse_match(toy_match_data, match_id="1")
        assert record["umpire1"] == "Ump One"
        assert record["umpire2"] == "Ump Two"

    def test_list_valued_fields_are_joined_strings_not_raw_lists(self, toy_match_data):
        """A raw Python list in a DataFrame cell serializes to CSV as an
        ugly repr like "['X']" -- these must be plain delimited strings.
        """
        record = parse_match(toy_match_data, match_id="1")
        assert isinstance(record["player_of_match"], str)
        assert record["player_of_match"] == "Alice"
        assert isinstance(record["tv_umpires"], str)

    def test_result_margin_extraction(self, toy_match_data):
        record = parse_match(toy_match_data, match_id="1")
        assert record["result_type"] == "runs"
        assert record["result_margin"] == 5


class TestParseDeliveriesBowlingTeam:
    """Regression tests for the missing bowling_team bug."""

    def test_bowling_team_is_the_other_team(self, toy_match_data):
        records = parse_deliveries(toy_match_data, match_id="1")
        innings_1 = [r for r in records if r["inning"] == 1]
        assert all(r["batting_team"] == "Team A" for r in innings_1)
        assert all(r["bowling_team"] == "Team B" for r in innings_1)

        innings_2 = [r for r in records if r["inning"] == 2]
        assert all(r["batting_team"] == "Team B" for r in innings_2)
        assert all(r["bowling_team"] == "Team A" for r in innings_2)

    def test_wicket_fields_extracted(self, toy_match_data):
        records = parse_deliveries(toy_match_data, match_id="1")
        wicket_ball = next(r for r in records if r["is_wicket"])
        assert wicket_ball["dismissal_kind"] == "run out"
        assert wicket_ball["player_out"] == "Alice"
        assert wicket_ball["fielder_1"] == "Zack"

    def test_phase_classification(self, toy_match_data):
        records = parse_deliveries(toy_match_data, match_id="1")
        assert all(r["phase"] == "Powerplay" for r in records)  # over 0 -> over 1


class TestParseReference:
    def test_players_by_team(self, toy_match_data):
        players = parse_players(toy_match_data, match_id="1")
        team_a_players = {p["player"] for p in players if p["team"] == "Team A"}
        assert team_a_players == {"Alice", "Bob"}

    def test_registry_ids(self, toy_match_data):
        registry = parse_registry(toy_match_data, match_id="1")
        ids = {r["player"]: r["player_id"] for r in registry}
        assert ids["Alice"] == "id-alice"

    def test_full_reference_shape(self, toy_match_data):
        reference = parse_reference(toy_match_data, match_id="1")
        assert set(reference.keys()) == {"match_reference", "players", "registry", "officials"}
