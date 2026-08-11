"""Parse Cricsheet IPL JSON files into match- and delivery-level CSV files.

The parser follows the Cricsheet JSON format while treating optional fields
defensively. One row is produced per match and one row per recorded delivery.
"""

from __future__ import annotations
from parsers.match_parser import parse_match
from parsers.delivery_parser import parse_deliveries
from parsers.reference_parser import parse_reference

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
JSON_DIRECTORY = PROJECT_ROOT / "data" / "raw" / "json"
INTERIM_DIRECTORY = PROJECT_ROOT / "data" / "interim"
MATCHES_OUTPUT_PATH = INTERIM_DIRECTORY / "matches.csv"
DELIVERIES_OUTPUT_PATH = INTERIM_DIRECTORY / "deliveries.csv"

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
]

DELIVERY_COLUMNS = [
    "match_id",
    "inning",
    "batting_team",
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

EXTRA_TYPES = ("byes", "legbyes", "noballs", "penalty", "wides")


@dataclass
class ParsingSummary:
    """Track parser progress and files that could not be processed."""

    discovered_files: int = 0
    processed_files: int = 0
    matches_extracted: int = 0
    deliveries_extracted: int = 0
    skipped_files: list[str] = field(default_factory=list)


def _as_mapping(value: Any) -> Mapping[str, Any]:
    """Return a mapping for nested JSON access, or an empty mapping."""
    return value if isinstance(value, Mapping) else {}


def _as_list(value: Any) -> list[Any]:
    """Normalize optional scalar/list JSON values to a list."""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return [value]


def _join_values(values: Any, separator: str = " | ") -> str:
    """Serialize a scalar or sequence into a stable CSV-friendly string."""
    return separator.join(
        str(value) for value in _as_list(values) if value not in (None, "")
    )


def _first_value(values: Any, default: Any = None) -> Any:
    """Return the first value from an optional Cricsheet list."""
    normalized_values = _as_list(values)
    return normalized_values[0] if normalized_values else default


def _match_identifier(json_path: Path) -> int | str:
    """Use a numeric filename stem when available, otherwise retain the stem."""
    return int(json_path.stem) if json_path.stem.isdigit() else json_path.stem


def _extract_result(outcome: Mapping[str, Any]) -> tuple[str, str, Any]:
    """Return a normalized result label, margin type, and margin value."""
    result_by = _as_mapping(outcome.get("by"))
    if result_by:
        result_type, result_margin = next(iter(result_by.items()))
        return str(result_type), str(result_type), result_margin
    if outcome.get("result"):
        result = str(outcome["result"])
        return result, result, None
    if outcome.get("eliminator"):
        return "tie", "eliminator", None
    if outcome.get("winner"):
        return "winner", "winner", None
    return "unknown", "unknown", None


def extract_match_record(
    match_data: Mapping[str, Any],
    match_id: int | str,
) -> dict[str, Any]:
    """Flatten match metadata from one Cricsheet JSON document."""
    meta = _as_mapping(match_data.get("meta"))
    info = _as_mapping(match_data.get("info"))
    event = _as_mapping(info.get("event"))
    toss = _as_mapping(info.get("toss"))
    outcome = _as_mapping(info.get("outcome"))
    officials = _as_mapping(info.get("officials"))

    teams = _as_list(info.get("teams"))
    dates = [str(date) for date in _as_list(info.get("dates"))]
    umpires = _as_list(officials.get("umpires"))
    result, result_type, result_margin = _extract_result(outcome)

    return {
        "match_id": match_id,
        "data_version": meta.get("data_version"),
        "created": meta.get("created"),
        "revision": meta.get("revision"),
        "season": info.get("season"),
        "date": _first_value(dates),
        "dates": _join_values(dates),
        "city": info.get("city"),
        "venue": info.get("venue"),
        "match_type": info.get("match_type"),
        "gender": info.get("gender"),
        "team_type": info.get("team_type"),
        "balls_per_over": info.get("balls_per_over"),
        "scheduled_overs": info.get("overs"),
        "team1": teams[0] if len(teams) >= 1 else None,
        "team2": teams[1] if len(teams) >= 2 else None,
        "teams": _join_values(teams),
        "toss_winner": toss.get("winner"),
        "toss_decision": toss.get("decision"),
        "winner": outcome.get("winner"),
        "result": result,
        "result_type": result_type,
        "result_margin": result_margin,
        "outcome_method": outcome.get("method"),
        "eliminator": outcome.get("eliminator"),
        "player_of_match": _join_values(info.get("player_of_match")),
        "event_name": event.get("name"),
        "event_match_number": event.get("match_number"),
        "event_stage": event.get("stage"),
        "umpire1": umpires[0] if len(umpires) >= 1 else None,
        "umpire2": umpires[1] if len(umpires) >= 2 else None,
        "tv_umpires": _join_values(officials.get("tv_umpires")),
        "reserve_umpires": _join_values(officials.get("reserve_umpires")),
        "match_referees": _join_values(officials.get("match_referees")),
    }


def _opposition_team(teams: list[Any], batting_team: Any) -> Any:
    """Find the bowling team from the match team list."""
    return next((team for team in teams if team != batting_team), None)


def _extract_wicket_fields(wickets: Any) -> dict[str, Any]:
    """Flatten zero, one, or multiple wickets recorded on a delivery."""
    wicket_records = [
        wicket for wicket in _as_list(wickets) if isinstance(wicket, Mapping)
    ]
    dismissed_players = [
        wicket.get("player_out")
        for wicket in wicket_records
        if wicket.get("player_out")
    ]
    dismissal_kinds = [
        wicket.get("kind") for wicket in wicket_records if wicket.get("kind")
    ]
    fielders: list[str] = []
    for wicket in wicket_records:
        for fielder in _as_list(wicket.get("fielders")):
            if isinstance(fielder, Mapping):
                fielder_name = fielder.get("name")
            else:
                fielder_name = fielder
            if fielder_name:
                fielders.append(str(fielder_name))

    return {
        "is_wicket": int(bool(wicket_records)),
        "wicket_count": len(wicket_records),
        "player_dismissed": _join_values(dismissed_players),
        "dismissal_kind": _join_values(dismissal_kinds),
        "fielders": _join_values(fielders),
    }


def extract_delivery_records(
    match_data: Mapping[str, Any],
    match_id: int | str,
) -> list[dict[str, Any]]:
    """Flatten every delivery from every innings in one match."""
    info = _as_mapping(match_data.get("info"))
    teams = _as_list(info.get("teams"))
    delivery_records: list[dict[str, Any]] = []

    for innings_number, innings in enumerate(
        _as_list(match_data.get("innings")),
        start=1,
    ):
        if not isinstance(innings, Mapping):
            continue

        batting_team = innings.get("team")
        bowling_team = _opposition_team(teams, batting_team)
        target = _as_mapping(innings.get("target"))
        is_super_over = bool(innings.get("super_over", False))

        for over_data in _as_list(innings.get("overs")):
            if not isinstance(over_data, Mapping):
                continue

            over_number = over_data.get("over")
            for delivery_number, delivery in enumerate(
                _as_list(over_data.get("deliveries")),
                start=1,
            ):
                if not isinstance(delivery, Mapping):
                    continue

                runs = _as_mapping(delivery.get("runs"))
                extras = _as_mapping(delivery.get("extras"))
                wicket_fields = _extract_wicket_fields(delivery.get("wickets"))
                extras_present = [
                    extra_type
                    for extra_type in EXTRA_TYPES
                    if extras.get(extra_type, 0)
                ]

                delivery_records.append(
                    {
                        "match_id": match_id,
                        "inning": innings_number,
                        "batting_team": batting_team,
                        "bowling_team": bowling_team,
                        "is_super_over": int(is_super_over),
                        "target_runs": target.get("runs"),
                        "target_overs": target.get("overs"),
                        "over": over_number,
                        "ball": delivery_number,
                        "delivery_number": (
                            f"{over_number}.{delivery_number}"
                            if over_number is not None
                            else str(delivery_number)
                        ),
                        "batter": delivery.get("batter"),
                        "bowler": delivery.get("bowler"),
                        "non_striker": delivery.get("non_striker"),
                        "batsman_runs": runs.get("batter", 0),
                        "extra_runs": runs.get("extras", 0),
                        "total_runs": runs.get("total", 0),
                        "non_boundary": int(bool(runs.get("non_boundary", False))),
                        "extras_type": _join_values(extras_present),
                        "byes": extras.get("byes", 0),
                        "legbyes": extras.get("legbyes", 0),
                        "noballs": extras.get("noballs", 0),
                        "penalty": extras.get("penalty", 0),
                        "wides": extras.get("wides", 0),
                        **wicket_fields,
                    }
                )

    return delivery_records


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
    """Parse all IPL JSON files and generate interim CSV datasets."""
    matches, deliveries, summary = parse_cricsheet_directory(JSON_DIRECTORY)
    save_dataframes(matches, deliveries)
    print_parsing_summary(summary)
    print(f"\nCreated: {MATCHES_OUTPUT_PATH}")
    print(f"Created: {DELIVERIES_OUTPUT_PATH}")


if __name__ == "__main__":
    main()
