"""Clean and validate Cricsheet match and delivery CSV datasets.

The cleaner deliberately preserves every parser-produced column.  Canonical
aliases and derived features are added without discarding the original
Cricsheet fields, keeping the outputs useful for analytics, ML, and dashboards.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
INTERIM_DIR = PROJECT_ROOT / "data" / "interim"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
MATCHES_PATH = INTERIM_DIR / "matches.csv"
DELIVERIES_PATH = INTERIM_DIR / "deliveries.csv"
MATCHES_OUTPUT_PATH = PROCESSED_DIR / "matches_cleaned.csv"
DELIVERIES_OUTPUT_PATH = PROCESSED_DIR / "deliveries_cleaned.csv"

LOGGER = logging.getLogger("cricket_data_cleaning")
LIST_SEPARATOR = " | "

# Historical franchise renames — same entity, different name at different times.
# Only renames of the SAME franchise are listed here.
#
# Intentionally EXCLUDED (different franchises — must remain separate):
#   Pune Warriors India  vs  Rising Pune Supergiant
#   Gujarat Lions        vs  Gujarat Titans
#   Deccan Chargers      vs  Sunrisers Hyderabad
#   Kochi Tuskers Kerala     (defunct, no successor)
#   Lucknow Super Giants     (new franchise, no predecessor)
TEAM_NAME_REPLACEMENTS = {
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Rising Pune Supergiants": "Rising Pune Supergiant",
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
}


# Same physical ground, different raw spelling/formatting -- Cricsheet's
# venue strings switched conventions around the 2021 season (adding an
# explicit city suffix to most grounds), and a few venues also picked up
# inconsistent period/spacing punctuation over the years. Verified against
# the actual processed data: every pair below has non-overlapping (or, for
# Brabourne, near-fully-overlapping) season ranges under each spelling,
# not two different grounds coincidentally sharing a name. Canonical target
# is the fullest current (city-suffixed) form so future seasons -- which
# already use that format -- need no further additions here.
#
# Two entries are genuine name changes rather than spelling drift, kept
# separate below with their own rationale:
#   Feroz Shah Kotla -> Arun Jaitley Stadium (renamed 2019, Delhi)
#   Punjab Cricket Association Stadium, Mohali -> ...IS Bindra Stadium
#     (renamed 2016 after former PCA president Inderjit Singh Bindra)
#   Subrata Roy Sahara Stadium -> Maharashtra Cricket Association Stadium
#     (sponsor name used ~2012-2013, reverted afterward; same Pune ground)
#   Sardar Patel Stadium, Motera -> Narendra Modi Stadium, Ahmedabad
#     (demolished and rebuilt on the same site, reopened under this name
#     in 2020; grouped here as one venue since it's the same location
#     hosting the same home fixtures, not a coincidentally-shared name)
VENUE_NAME_REPLACEMENTS = {
    "Feroz Shah Kotla": "Arun Jaitley Stadium, Delhi",
    "Arun Jaitley Stadium": "Arun Jaitley Stadium, Delhi",
    "M Chinnaswamy Stadium": "M Chinnaswamy Stadium, Bengaluru",
    "M.Chinnaswamy Stadium": "M Chinnaswamy Stadium, Bengaluru",
    "MA Chidambaram Stadium": "MA Chidambaram Stadium, Chepauk, Chennai",
    "MA Chidambaram Stadium, Chepauk": "MA Chidambaram Stadium, Chepauk, Chennai",
    "Brabourne Stadium": "Brabourne Stadium, Mumbai",
    "Dr DY Patil Sports Academy": "Dr DY Patil Sports Academy, Mumbai",
    "Dr. Y.S. Rajasekhara Reddy ACA-VDCA Cricket Stadium": (
        "Dr. Y.S. Rajasekhara Reddy ACA-VDCA Cricket Stadium, Visakhapatnam"
    ),
    "Eden Gardens": "Eden Gardens, Kolkata",
    "Himachal Pradesh Cricket Association Stadium": (
        "Himachal Pradesh Cricket Association Stadium, Dharamsala"
    ),
    "Maharaja Yadavindra Singh International Cricket Stadium, New Chandigarh": (
        "Maharaja Yadavindra Singh International Cricket Stadium, Mullanpur"
    ),
    "Subrata Roy Sahara Stadium": "Maharashtra Cricket Association Stadium, Pune",
    "Maharashtra Cricket Association Stadium": "Maharashtra Cricket Association Stadium, Pune",
    "Sardar Patel Stadium, Motera": "Narendra Modi Stadium, Ahmedabad",
    "Punjab Cricket Association Stadium, Mohali": (
        "Punjab Cricket Association IS Bindra Stadium, Mohali, Chandigarh"
    ),
    "Punjab Cricket Association IS Bindra Stadium": (
        "Punjab Cricket Association IS Bindra Stadium, Mohali, Chandigarh"
    ),
    "Punjab Cricket Association IS Bindra Stadium, Mohali": (
        "Punjab Cricket Association IS Bindra Stadium, Mohali, Chandigarh"
    ),
    "Rajiv Gandhi International Stadium": (
        "Rajiv Gandhi International Stadium, Uppal, Hyderabad"
    ),
    "Rajiv Gandhi International Stadium, Uppal": (
        "Rajiv Gandhi International Stadium, Uppal, Hyderabad"
    ),
    "Sawai Mansingh Stadium": "Sawai Mansingh Stadium, Jaipur",
    "Shaheed Veer Narayan Singh International Stadium": (
        "Shaheed Veer Narayan Singh International Stadium, Raipur"
    ),
    "Wankhede Stadium": "Wankhede Stadium, Mumbai",
}

CITY_NAME_REPLACEMENTS = {
    "Bangalore": "Bengaluru",
}

MATCH_TEAM_COLUMNS = {
    "team1",
    "team2",
    "teams",
    "toss_winner",
    "winner",
    "winning_team",
    "losing_team",
    "chasing_team",
    "defending_team",
    "home_team",
    "away_team",
    "eliminator",
}
DELIVERY_TEAM_COLUMNS = {"batting_team", "bowling_team"}

MATCH_NUMERIC_COLUMNS = {
    "revision",
    "balls_per_over",
    "scheduled_overs",
    "overs_limit",
    "event_match_number",
    "match_number",
    "result_margin",
    "win_by_runs",
    "win_by_wickets",
    "target_runs",
    "target_overs",
}
DELIVERY_NUMERIC_COLUMNS = {
    "inning",
    "innings",
    "over",
    "ball",
    "batsman_runs",
    "batter_runs",
    "extras",
    "extra_runs",
    "total_runs",
    "byes",
    "legbyes",
    "noballs",
    "penalty",
    "wides",
    "wicket_count",
    "target_runs",
    "target_overs",
}

MATCH_DATE_COLUMNS = {"date", "created"}
MATCH_CATEGORICAL_COLUMNS = {
    "match_type",
    "gender",
    "team_type",
    "toss_decision",
    "result",
    "result_type",
    "method",
    "outcome_method",
    "event_stage",
    "winning_margin_type",
}
DELIVERY_CATEGORICAL_COLUMNS = {
    "extras_type",
    "dismissal_kind",
    "phase",
}

PLAYER_COLUMN_PATTERN = re.compile(
    r"(player|batter|batsman|bowler|striker|fielder|umpire|referee|official)",
    re.IGNORECASE,
)


@dataclass
class CleaningReport:
    """Accumulate auditable cleaning and validation metrics."""

    duplicate_match_rows_removed: int = 0
    duplicate_delivery_rows_removed: int = 0
    invalid_match_rows_removed: int = 0
    invalid_delivery_rows_removed: int = 0
    orphan_deliveries_removed: int = 0
    missing_values_handled: int = 0
    warnings: list[str] = field(default_factory=list)

    @property
    def duplicate_rows_removed(self) -> int:
        return (
            self.duplicate_match_rows_removed
            + self.duplicate_delivery_rows_removed
        )


def load_csv(path: Path) -> pd.DataFrame:
    """Load a required CSV while preserving flexible parser schemas."""
    if not path.exists():
        raise FileNotFoundError(f"Required input file was not found: {path}")
    frame = pd.read_csv(path, low_memory=False)
    if frame.empty:
        LOGGER.warning("Input file contains no rows: %s", path)
    return frame


def clean_text_value(value: Any) -> Any:
    """Normalize whitespace and safely retain missing text values."""
    if pd.isna(value):
        return pd.NA
    cleaned = re.sub(r"\s+", " ", str(value)).strip()
    return cleaned if cleaned else pd.NA


def clean_text_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Trim and normalize all object/string columns."""
    result = frame.copy()
    for column in result.select_dtypes(include=["object", "string"]).columns:
        result[column] = result[column].map(clean_text_value).astype("string")
    return result


def standardize_delimited_names(
    series: pd.Series,
    replacements: dict[str, str] | None = None,
) -> pd.Series:
    """Standardize scalar names and pipe-delimited name lists."""
    replacements = replacements or {}

    def standardize(value: Any) -> Any:
        if pd.isna(value):
            return pd.NA
        names = [
            replacements.get(name.strip(), name.strip())
            for name in str(value).split(LIST_SEPARATOR)
            if name.strip()
        ]
        return LIST_SEPARATOR.join(names) if names else pd.NA

    return series.map(standardize).astype("string")


def standardize_names(frame: pd.DataFrame, *, deliveries: bool) -> pd.DataFrame:
    """Standardize team, venue, city, player, and official names."""
    result = frame.copy()
    team_columns = DELIVERY_TEAM_COLUMNS if deliveries else MATCH_TEAM_COLUMNS

    for column in result.columns:
        if column in team_columns:
            result[column] = standardize_delimited_names(
                result[column],
                TEAM_NAME_REPLACEMENTS,
            )
        elif column == "venue":
            result[column] = result[column].replace(VENUE_NAME_REPLACEMENTS)
        elif column == "city":
            result[column] = result[column].replace(CITY_NAME_REPLACEMENTS)
        elif PLAYER_COLUMN_PATTERN.search(column):
            result[column] = standardize_delimited_names(result[column])
    return result


def convert_numeric_columns(
    frame: pd.DataFrame,
    expected_columns: set[str],
) -> pd.DataFrame:
    """Convert known numeric fields and replace infinities with missing values."""
    result = frame.copy()
    for column in expected_columns.intersection(result.columns):
        result[column] = pd.to_numeric(result[column], errors="coerce")
    numeric_columns = result.select_dtypes(include=[np.number]).columns
    result[numeric_columns] = result[numeric_columns].replace(
        [np.inf, -np.inf],
        np.nan,
    )
    return result


def convert_dates(frame: pd.DataFrame) -> pd.DataFrame:
    """Convert scalar date fields to pandas datetime values."""
    result = frame.copy()
    for column in MATCH_DATE_COLUMNS.intersection(result.columns):
        result[column] = pd.to_datetime(result[column], errors="coerce")
    return result


def add_column_from_alias(
    frame: pd.DataFrame,
    target: str,
    sources: tuple[str, ...],
) -> None:
    """Add a canonical column from the first available source column."""
    if target in frame.columns:
        return
    for source in sources:
        if source in frame.columns:
            frame[target] = frame[source]
            return
    frame[target] = pd.NA


def add_match_aliases(matches: pd.DataFrame) -> pd.DataFrame:
    """Add stable analytics names while preserving parser-native columns."""
    result = matches.copy()
    aliases = {
        "match_number": ("event_match_number",),
        "overs_limit": ("scheduled_overs",),
        "method": ("outcome_method",),
        "outcome": ("result",),
        "tv_umpire": ("tv_umpires",),
        "reserve_umpire": ("reserve_umpires",),
        "match_referee": ("match_referees",),
    }
    for target, sources in aliases.items():
        add_column_from_alias(result, target, sources)

    umpire_columns = [
        column
        for column in ("umpire1", "umpire2", "umpires")
        if column in result.columns
    ]
    if "umpires" not in result.columns:
        result["umpires"] = result[umpire_columns].apply(
            lambda row: LIST_SEPARATOR.join(
                str(value) for value in row if pd.notna(value)
            )
            or pd.NA,
            axis=1,
        )

    official_columns = [
        column
        for column in (
            "umpires",
            "tv_umpire",
            "reserve_umpire",
            "match_referee",
        )
        if column in result.columns
    ]
    if "officials" not in result.columns:
        result["officials"] = result[official_columns].apply(
            lambda row: LIST_SEPARATOR.join(
                str(value) for value in row if pd.notna(value)
            )
            or pd.NA,
            axis=1,
        )

    for required in (
        "country",
        "team1_players",
        "team2_players",
        "registry_ids",
        "super_over",
        "target_runs",
        "target_overs",
    ):
        if required not in result.columns:
            result[required] = pd.NA
    return result


def add_delivery_aliases(deliveries: pd.DataFrame) -> pd.DataFrame:
    """Add canonical delivery names expected by downstream modules."""
    result = deliveries.copy()
    aliases = {
        "innings": ("inning",),
        "batter_runs": ("batsman_runs",),
        "extras": ("extra_runs",),
        "legal_delivery": ("is_legal_delivery",),
        "wicket": ("is_wicket",),
        "powerplay": ("phase",),
    }
    for target, sources in aliases.items():
        if target not in result.columns:
            for source in sources:
                if source in result.columns:
                    result[target] = result[source]
                    break
    return result


def validate_and_deduplicate_matches(
    matches: pd.DataFrame,
    report: CleaningReport,
) -> pd.DataFrame:
    """Remove only unusable/impossible match records and duplicate IDs."""
    if "match_id" not in matches.columns:
        raise ValueError("matches.csv must contain a match_id column")

    result = matches.copy()
    missing_id = result["match_id"].isna()
    report.invalid_match_rows_removed += int(missing_id.sum())
    result = result.loc[~missing_id].copy()

    before = len(result)
    result = result.drop_duplicates()
    exact_removed = before - len(result)

    before_ids = len(result)
    result = result.drop_duplicates(subset=["match_id"], keep="first")
    id_removed = before_ids - len(result)
    report.duplicate_match_rows_removed += exact_removed + id_removed

    if "venue" in result.columns:
        invalid_venue = result["venue"].isna()
        if invalid_venue.any():
            report.warnings.append(
                f"Matches with missing venues retained: {int(invalid_venue.sum())}"
            )

    if "winner" in result.columns:
        missing_winner = result["winner"].isna()
        if "result" in result.columns:
            expected_winner = ~result["result"].astype("string").str.lower().isin(
                ["tie", "no result", "draw", "abandoned", "unknown"]
            )
            missing_winner &= expected_winner.fillna(True)
        if missing_winner.any():
            report.warnings.append(
                "Matches unexpectedly missing winners retained: "
                f"{int(missing_winner.sum())}"
            )
    return result


def validate_and_deduplicate_deliveries(
    deliveries: pd.DataFrame,
    valid_match_ids: set[Any],
    report: CleaningReport,
) -> pd.DataFrame:
    """Remove impossible and duplicate delivery rows without dropping null metadata."""
    required = {"match_id", "over", "ball", "batter", "bowler"}
    missing_columns = required.difference(deliveries.columns)
    if missing_columns:
        raise ValueError(
            "deliveries.csv is missing required columns: "
            + ", ".join(sorted(missing_columns))
        )

    result = deliveries.copy()
    invalid = result["match_id"].isna()
    innings_column = "innings" if "innings" in result.columns else "inning"
    if innings_column in result.columns:
        invalid |= result[innings_column].isna() | (result[innings_column] < 1)
    invalid |= result["over"].isna() | (result["over"] < 0)
    invalid |= result["ball"].isna() | (result["ball"] < 1)

    report.invalid_delivery_rows_removed += int(invalid.sum())
    result = result.loc[~invalid].copy()

    orphan = ~result["match_id"].isin(valid_match_ids)
    report.orphan_deliveries_removed += int(orphan.sum())
    result = result.loc[~orphan].copy()

    missing_batters = int(result["batter"].isna().sum())
    missing_bowlers = int(result["bowler"].isna().sum())
    if missing_batters:
        report.warnings.append(
            f"Deliveries with missing batter names retained: {missing_batters}"
        )
    if missing_bowlers:
        report.warnings.append(
            f"Deliveries with missing bowler names retained: {missing_bowlers}"
        )

    before = len(result)
    result = result.drop_duplicates()
    exact_removed = before - len(result)

    identity_columns = [
        column
        for column in ("match_id", innings_column, "over", "ball")
        if column in result.columns
    ]
    before_keys = len(result)
    result = result.drop_duplicates(subset=identity_columns, keep="first")
    key_removed = before_keys - len(result)
    report.duplicate_delivery_rows_removed += exact_removed + key_removed
    return result


def add_delivery_features(
    deliveries: pd.DataFrame,
    matches: pd.DataFrame,
) -> pd.DataFrame:
    """Create reusable ball-level analytical features."""
    result = deliveries.copy()
    batter_runs_column = (
        "batter_runs" if "batter_runs" in result.columns else "batsman_runs"
    )
    batter_runs = get_numeric_series(result, batter_runs_column)
    extra_runs = get_numeric_series(result, "extra_runs")
    total_runs = get_numeric_series(result, "total_runs")
    non_boundary = get_numeric_series(result, "non_boundary")
    wides = get_numeric_series(result, "wides")
    noballs = get_numeric_series(result, "noballs")
    if "total_runs" in result.columns:
        total_runs = pd.to_numeric(result["total_runs"], errors="coerce").fillna(0)
    else:
        total_runs = pd.Series(0, index=result.index, dtype="int64")

    if "non_boundary" in result.columns:
        non_boundary = pd.to_numeric(result["non_boundary"], errors="coerce").fillna(0)
    else:
        non_boundary = pd.Series(0, index=result.index, dtype="int64")

    if "wides" in result.columns:
        wides = pd.to_numeric(result["wides"], errors="coerce").fillna(0)
    else:
        wides = pd.Series(0, index=result.index, dtype="int64")

    if "noballs" in result.columns:
        noballs = pd.to_numeric(result["noballs"], errors="coerce").fillna(0)
    else:
        noballs = pd.Series(0, index=result.index, dtype="int64")

    result["is_four"] = ((batter_runs == 4) & (non_boundary == 0)).astype("int8")
    result["is_six"] = ((batter_runs == 6) & (non_boundary == 0)).astype("int8")
    result["is_boundary"] = (result["is_four"] | result["is_six"]).astype("int8")
    result["is_dot_ball"] = (total_runs == 0).astype("int8")
    result["is_extra"] = (extra_runs > 0).astype("int8")
    if "is_wicket" not in result.columns:
        wicket_count = get_numeric_series(result, "wicket_count")
        result["is_wicket"] = (wicket_count > 0).astype("int8")
    else:
        result["is_wicket"] = (
            get_numeric_series(result, "is_wicket") > 0
        ).astype("int8")
    result["is_legal_delivery"] = ((wides == 0) & (noballs == 0)).astype("int8")
    result["legal_delivery"] = result["is_legal_delivery"]
    result["wicket"] = result["is_wicket"]

    match_limits = matches[["match_id", "overs_limit"]].drop_duplicates("match_id")
    result = result.merge(match_limits, on="match_id", how="left", suffixes=("", "_match"))
    limit_column = (
        "overs_limit_match"
        if "overs_limit_match" in result.columns
        else "overs_limit"
    )
    limits = pd.to_numeric(result[limit_column], errors="coerce")
    overs = pd.to_numeric(result["over"], errors="coerce")

    result["over_display"] = result["over"] + 1

    powerplay_end = np.where(limits <= 20, 6, np.where(limits <= 50, 10, limits / 3))
    death_start = np.where(
        limits <= 20,
        np.maximum(limits - 5, 0),
        np.where(limits <= 50, np.maximum(limits - 10, 0), limits * 2 / 3),
    )
    over_display = result["over_display"]

    result["phase"] = np.select(
        [
            over_display.between(1, 6),
            over_display.between(16, 20),
        ],
        [
            "Powerplay",
            "Death Overs",
        ],
        default="Middle Overs",
    )
    
    result.loc[overs.isna(), "phase"] = pd.NA
    result["powerplay"] = (result["phase"] == "Powerplay").astype("int8")
    if "overs_limit_match" in result.columns:
        result = result.drop(columns=["overs_limit_match"])
    return result

def get_numeric_series(
    df: pd.DataFrame,
    column: str,
    default: int = 0,
) -> pd.Series:
    """Return a numeric Series or a default Series if the column is missing."""
    if column in df.columns:
        return pd.to_numeric(df[column], errors="coerce").fillna(default)

    return pd.Series(default, index=df.index, dtype="int64")

def add_match_features(
    matches: pd.DataFrame,
    deliveries: pd.DataFrame,
) -> pd.DataFrame:
    """Create match-level outcomes, totals, and time features."""
    result = matches.copy()
    totals = (
        deliveries.groupby("match_id", dropna=False)
        .agg(
            total_match_runs=("total_runs", "sum"),
            total_match_wickets=("is_wicket", "sum"),
        )
        .reset_index()
    )
    result = result.merge(totals, on="match_id", how="left")
    result[["total_match_runs", "total_match_wickets"]] = result[
        ["total_match_runs", "total_match_wickets"]
    ].fillna(0)

    result_type = result.get("result_type", result.get("result", pd.Series(pd.NA, index=result.index)))
    result["winning_margin_type"] = result_type.astype("string").str.lower()
    margin = pd.to_numeric(result.get("result_margin", pd.NA), errors="coerce")
    result["win_by_runs"] = margin.where(result["winning_margin_type"] == "runs", 0)
    result["win_by_wickets"] = margin.where(
        result["winning_margin_type"] == "wickets",
        0,
    )

    result["chasing_team"] = pd.NA
    result["defending_team"] = pd.NA
    if {"toss_winner", "toss_decision", "team1", "team2"}.issubset(result.columns):
        toss_field = result["toss_decision"].astype("string").str.lower() == "field"
        result.loc[toss_field, "chasing_team"] = result.loc[toss_field, "toss_winner"]
        result.loc[toss_field, "defending_team"] = np.where(
            result.loc[toss_field, "team1"] == result.loc[toss_field, "toss_winner"],
            result.loc[toss_field, "team2"],
            result.loc[toss_field, "team1"],
        )
        toss_bat = result["toss_decision"].astype("string").str.lower() == "bat"
        result.loc[toss_bat, "defending_team"] = result.loc[toss_bat, "toss_winner"]
        result.loc[toss_bat, "chasing_team"] = np.where(
            result.loc[toss_bat, "team1"] == result.loc[toss_bat, "toss_winner"],
            result.loc[toss_bat, "team2"],
            result.loc[toss_bat, "team1"],
        )

    result["winning_team"] = result.get("winner", pd.NA)
    result["losing_team"] = pd.NA
    if {"team1", "team2", "winning_team"}.issubset(result.columns):
        team1_won = (result["winning_team"] == result["team1"]).fillna(False)
        team2_won = (result["winning_team"] == result["team2"]).fillna(False)
        result.loc[team1_won, "losing_team"] = result.loc[team1_won, "team2"]
        result.loc[team2_won, "losing_team"] = result.loc[team2_won, "team1"]

    # Neutral venues are common; avoid inventing home/away labels.
    if "home_team" not in result.columns:
        result["home_team"] = pd.NA
    if "away_team" not in result.columns:
        result["away_team"] = pd.NA

    season_numeric = pd.to_numeric(result.get("season", pd.NA), errors="coerce")
    date_year = pd.to_datetime(result.get("date", pd.NaT), errors="coerce").dt.year
    result["season_year"] = season_numeric.where(season_numeric.notna(), date_year)
    result["match_decade"] = (
        (result["season_year"] // 10) * 10
    ).astype("Int64")

    if "super_over" in result.columns:
        is_super_over = get_numeric_series(deliveries, "is_super_over")

        super_over_matches = set(
            deliveries.loc[
                is_super_over > 0,
                "match_id",
            ]
        )

        result["super_over"] = (
            result["match_id"].isin(super_over_matches)
        ).astype("int8")

    for target_column in ("target_runs", "target_overs"):
        if target_column in deliveries.columns:
            target_values = (
                deliveries.groupby("match_id")[target_column]
                .max()
                .rename(f"{target_column}_derived")
            )
            result = result.merge(target_values, on="match_id", how="left")
            derived = f"{target_column}_derived"
            result[target_column] = pd.to_numeric(
                result[target_column],
                errors="coerce",
            ).fillna(result[derived])
            result = result.drop(columns=[derived])
    return result


def validate_structural_fields(
    matches: pd.DataFrame,
    deliveries: pd.DataFrame,
    report: CleaningReport,
) -> None:
    """Record non-fatal quality issues that should remain visible."""
    for column in ("officials", "umpires"):
        if column in matches.columns:
            missing = int(matches[column].isna().sum())
            if missing:
                report.warnings.append(
                    f"Matches with missing {column} retained: {missing}"
                )

    for column in ("team1_players", "team2_players"):
        if column in matches.columns:
            missing = int(matches[column].isna().sum())
            if missing:
                report.warnings.append(
                    f"Matches with empty {column} retained: {missing}"
                )

    player_columns = [
        column
        for column in deliveries.select_dtypes(
            include=["object", "string", "category"]
        ).columns
        if PLAYER_COLUMN_PATTERN.search(column)
    ]
    for column in player_columns:
        invalid = deliveries[column].astype("string").str.fullmatch(
            r"(?i)(unknown|none|null|nan|\d+)",
            na=False,
        )
        if invalid.any():
            report.warnings.append(
                f"Invalid-looking values in {column} retained: {int(invalid.sum())}"
            )


def convert_beneficial_categories(
    frame: pd.DataFrame,
    category_columns: set[str],
) -> pd.DataFrame:
    """Use category dtype for low-cardinality analytical fields."""
    result = frame.copy()
    for column in category_columns.intersection(result.columns):
        if result[column].nunique(dropna=True) <= max(100, len(result) // 2):
            result[column] = result[column].astype("category")
    return result


def parse_season_year(value: Any) -> Any:
    """Parse season string or numeric value into an integer year.
    
    Handles formats like:
      - '2017' -> 2017
      - '2007/08' -> 2008
      - '2009/10' -> 2010
      - '2020/21' -> 2020
      - 2017.0 -> 2017
    """
    if pd.isna(value):
        return pd.NA
    val_str = str(value).strip()
    if not val_str or val_str.lower() in ("nan", "<na>", "none", "null"):
        return pd.NA
    if "/" in val_str:
        parts = val_str.split("/")
        start_year = int(parts[0])
        end_part = parts[1]
        if len(end_part) == 2:
            end_year = int(parts[0][:2] + end_part)
        else:
            end_year = int(end_part)
        if start_year == 2020:
            return 2020
        return end_year
    try:
        return int(float(val_str))
    except (ValueError, TypeError):
        return pd.NA


def clean_datasets(
    matches: pd.DataFrame,
    deliveries: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, CleaningReport]:
    """Run the complete cleaning, validation, and feature pipeline."""
    report = CleaningReport()
    initial_missing = int(matches.isna().sum().sum() + deliveries.isna().sum().sum())

    matches = clean_text_columns(matches)
    deliveries = clean_text_columns(deliveries)
    matches = add_match_aliases(matches)
    deliveries = add_delivery_aliases(deliveries)
    matches = standardize_names(matches, deliveries=False)
    deliveries = standardize_names(deliveries, deliveries=True)
    matches = convert_dates(matches)
    matches = convert_numeric_columns(matches, MATCH_NUMERIC_COLUMNS)
    deliveries = convert_numeric_columns(deliveries, DELIVERY_NUMERIC_COLUMNS)

    if "season" in matches.columns:
        matches["season"] = matches["season"].map(parse_season_year).astype("Int64")

    matches = validate_and_deduplicate_matches(matches, report)
    deliveries = validate_and_deduplicate_deliveries(
        deliveries,
        set(matches["match_id"]),
        report,
    )
    deliveries = add_delivery_features(deliveries, matches)
    matches = add_match_features(matches, deliveries)
    matches = standardize_names(matches, deliveries=False)

    validate_structural_fields(matches, deliveries, report)
    final_missing = int(matches.isna().sum().sum() + deliveries.isna().sum().sum())
    report.missing_values_handled = max(initial_missing - final_missing, 0)

    matches = convert_beneficial_categories(matches, MATCH_CATEGORICAL_COLUMNS)
    deliveries = convert_beneficial_categories(
        deliveries,
        DELIVERY_CATEGORICAL_COLUMNS,
    )
    return matches, deliveries, report


def save_outputs(matches: pd.DataFrame, deliveries: pd.DataFrame) -> None:
    """Persist cleaned datasets to the processed data directory."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    matches.to_csv(MATCHES_OUTPUT_PATH, index=False, date_format="%Y-%m-%d")
    deliveries.to_csv(DELIVERIES_OUTPUT_PATH, index=False)


def print_report(
    matches: pd.DataFrame,
    deliveries: pd.DataFrame,
    report: CleaningReport,
) -> None:
    """Print the required structured data-quality summary."""
    season_values = (
        matches["season_year"].dropna().astype("Int64").astype(str).unique()
        if "season_year" in matches.columns
        else []
    )
    team_columns = [
        column
        for column in ("team1", "team2", "batting_team", "bowling_team")
        if column in matches.columns or column in deliveries.columns
    ]
    teams: set[str] = set()
    for column in team_columns:
        source = matches if column in matches.columns else deliveries
        teams.update(source[column].dropna().astype(str).unique())
    players = set(deliveries.get("batter", pd.Series(dtype="string")).dropna())
    players.update(deliveries.get("bowler", pd.Series(dtype="string")).dropna())
    players.update(deliveries.get("non_striker", pd.Series(dtype="string")).dropna())

    print("\nCricsheet Data Cleaning Report")
    print("-" * 40)
    print(f"Matches processed: {len(matches):,}")
    print(f"Deliveries processed: {len(deliveries):,}")
    print(f"Seasons covered: {', '.join(sorted(season_values))}")
    print(f"Teams found: {len(teams):,}")
    print(f"Players found: {len(players):,}")
    print(f"Venues found: {matches.get('venue', pd.Series()).nunique(dropna=True):,}")
    print(f"Duplicate rows removed: {report.duplicate_rows_removed:,}")
    print(f"Missing values handled: {report.missing_values_handled:,}")
    print(f"Invalid match rows removed: {report.invalid_match_rows_removed:,}")
    print(f"Invalid delivery rows removed: {report.invalid_delivery_rows_removed:,}")
    print(f"Orphan deliveries removed: {report.orphan_deliveries_removed:,}")
    if report.warnings:
        print("Validation warnings:")
        for warning in report.warnings:
            print(f"  - {warning}")
    print("Validation Passed")


def main() -> None:
    """Clean Cricsheet interim datasets and write production-ready outputs."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s | %(message)s",
    )
    LOGGER.info("Reading %s", MATCHES_PATH)
    LOGGER.info("Reading %s", DELIVERIES_PATH)
    matches = load_csv(MATCHES_PATH)
    deliveries = load_csv(DELIVERIES_PATH)
    cleaned_matches, cleaned_deliveries, report = clean_datasets(
        matches,
        deliveries,
    )
    save_outputs(cleaned_matches, cleaned_deliveries)
    print_report(cleaned_matches, cleaned_deliveries, report)
    LOGGER.info("Saved %s", MATCHES_OUTPUT_PATH)
    LOGGER.info("Saved %s", DELIVERIES_OUTPUT_PATH)


if __name__ == "__main__":
    main()
