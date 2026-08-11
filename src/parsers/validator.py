"""Schema/sanity validation for parser output, before it reaches data_cleaning.py.

CURRENT_PROGRESS.md has claimed "Raw Dataset Validation: done" since the
project's early milestones, but this file was 0 bytes -- the only actual
validation was buried inside data_cleaning.py's row-level dedup/invalid-
row logic. This module is a fast, explicit pre-check: does the parser
output even have the columns and non-null identifiers everything
downstream assumes exist? It's meant to run right after json_parser.py,
failing loudly before an ambiguous error surfaces three steps later.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

REQUIRED_MATCH_COLUMNS = {"match_id", "team1", "team2", "venue", "season"}
REQUIRED_DELIVERY_COLUMNS = {
    "match_id", "inning", "batting_team", "bowling_team", "over", "ball",
    "batter", "bowler", "total_runs",
}


@dataclass
class ValidationReport:
    """Collects non-fatal warnings and fatal errors from a validation pass."""

    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return not self.errors


def validate_matches_schema(matches: pd.DataFrame) -> ValidationReport:
    """Check that a parsed matches DataFrame has the columns and
    non-null identifiers every downstream stage assumes exist.
    """
    report = ValidationReport()

    if matches.empty:
        report.errors.append("matches DataFrame is empty.")
        return report

    missing = REQUIRED_MATCH_COLUMNS - set(matches.columns)
    if missing:
        report.errors.append(f"matches is missing required columns: {sorted(missing)}")
        return report

    if matches["match_id"].isna().any():
        report.errors.append("matches contains rows with a null match_id.")

    if matches["match_id"].duplicated().any():
        report.errors.append("matches contains duplicate match_id values.")

    if matches["team1"].isna().any() or matches["team2"].isna().any():
        report.warnings.append("Some matches are missing team1/team2.")

    if matches["season"].isna().any():
        report.warnings.append("Some matches are missing a season.")

    return report


def validate_deliveries_schema(
    deliveries: pd.DataFrame,
    valid_match_ids: set | None = None,
) -> ValidationReport:
    """Check that a parsed deliveries DataFrame has the columns every
    downstream stage assumes exist, and that every delivery belongs to a
    known match if `valid_match_ids` is supplied.
    """
    report = ValidationReport()

    if deliveries.empty:
        report.errors.append("deliveries DataFrame is empty.")
        return report

    missing = REQUIRED_DELIVERY_COLUMNS - set(deliveries.columns)
    if missing:
        report.errors.append(f"deliveries is missing required columns: {sorted(missing)}")
        return report

    if deliveries["match_id"].isna().any():
        report.errors.append("deliveries contains rows with a null match_id.")

    if (deliveries["over"] < 0).any():
        report.errors.append("deliveries contains a negative over number.")

    if (deliveries["ball"] < 1).any():
        report.errors.append("deliveries contains a ball number below 1.")

    if valid_match_ids is not None:
        orphans = int((~deliveries["match_id"].isin(valid_match_ids)).sum())
        if orphans:
            report.warnings.append(f"{orphans} deliveries reference a match_id not present in matches.")

    if deliveries["batter"].isna().any():
        report.warnings.append("Some deliveries are missing a batter name.")

    if deliveries["bowler"].isna().any():
        report.warnings.append("Some deliveries are missing a bowler name.")

    return report
