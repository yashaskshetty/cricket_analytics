"""Tests for src/parsers/validator.py."""

from __future__ import annotations

import pandas as pd

from parsers.validator import validate_matches_schema, validate_deliveries_schema


class TestValidateMatchesSchema:
    def test_valid_matches_pass(self):
        matches = pd.DataFrame({
            "match_id": [1, 2], "team1": ["A", "B"], "team2": ["B", "A"],
            "venue": ["X", "Y"], "season": [2024, 2024],
        })
        report = validate_matches_schema(matches)
        assert report.is_valid

    def test_missing_column_is_an_error(self):
        matches = pd.DataFrame({"match_id": [1]})
        report = validate_matches_schema(matches)
        assert not report.is_valid
        assert any("missing required columns" in e for e in report.errors)

    def test_duplicate_match_id_is_an_error(self):
        matches = pd.DataFrame({
            "match_id": [1, 1], "team1": ["A", "A"], "team2": ["B", "B"],
            "venue": ["X", "X"], "season": [2024, 2024],
        })
        report = validate_matches_schema(matches)
        assert not report.is_valid

    def test_empty_matches_is_an_error(self):
        report = validate_matches_schema(pd.DataFrame())
        assert not report.is_valid

    def test_missing_season_is_a_warning_not_an_error(self):
        matches = pd.DataFrame({
            "match_id": [1], "team1": ["A"], "team2": ["B"], "venue": ["X"], "season": [None],
        })
        report = validate_matches_schema(matches)
        assert report.is_valid
        assert report.warnings


class TestValidateDeliveriesSchema:
    def _valid_deliveries(self):
        return pd.DataFrame({
            "match_id": [1, 1], "inning": [1, 1], "batting_team": ["A", "A"],
            "bowling_team": ["B", "B"], "over": [0, 0], "ball": [1, 2],
            "batter": ["X", "Y"], "bowler": ["Z", "Z"], "total_runs": [1, 4],
        })

    def test_valid_deliveries_pass(self):
        report = validate_deliveries_schema(self._valid_deliveries())
        assert report.is_valid

    def test_negative_over_is_an_error(self):
        deliveries = self._valid_deliveries()
        deliveries.loc[0, "over"] = -1
        report = validate_deliveries_schema(deliveries)
        assert not report.is_valid

    def test_orphan_match_id_is_a_warning(self):
        deliveries = self._valid_deliveries()
        report = validate_deliveries_schema(deliveries, valid_match_ids={1})
        assert report.is_valid
        assert not report.warnings

        report_with_orphan = validate_deliveries_schema(deliveries, valid_match_ids={999})
        assert report_with_orphan.is_valid  # orphan is a warning, not fatal here
        assert report_with_orphan.warnings
