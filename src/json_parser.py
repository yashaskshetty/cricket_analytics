"""Parse Cricsheet IPL JSON files into match- and delivery-level CSV files.

The parser follows the Cricsheet JSON format while treating optional fields
defensively. One row is produced per match and one row per recorded delivery.
"""

from __future__ import annotations
from parsers.match_parser import parse_match
from parsers.delivery_parser import parse_deliveries
from parsers.reference_parser import parse_reference
from parsers.validator import validate_matches_schema, validate_deliveries_schema

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
JSON_DIRECTORY = PROJECT_ROOT / "data" / "raw" / "json"
INTERIM_DIRECTORY = PROJECT_ROOT / "data" / "interim"
MATCHES_OUTPUT_PATH = INTERIM_DIRECTORY / "matches.csv"
DELIVERIES_OUTPUT_PATH = INTERIM_DIRECTORY / "deliveries.csv"

LIST_SEPARATOR = " | "

MATCH_COLUMNS = [
    "match_id",
    "data_version",
    "created",
    "revision",
    "season",
    "date",
    "dates",
    "city",
    "venue",
    "match_type",
    "gender",
    "team_type",
    "balls_per_over",
    "scheduled_overs",
    "team1",
    "team2",
    "teams",
    "toss_winner",
    "toss_decision",
    "winner",
    "result",
    "result_type",
    "result_margin",
    "outcome_method",
    "eliminator",
    "player_of_match",
    "event_name",
    "event_match_number",
    "event_stage",
    "umpire1",
    "umpire2",
    "tv_umpires",
    "reserve_umpires",
    "match_referees",
    "team1_players",
    "team2_players",
    "registry_ids",
]

DELIVERY_COLUMNS = [
    "match_id",
    "inning",
    "batting_team",
    "bowling_team",
    "over",
    "ball",
    "batter",
    "bowler",
    "non_striker",
    "batter_runs",
    "extras_runs",
    "total_runs",
    "wides",
    "noballs",
    "byes",
    "legbyes",
    "penalty",
    "is_wicket",
    "dismissal_kind",
    "player_out",
    "fielder_1",
    "fielder_2",
    "fielder_3",
    "is_four",
    "is_six",
    "is_boundary",
    "is_dot_ball",
    "is_extra",
    "is_legal_delivery",
    "phase",
]


@dataclass
class ParsingSummary:
    """Track parser progress and files that could not be processed."""

    discovered_files: int = 0
    processed_files: int = 0
    matches_extracted: int = 0
    deliveries_extracted: int = 0
    skipped_files: list[str] = field(default_factory=list)


def _match_identifier(json_path: Path) -> int | str:
    """Use a numeric filename stem when available, otherwise retain the stem."""
    return int(json_path.stem) if json_path.stem.isdigit() else json_path.stem


def _squad_fields(reference: dict[str, Any], team1: Any, team2: Any) -> dict[str, Any]:
    """Flatten per-team squads and the player registry from parsed reference data.

    parse_reference() already extracts this from the Cricsheet JSON; this
    reshapes it into the flat, delimited-string fields MATCH_COLUMNS expects.
    """
    players_by_team: dict[str, list[str]] = {}
    for record in reference.get("players", []):
        team = record.get("team")
        player = record.get("player")
        if team and player:
            players_by_team.setdefault(team, []).append(str(player))

    registry_pairs = [
        f"{record['player']}:{record['player_id']}"
        for record in reference.get("registry", [])
        if record.get("player") and record.get("player_id")
    ]

    return {
        "team1_players": LIST_SEPARATOR.join(players_by_team.get(team1, [])) or None,
        "team2_players": LIST_SEPARATOR.join(players_by_team.get(team2, [])) or None,
        "registry_ids": LIST_SEPARATOR.join(registry_pairs) or None,
    }


def parse_json_file(
    json_path: Path,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Load and parse one Cricsheet JSON file."""
    try:
        with json_path.open("r", encoding="utf-8") as json_file:
            match_data = json.load(json_file)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"invalid JSON at line {exc.lineno}, column {exc.colno}"
        ) from exc
    except OSError as exc:
        raise OSError(f"could not read file: {exc}") from exc

    if not isinstance(match_data, Mapping):
        raise ValueError("top-level JSON value is not an object")

    match_id = str(_match_identifier(json_path))

    match_record = parse_match(
        match_data,
        match_id=match_id,
    )

    delivery_records = parse_deliveries(
        match_data,
        match_id=match_id,
    )

    reference_data = parse_reference(
        match_data,
        match_id=match_id,
    )
    match_record.update(
        _squad_fields(
            reference_data,
            match_record.get("team1"),
            match_record.get("team2"),
        )
    )

    return match_record, delivery_records


def parse_cricsheet_directory(
    json_directory: Path,
) -> tuple[pd.DataFrame, pd.DataFrame, ParsingSummary]:
    """Parse all JSON files in a directory into two pandas DataFrames."""
    if not json_directory.exists():
        raise FileNotFoundError(f"JSON directory was not found: {json_directory}")
    if not json_directory.is_dir():
        raise NotADirectoryError(f"JSON path is not a directory: {json_directory}")

    json_paths = sorted(json_directory.glob("*.json"))
    if not json_paths:
        raise FileNotFoundError(f"No JSON files were found in: {json_directory}")

    summary = ParsingSummary(discovered_files=len(json_paths))
    match_records: list[dict[str, Any]] = []
    delivery_records: list[dict[str, Any]] = []

    for json_path in json_paths:
        try:
            match_record, match_deliveries = parse_json_file(json_path)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            summary.skipped_files.append(f"{json_path.name}: {exc}")
            continue

        match_records.append(match_record)
        delivery_records.extend(match_deliveries)
        summary.processed_files += 1

    matches = pd.DataFrame.from_records(match_records, columns=MATCH_COLUMNS)
    deliveries = pd.DataFrame.from_records(
        delivery_records,
        columns=DELIVERY_COLUMNS,
    )
    summary.matches_extracted = len(matches)
    summary.deliveries_extracted = len(deliveries)
    return matches, deliveries, summary


def save_dataframes(
    matches: pd.DataFrame,
    deliveries: pd.DataFrame,
) -> None:
    """Save parsed match and delivery datasets to the interim data directory."""
    INTERIM_DIRECTORY.mkdir(parents=True, exist_ok=True)
    try:
        matches.to_csv(MATCHES_OUTPUT_PATH, index=False)
        deliveries.to_csv(DELIVERIES_OUTPUT_PATH, index=False)
    except OSError as exc:
        raise OSError(f"Failed to save parsed CSV files: {exc}") from exc


def print_parsing_summary(summary: ParsingSummary) -> None:
    """Print parser counts and details of any invalid or skipped files."""
    print("\nCricsheet JSON Parsing Summary")
    print("-" * 40)
    print(f"JSON files discovered: {summary.discovered_files}")
    print(f"JSON files processed: {summary.processed_files}")
    print(f"Matches extracted: {summary.matches_extracted}")
    print(f"Deliveries extracted: {summary.deliveries_extracted}")
    print(f"Skipped or invalid files: {len(summary.skipped_files)}")

    if summary.skipped_files:
        for skipped_file in summary.skipped_files:
            print(f"  - {skipped_file}")
    else:
        print("  None")


def main() -> None:
    """Parse all IPL JSON files, validate the result, and write interim CSVs."""
    matches, deliveries, summary = parse_cricsheet_directory(JSON_DIRECTORY)

    match_report = validate_matches_schema(matches)
    delivery_report = validate_deliveries_schema(deliveries, set(matches["match_id"]))

    print("\nSchema Validation")
    print("-" * 40)
    for warning in match_report.warnings + delivery_report.warnings:
        print(f"  WARNING: {warning}")
    for error in match_report.errors + delivery_report.errors:
        print(f"  ERROR: {error}")

    if not (match_report.is_valid and delivery_report.is_valid):
        raise ValueError(
            "Parsed data failed schema validation; see errors above. "
            "Interim CSVs were not written."
        )

    save_dataframes(matches, deliveries)
    print_parsing_summary(summary)
    print(f"\nCreated: {MATCHES_OUTPUT_PATH}")
    print(f"Created: {DELIVERIES_OUTPUT_PATH}")


if __name__ == "__main__":
    main()
