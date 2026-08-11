"""
delivery_parser.py

Production-grade parser for extracting ball-by-ball delivery data from
Cricsheet JSON files.

Author: Yashas
Project: AI-Powered Cricket Analytics & Performance Intelligence System
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


def parse_delivery(
    delivery: Dict[str, Any],
    *,
    match_id: str,
    innings_number: int,
    batting_team: str,
    bowling_team: str | None,
    over_number: int,
    ball_number: int,
) -> Dict[str, Any]:
    """
    Parse a single delivery.

    Parameters
    ----------
    delivery : dict
        One delivery object from the Cricsheet JSON.

    Returns
    -------
    dict
        Flattened delivery record.
    """
    # -----------------------------
    # Basic Player Information
    # -----------------------------
    batter = delivery.get("batter")
    bowler = delivery.get("bowler")
    non_striker = delivery.get("non_striker")

    # -----------------------------
    # Runs
    # -----------------------------
    runs = delivery.get("runs", {})

    batter_runs = runs.get("batter", 0)
    extras_runs = runs.get("extras", 0)
    total_runs = runs.get("total", 0)

    # -----------------------------
    # Extras
    # -----------------------------
    extras = delivery.get("extras", {})

    wides = extras.get("wides", 0)
    noballs = extras.get("noballs", 0)
    byes = extras.get("byes", 0)
    legbyes = extras.get("legbyes", 0)
    penalty = extras.get("penalty", 0)

    # -----------------------------
    # Wickets
    # -----------------------------
    wickets = delivery.get("wickets", [])

    is_wicket = len(wickets) > 0

    wicket_kind = None
    player_out = None

    fielder_1 = None
    fielder_2 = None
    fielder_3 = None

    if is_wicket:
        wicket = wickets[0]

        wicket_kind = wicket.get("kind")
        player_out = wicket.get("player_out")

        fielders = wicket.get("fielders", [])

        if len(fielders) > 0:
            fielder_1 = fielders[0].get("name")

        if len(fielders) > 1:
            fielder_2 = fielders[1].get("name")

        if len(fielders) > 2:
            fielder_3 = fielders[2].get("name")

    # -----------------------------
    # Derived Flags
    # -----------------------------
    is_four = batter_runs == 4

    is_six = batter_runs == 6

    is_boundary = is_four or is_six

    is_dot_ball = (
        total_runs == 0
    )

    is_extra = extras_runs > 0

    is_legal_delivery = (
        wides == 0 and noballs == 0
    )

    # -----------------------------
    # Match Phase
    # -----------------------------
    if over_number <= 5:
        phase = "Powerplay"

    elif over_number <= 14:
        phase = "Middle Overs"

    else:
        phase = "Death Overs"

    # -----------------------------
    # Final Record
    # -----------------------------
    return {

        "match_id": match_id,

        "inning": innings_number,

        "batting_team": batting_team,
        "bowling_team": bowling_team,

        "over": over_number,

        "ball": ball_number,

        "batter": batter,
        "bowler": bowler,
        "non_striker": non_striker,

        "batter_runs": batter_runs,
        "extras_runs": extras_runs,
        "total_runs": total_runs,

        "wides": wides,
        "noballs": noballs,
        "byes": byes,
        "legbyes": legbyes,
        "penalty": penalty,

        "is_wicket": is_wicket,
        "dismissal_kind": wicket_kind,
        "player_out": player_out,

        "fielder_1": fielder_1,
        "fielder_2": fielder_2,
        "fielder_3": fielder_3,

        "is_four": is_four,
        "is_six": is_six,
        "is_boundary": is_boundary,
        "is_dot_ball": is_dot_ball,
        "is_extra": is_extra,
        "is_legal_delivery": is_legal_delivery,

        "phase": phase,
    }


def parse_over(
    over_data: Dict[str, Any],
    *,
    match_id: str,
    innings_number: int,
    batting_team: str,
    bowling_team: str | None,
) -> List[Dict[str, Any]]:
    """
    Parse all deliveries from one over.
    """
    over_number = over_data.get("over")

    deliveries = over_data.get("deliveries", [])

    parsed_deliveries: List[Dict[str, Any]] = []

    for ball_number, delivery in enumerate(deliveries, start=1):

        parsed_delivery = parse_delivery(
            delivery=delivery,
            match_id=match_id,
            innings_number=innings_number,
            batting_team=batting_team,
            bowling_team=bowling_team,
            over_number=over_number,
            ball_number=ball_number,
        )

        parsed_deliveries.append(parsed_delivery)

    return parsed_deliveries


def parse_innings(
    innings_data: Dict[str, Any],
    *,
    match_id: str,
    innings_number: int,
    teams: List[str] | None = None,
) -> List[Dict[str, Any]]:
    """
    Parse one innings.

    ``teams`` is the match's full team list (from info.teams); the bowling
    side is derived as whichever of the two teams is not batting.
    """
    batting_team = innings_data.get("team")
    bowling_team = next(
        (team for team in (teams or []) if team != batting_team),
        None,
    )

    overs = innings_data.get("overs", [])

    parsed_innings: List[Dict[str, Any]] = []

    for over in overs:

        parsed_over = parse_over(
            over_data=over,
            match_id=match_id,
            innings_number=innings_number,
            batting_team=batting_team,
            bowling_team=bowling_team,
        )

        parsed_innings.extend(parsed_over)

    return parsed_innings


def parse_deliveries(
    match_data: Dict[str, Any],
    *,
    match_id: str,
) -> List[Dict[str, Any]]:
    """
    Parse all innings from a Cricsheet match.

    Returns
    -------
    list[dict]
        Flattened delivery records.
    """
    innings_list = match_data.get("innings", [])
    teams = match_data.get("info", {}).get("teams", [])

    parsed_match: List[Dict[str, Any]] = []

    for innings_number, innings in enumerate(innings_list, start=1):

        parsed_innings = parse_innings(
            innings_data=innings,
            match_id=match_id,
            innings_number=innings_number,
            teams=teams,
        )

        parsed_match.extend(parsed_innings)

    return parsed_match