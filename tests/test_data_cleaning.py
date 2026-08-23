"""Analytical-correctness tests for src/data_cleaning.py."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src import data_cleaning as dc


class TestParseSeasonYear:
    @pytest.mark.parametrize("raw,expected", [
        ("2017", 2017),
        (2017.0, 2017),
        ("2007/08", 2008),
        ("2009/10", 2010),
        ("2020/21", 2020),  # documented special case: covid season stays 2020
        ("", pd.NA),
        ("nan", pd.NA),
        (None, pd.NA),
    ])
    def test_parses_expected_formats(self, raw, expected):
        result = dc.parse_season_year(raw)
        if pd.isna(expected):
            assert pd.isna(result)
        else:
            assert result == expected

    def test_invalid_string_returns_na_not_a_crash(self):
        assert pd.isna(dc.parse_season_year("not-a-season"))


class TestStandardizeDelimitedNames:
    def test_franchise_rename(self):
        series = pd.Series(["Delhi Daredevils", "Kings XI Punjab", "Mumbai Indians"])
        result = dc.standardize_delimited_names(series, dc.TEAM_NAME_REPLACEMENTS)
        assert list(result) == ["Delhi Capitals", "Punjab Kings", "Mumbai Indians"]

    def test_pipe_delimited_list_each_name_renamed(self):
        series = pd.Series(["Delhi Daredevils | Kings XI Punjab"])
        result = dc.standardize_delimited_names(series, dc.TEAM_NAME_REPLACEMENTS)
        assert result.iloc[0] == "Delhi Capitals | Punjab Kings"

    def test_defunct_franchises_not_merged(self):
        """Gujarat Lions and Gujarat Titans are different franchises and
        must never be silently merged into one name."""
        assert "Gujarat Lions" not in dc.TEAM_NAME_REPLACEMENTS
        assert "Gujarat Titans" not in dc.TEAM_NAME_REPLACEMENTS


class TestVenueNameReplacements:
    """Regression tests for VENUE_NAME_REPLACEMENTS: the same physical
    ground appears under several raw spellings in Cricsheet's data (city
    suffixes added inconsistently across seasons, punctuation drift, and
    a few genuine venue renames), which used to silently split one venue's
    matches across multiple rows in every venue-grouped aggregation.
    """

    def test_city_suffix_variants_collapse_to_the_fuller_canonical_form(self):
        series = pd.Series(["Eden Gardens", "Eden Gardens, Kolkata", "Wankhede Stadium"])
        result = series.replace(dc.VENUE_NAME_REPLACEMENTS)
        assert list(result) == ["Eden Gardens, Kolkata", "Eden Gardens, Kolkata", "Wankhede Stadium, Mumbai"]

    def test_three_way_spelling_variants_collapse_to_one_canonical_form(self):
        """M Chinnaswamy Stadium has three raw spellings on record (bare,
        a punctuation variant, and the modern city-suffixed form) -- all
        three must resolve to the same canonical string."""
        series = pd.Series([
            "M Chinnaswamy Stadium", "M.Chinnaswamy Stadium", "M Chinnaswamy Stadium, Bengaluru",
        ])
        result = series.replace(dc.VENUE_NAME_REPLACEMENTS)
        assert result.nunique() == 1
        assert result.iloc[0] == "M Chinnaswamy Stadium, Bengaluru"

    def test_genuine_venue_rename_still_merges_to_one_ground(self):
        """Feroz Shah Kotla was renamed Arun Jaitley Stadium in 2019 -- a
        real name change, not spelling drift, but still the same Delhi
        ground and must still merge."""
        series = pd.Series(["Feroz Shah Kotla", "Arun Jaitley Stadium, Delhi"])
        result = series.replace(dc.VENUE_NAME_REPLACEMENTS)
        assert result.nunique() == 1

    def test_no_replacement_target_is_itself_a_stale_unmapped_spelling(self):
        """Every replacement target must be a fixed point (mapping to
        itself, i.e. not present as a source key) -- otherwise a variant
        could resolve to *another* variant instead of the true canonical
        name, silently leaving groups split."""
        targets = set(dc.VENUE_NAME_REPLACEMENTS.values())
        sources = set(dc.VENUE_NAME_REPLACEMENTS.keys())
        assert targets.isdisjoint(sources)


class TestValidateAndDeduplicateMatches:
    def test_missing_match_id_removed(self):
        matches = pd.DataFrame({"match_id": [1, None, 3], "venue": ["A", "B", "C"]})
        report = dc.CleaningReport()
        result = dc.validate_and_deduplicate_matches(matches, report)
        assert list(result["match_id"]) == [1, 3]
        assert report.invalid_match_rows_removed == 1

    def test_duplicate_match_id_deduplicated(self):
        matches = pd.DataFrame({"match_id": [1, 1, 2], "venue": ["A", "A", "B"]})
        report = dc.CleaningReport()
        result = dc.validate_and_deduplicate_matches(matches, report)
        assert len(result) == 2
        assert report.duplicate_match_rows_removed >= 1


class TestValidateAndDeduplicateDeliveries:
    def test_orphan_deliveries_removed(self):
        deliveries = pd.DataFrame({
            "match_id": [1, 999], "innings": [1, 1], "over": [0, 0], "ball": [1, 1],
            "batter": ["A", "B"], "bowler": ["X", "Y"],
        })
        report = dc.CleaningReport()
        result = dc.validate_and_deduplicate_deliveries(deliveries, valid_match_ids={1}, report=report)
        assert list(result["match_id"]) == [1]
        assert report.orphan_deliveries_removed == 1

    def test_invalid_over_and_ball_removed(self):
        deliveries = pd.DataFrame({
            "match_id": [1, 1, 1], "innings": [1, 1, 1], "over": [0, -1, 0], "ball": [1, 1, None],
            "batter": ["A", "B", "C"], "bowler": ["X", "Y", "Z"],
        })
        report = dc.CleaningReport()
        result = dc.validate_and_deduplicate_deliveries(deliveries, valid_match_ids={1}, report=report)
        assert len(result) == 1
        assert report.invalid_delivery_rows_removed == 2

    def test_missing_required_column_raises(self):
        deliveries = pd.DataFrame({"match_id": [1]})
        with pytest.raises(ValueError):
            dc.validate_and_deduplicate_deliveries(deliveries, valid_match_ids={1}, report=dc.CleaningReport())


class TestAddDeliveryFeatures:
    @pytest.fixture
    def raw_deliveries(self):
        return pd.DataFrame({
            "match_id": [1, 1, 1, 1],
            "over": [0, 5, 10, 19],  # display: 1, 6, 11, 20 -> Powerplay, Powerplay, Middle, Death
            "batter_runs": [4, 6, 0, 1],
            "extra_runs": [0, 0, 0, 0],
            "total_runs": [4, 6, 0, 1],
            "non_boundary": [0, 0, 0, 0],
            "wides": [0, 0, 0, 0],
            "noballs": [0, 0, 0, 0],
            "is_wicket": [0, 0, 1, 0],
        })

    @pytest.fixture
    def raw_matches(self):
        return pd.DataFrame({"match_id": [1], "overs_limit": [20]})

    def test_boundary_flags(self, raw_deliveries, raw_matches):
        result = dc.add_delivery_features(raw_deliveries, raw_matches)
        assert list(result["is_four"]) == [1, 0, 0, 0]
        assert list(result["is_six"]) == [0, 1, 0, 0]
        assert list(result["is_boundary"]) == [1, 1, 0, 0]

    def test_non_boundary_runs_excluded_from_boundary_flag(self, raw_matches):
        """A 4 or 6 run overthrow (non_boundary=1) is not a real boundary."""
        deliveries = pd.DataFrame({
            "match_id": [1], "over": [0], "batter_runs": [4], "extra_runs": [0],
            "total_runs": [4], "non_boundary": [1], "wides": [0], "noballs": [0], "is_wicket": [0],
        })
        result = dc.add_delivery_features(deliveries, raw_matches)
        assert result["is_four"].iloc[0] == 0

    def test_phase_boundaries(self, raw_deliveries, raw_matches):
        result = dc.add_delivery_features(raw_deliveries, raw_matches)
        assert list(result["phase"]) == ["Powerplay", "Powerplay", "Middle Overs", "Death Overs"]

    def test_dot_ball_flag(self, raw_deliveries, raw_matches):
        result = dc.add_delivery_features(raw_deliveries, raw_matches)
        assert list(result["is_dot_ball"]) == [0, 0, 1, 0]

    def test_legal_delivery_excludes_wides_and_noballs(self, raw_matches):
        deliveries = pd.DataFrame({
            "match_id": [1, 1], "over": [0, 0], "batter_runs": [0, 1], "extra_runs": [1, 0],
            "total_runs": [1, 1], "non_boundary": [0, 0], "wides": [1, 0], "noballs": [0, 0],
            "is_wicket": [0, 0],
        })
        result = dc.add_delivery_features(deliveries, raw_matches)
        assert list(result["is_legal_delivery"]) == [0, 1]


class TestConvertNumericColumns:
    def test_infinities_replaced_with_nan(self):
        frame = pd.DataFrame({"x": [1.0, np.inf, -np.inf]})
        result = dc.convert_numeric_columns(frame, expected_columns=set())
        assert result["x"].iloc[1:].isna().all()

    def test_non_numeric_string_coerced_to_nan(self):
        frame = pd.DataFrame({"result_margin": ["5", "not-a-number", "10"]})
        result = dc.convert_numeric_columns(frame, expected_columns={"result_margin"})
        assert pd.isna(result["result_margin"].iloc[1])
        assert result["result_margin"].iloc[0] == 5
