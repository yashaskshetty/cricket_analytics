"""Natural-language query router with two answer paths.

The default path is a deterministic, pattern-based router: it
recognizes a fixed set of query *patterns* -- leaderboards (optionally
scoped by season/team/venue/phase), player profiles, player-vs-player
comparisons, batter-vs-bowler head-to-head, batter-vs-bowler-type
matchups, team records (including chase/defend strength), win
probability, and form projection -- extracts the entities mentioned
(player/team/venue names, a year, a phase, a "top N" count), and calls
the corresponding real function in src/analytics or src/intelligence
directly. Every returned "answer" from this path is a plain sentence
built from a number this codebase actually computed -- never a
model-generated guess.

When CPIS_LLM_PROVIDER is set (see `_llm_configured()`), answer_query()
instead tries `_llm_answer()` first: Claude is given a set of
tool-calling functions that are themselves thin wrappers over the same
src/analytics and src/intelligence functions the deterministic router
calls, so the model can only cite numbers those functions actually
returned -- it composes the final sentence but never invents a
statistic. This is what lets the "Ask CPIS" tab handle genuinely
free-form phrasing instead of only the fixed patterns below. If the
provider isn't configured, the SDK isn't installed, or the LLM call
fails for any reason, `_llm_answer()` returns None and answer_query()
falls back to the always-available deterministic path.

Conversational follow-ups: pass the `context` dict returned by a
previous call back in as `context=` on the next call. On the
deterministic path, a query with no explicit player/team ("what about
strike rate?") resolves against the last-mentioned player/team instead
of falling through to "unrecognized" -- see _apply_context(). On the
LLM path, `context["llm_history"]` carries the raw conversation turns
so multi-turn follow-ups ("and his strike rate against Bumrah?") work
the same way a chat conversation would.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

import pandas as pd

from src.analytics import player_analytics as pa
from src.analytics import team_analytics as ta
from src.intelligence import bowler_styles, player_aliases, prediction, rankings

LLM_PROVIDER = os.environ.get("CPIS_LLM_PROVIDER", "").strip()
LLM_MODEL = os.environ.get("CPIS_LLM_MODEL", "claude-opus-5").strip() or "claude-opus-5"
_LLM_MAX_TOOL_ROUNDS = 6
_LLM_HISTORY_MESSAGES = 12  # ~6 turns of raw SDK message objects kept for follow-ups


def _llm_configured() -> bool:
    return bool(LLM_PROVIDER)


_LLM_SYSTEM_PROMPT = """You are CPIS, the intelligence layer of a cricket analytics dashboard covering IPL matches.

Answer the user's cricket question using ONLY the tools provided -- every
number in your final answer must come from a tool result. Never invent,
estimate, or recall a statistic from your own training knowledge; if the
tools cannot answer the question, say so plainly instead of guessing.

Rules:
- Always call search_players before any other player-specific tool, unless
  the exact player name was already confirmed earlier in this conversation.
- This dataset stores scorecard-abbreviated player names (e.g. "V Kohli", not
  "Virat Kohli") -- always use the exact string search_players returns.
- Team names must be passed exactly as they appear in the tool schemas.
- Keep your final answer to 2-4 sentences, direct and numeric, in the voice
  of a sports analyst. Do not describe which tools you called or narrate your
  process.
- If a tool reports no data or an error, say so honestly rather than filling
  the gap with a guess.
- Label model-generated predictions (win probability, next-innings form
  projection) as estimates, not certainties -- never state them as fact.
"""


def _search_players_fuzzy(query: str, players: list[str], limit: int = 8) -> list[str]:
    """Case-insensitive substring search over canonical names and known
    full-name aliases -- looser than the deterministic router's word-
    boundary matcher, since this is meant to help an LLM find the right
    name from a partial or full-name guess rather than parse free text.
    """
    q = query.strip().lower()
    if not q:
        return []
    direct = [p for p in players if q in p.lower()]
    alias_hits = [
        canonical
        for alias, canonical in player_aliases.PLAYER_ALIASES.items()
        if canonical in players and (q in alias or alias in q)
    ]
    combined = list(dict.fromkeys(direct + alias_hits))
    return combined[:limit]


def _resolve_player(name: str, players: list[str]) -> str | None:
    if not name:
        return None
    lower_map = {p.lower(): p for p in players}
    if name.strip().lower() in lower_map:
        return lower_map[name.strip().lower()]
    canonical = player_aliases.PLAYER_ALIASES.get(name.strip().lower())
    return canonical if canonical in players else None


def _resolve_team(name: str, teams: list[str]) -> str | None:
    if not name:
        return None
    lower_map = {t.lower(): t for t in teams}
    return lower_map.get(name.strip().lower())


def _llm_tool_definitions(teams: list[str]) -> list[dict[str, Any]]:
    """JSON tool schemas for the LLM path. Every tool is a thin, read-only
    wrapper over a function this codebase already uses elsewhere (see
    `_dispatch_llm_tool`) -- there is no tool here that can write data or
    answer from anything other than a real aggregation.
    """
    return [
        {
            "name": "search_players",
            "description": (
                "Search this dataset's player roster by partial or full name. Always call this "
                "first to resolve a player the user names before calling any other player tool "
                "-- this dataset stores scorecard-abbreviated names (e.g. 'V Kohli', not 'Virat "
                "Kohli'), and every other player tool requires the exact name this returns."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Partial or full player name, e.g. 'Kohli' or 'Virat Kohli'."}
                },
                "required": ["query"],
            },
        },
        {
            "name": "get_player_profile",
            "description": "Full batting and bowling career summary for one player: runs, average, strike rate, wickets, economy, role, primary team.",
            "input_schema": {
                "type": "object",
                "properties": {"player": {"type": "string", "description": "Exact player name as returned by search_players."}},
                "required": ["player"],
            },
        },
        {
            "name": "compare_players",
            "description": "Side-by-side batting and bowling stats for two players.",
            "input_schema": {
                "type": "object",
                "properties": {"player1": {"type": "string"}, "player2": {"type": "string"}},
                "required": ["player1", "player2"],
            },
        },
        {
            "name": "head_to_head",
            "description": "One specific batter's record against one specific bowler in this dataset: runs, balls, strike rate, dismissals, boundaries, dot balls, and the bowler's figures in that matchup.",
            "input_schema": {
                "type": "object",
                "properties": {"batter": {"type": "string"}, "bowler": {"type": "string"}},
                "required": ["batter", "bowler"],
            },
        },
        {
            "name": "bowler_type_matchup",
            "description": "How a batter performs against categories of bowling (pace, spin, left-arm, right-arm, off-spin, leg-spin), with batting average per category.",
            "input_schema": {
                "type": "object",
                "properties": {"player": {"type": "string"}},
                "required": ["player"],
            },
        },
        {
            "name": "similar_players",
            "description": "Nearest-neighbor batters with the most similar career profile (average, strike rate, boundary %, dot ball %) to a given player.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "player": {"type": "string"},
                    "n": {"type": "integer", "description": "How many similar players to return.", "default": 5},
                },
                "required": ["player"],
            },
        },
        {
            "name": "project_form",
            "description": "Model-generated projection of a player's next-innings runs, based on a recency-weighted blend of recent innings, plus their career average and recent innings list.",
            "input_schema": {
                "type": "object",
                "properties": {"player": {"type": "string"}},
                "required": ["player"],
            },
        },
        {
            "name": "team_record",
            "description": "One team's overall win/loss record in this dataset.",
            "input_schema": {
                "type": "object",
                "properties": {"team": {"type": "string", "enum": teams}},
                "required": ["team"],
            },
        },
        {
            "name": "compare_teams",
            "description": "Win/loss record for two teams side by side.",
            "input_schema": {
                "type": "object",
                "properties": {"team1": {"type": "string", "enum": teams}, "team2": {"type": "string", "enum": teams}},
                "required": ["team1", "team2"],
            },
        },
        {
            "name": "win_probability",
            "description": "Model-estimated win probability for a hypothetical match between two teams, optionally given a toss winner. This is a trained model's estimate, not a certainty -- always present it as one.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "team1": {"type": "string", "enum": teams},
                    "team2": {"type": "string", "enum": teams},
                    "toss_winner": {"type": "string", "enum": teams, "description": "Optional -- omit if the toss outcome is unknown or unspecified."},
                },
                "required": ["team1", "team2"],
            },
        },
        {
            "name": "leaderboard",
            "description": "Top-N leaderboard for a batting or bowling stat, optionally scoped to a season, team, venue, and/or match phase. Use this for 'best X', 'top N', 'who leads Y' questions.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "stat": {"type": "string", "enum": ["runs", "batting_average", "strike_rate", "wickets", "economy"]},
                    "n": {"type": "integer", "default": 5},
                    "year": {"type": "integer", "description": "Optional season year, e.g. 2023."},
                    "team": {"type": "string", "enum": teams, "description": "Optional -- scope to one team."},
                    "venue": {"type": "string", "description": "Optional -- scope to one venue, free text (matched by its distinctive words)."},
                    "phase": {"type": "string", "enum": ["Powerplay", "Middle Overs", "Death Overs"], "description": "Optional -- scope to one phase of the innings."},
                },
                "required": ["stat"],
            },
        },
        {
            "name": "venue_rankings",
            "description": "Venues ranked by average innings score (highest-scoring grounds first).",
            "input_schema": {"type": "object", "properties": {"n": {"type": "integer", "default": 5}}},
        },
        {
            "name": "team_rankings",
            "description": "Teams ranked by overall win percentage.",
            "input_schema": {"type": "object", "properties": {"n": {"type": "integer", "default": 5}}},
        },
        {
            "name": "chase_defend_rankings",
            "description": "Teams ranked by their win rate specifically while chasing or while defending a total.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "enum": ["chase", "defend"]},
                    "n": {"type": "integer", "default": 5},
                },
                "required": ["mode"],
            },
        },
    ]


def _llm_leaderboard(args: dict[str, Any], matches: pd.DataFrame, deliveries: pd.DataFrame) -> dict[str, Any]:
    stat = args.get("stat")
    n = int(args.get("n") or 5)
    year = args.get("year")
    team = args.get("team") or None
    venue_query = args.get("venue") or None
    phase = args.get("phase") or None

    venue_variants, venue_display = None, None
    if venue_query and "venue" in matches.columns:
        found = _find_venue(str(venue_query).lower(), sorted(matches["venue"].dropna().unique()))
        if found:
            venue_display, venue_variants = found

    bat_stats = {"runs": "top_run_scorers", "batting_average": "best_batting_averages", "strike_rate": "best_strike_rates"}
    bowl_stats = {"wickets": "top_wicket_takers", "economy": "best_bowling_economy"}

    if stat in bat_stats:
        d, min_balls = _scope(deliveries, matches, year, team, "bat", venue_variants, phase)
        data = getattr(rankings, bat_stats[stat])(d, n=n, min_balls=min_balls)
    elif stat in bowl_stats:
        d, min_balls = _scope(deliveries, matches, year, team, "bowl", venue_variants, phase)
        data = getattr(rankings, bowl_stats[stat])(d, n=n, min_balls=min_balls)
    else:
        return {"ok": False, "error": f"Unknown stat '{stat}'."}

    if not data:
        return {"ok": False, "error": "No qualified data under this scope."}
    return {"ok": True, "data": data, "scope": {"year": year, "team": team, "venue": venue_display, "phase": phase}}


def _dispatch_llm_tool(name: str, args: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    """Execute one LLM-requested tool call against the real analytics
    functions, returning a JSON-serializable envelope. Every branch either
    returns real computed data or an honest error -- there is no path
    that fabricates a number.
    """
    matches, deliveries = ctx["matches"], ctx["deliveries"]
    players, teams = ctx["players"], ctx["teams"]
    win_model = ctx["win_model"]

    try:
        if name == "search_players":
            hits = _search_players_fuzzy(str(args.get("query", "")), players)
            return {"ok": True, "matches": hits} if hits else {"ok": False, "error": "No matching player in this dataset."}

        if name == "get_player_profile":
            player = _resolve_player(args.get("player", ""), players)
            if not player:
                return {"ok": False, "error": "Unknown player -- call search_players first."}
            return {"ok": True, "data": pa.player_profile(deliveries, player)}

        if name == "compare_players":
            p1 = _resolve_player(args.get("player1", ""), players)
            p2 = _resolve_player(args.get("player2", ""), players)
            if not p1 or not p2:
                return {"ok": False, "error": "Unknown player -- call search_players first."}
            return {
                "ok": True,
                "data": {
                    "players": [p1, p2],
                    "batting": [pa.batting_summary(deliveries, p1), pa.batting_summary(deliveries, p2)],
                    "bowling": [pa.bowling_summary(deliveries, p1), pa.bowling_summary(deliveries, p2)],
                },
            }

        if name == "head_to_head":
            b = _resolve_player(args.get("batter", ""), players)
            bo = _resolve_player(args.get("bowler", ""), players)
            if not b or not bo:
                return {"ok": False, "error": "Unknown player -- call search_players first."}
            forward = pa.batter_vs_bowler(deliveries, b, bo)
            reverse = pa.batter_vs_bowler(deliveries, bo, b)
            matchup = forward if forward["batting"]["balls"] >= reverse["batting"]["balls"] else reverse
            if matchup["batting"]["balls"] == 0:
                return {"ok": False, "error": f"{b} and {bo} have no recorded deliveries against each other."}
            return {"ok": True, "data": matchup}

        if name == "bowler_type_matchup":
            player = _resolve_player(args.get("player", ""), players)
            if not player:
                return {"ok": False, "error": "Unknown player -- call search_players first."}
            breakdown = pa.batting_vs_bowler_category(deliveries, player, bowler_styles.BOWLER_STYLES)
            if breakdown.empty:
                return {"ok": False, "error": "No categorized bowling-style data for this player's opponents."}
            coverage = pa.bowler_category_coverage(deliveries, player, bowler_styles.BOWLER_STYLES)
            return {"ok": True, "data": breakdown.to_dict(orient="records"), "coverage_pct": coverage}

        if name == "similar_players":
            player = _resolve_player(args.get("player", ""), players)
            if not player:
                return {"ok": False, "error": "Unknown player -- call search_players first."}
            similarity = prediction.find_similar_batters(deliveries, player, n=int(args.get("n") or 5))
            if similarity is None:
                return {"ok": False, "error": f"{player} doesn't meet the qualification threshold for similarity comparison."}
            return {"ok": True, "data": similarity["similar_players"], "qualified_pool": similarity["qualified_pool"]}

        if name == "project_form":
            player = _resolve_player(args.get("player", ""), players)
            if not player:
                return {"ok": False, "error": "Unknown player -- call search_players first."}
            projection = prediction.project_next_innings_runs(deliveries, matches, player)
            if projection is None:
                return {"ok": False, "error": f"Not enough innings history for {player} to project form."}
            return {"ok": True, "data": projection}

        if name == "team_record":
            team = _resolve_team(args.get("team", ""), teams)
            if not team:
                return {"ok": False, "error": "Unknown team."}
            return {"ok": True, "data": ta.team_record(matches, team)}

        if name == "compare_teams":
            t1 = _resolve_team(args.get("team1", ""), teams)
            t2 = _resolve_team(args.get("team2", ""), teams)
            if not t1 or not t2:
                return {"ok": False, "error": "Unknown team."}
            return {"ok": True, "data": {"team1": ta.team_record(matches, t1), "team2": ta.team_record(matches, t2)}}

        if name == "win_probability":
            t1 = _resolve_team(args.get("team1", ""), teams)
            t2 = _resolve_team(args.get("team2", ""), teams)
            if not t1 or not t2:
                return {"ok": False, "error": "Unknown team."}
            toss = _resolve_team(args.get("toss_winner", ""), teams) if args.get("toss_winner") else None
            if win_model and win_model.get("trained"):
                pred_result = prediction.predict_match_win_probability(win_model["weights"], matches, t1, t2, toss)
                if pred_result:
                    return {"ok": True, "data": pred_result, "model_test_accuracy": win_model.get("test_accuracy")}
            return {
                "ok": True,
                "data": {"team1": ta.team_record(matches, t1), "team2": ta.team_record(matches, t2)},
                "note": "No trained win-probability model available in this view; showing historical record instead.",
            }

        if name == "leaderboard":
            return _llm_leaderboard(args, matches, deliveries)

        if name == "venue_rankings":
            return {"ok": True, "data": rankings.venue_rankings(matches, deliveries)[: int(args.get("n") or 5)]}

        if name == "team_rankings":
            return {"ok": True, "data": rankings.team_win_rankings(matches)[: int(args.get("n") or 5)]}

        if name == "chase_defend_rankings":
            mode = args.get("mode")
            if mode not in ("chase", "defend"):
                return {"ok": False, "error": "mode must be 'chase' or 'defend'."}
            return {"ok": True, "data": rankings.team_chase_defend_rankings(matches, mode=mode)[: int(args.get("n") or 5)]}

        return {"ok": False, "error": f"Unknown tool '{name}'."}
    except Exception as exc:  # noqa: BLE001 -- surfaced to the model as a tool error, not raised
        return {"ok": False, "error": f"Tool execution failed: {exc}"}


def _llm_answer(
    query: str,
    *,
    matches: pd.DataFrame,
    deliveries: pd.DataFrame,
    players: list[str],
    teams: list[str],
    win_model: dict[str, Any] | None,
    context: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Grounded LLM-backed answer: Claude calls read-only tools that wrap
    this codebase's real analytics functions (see `_dispatch_llm_tool`)
    and can only cite numbers those functions actually returned -- it
    composes the final sentence but never invents a statistic.

    Returns None -- falling back to the deterministic router -- if no
    provider is configured, the `anthropic` package isn't installed, or
    the call fails for any reason, so a transient API error never breaks
    the page.
    """
    if not _llm_configured():
        return None
    try:
        import anthropic
    except ImportError:
        return None

    ctx = {"matches": matches, "deliveries": deliveries, "players": players, "teams": teams, "win_model": win_model}
    tools = _llm_tool_definitions(teams)
    history = list((context or {}).get("llm_history") or [])[-_LLM_HISTORY_MESSAGES:]
    messages = history + [{"role": "user", "content": query}]

    client = anthropic.Anthropic()
    final_response = None
    last_list_data: list[dict] | None = None

    try:
        for _ in range(_LLM_MAX_TOOL_ROUNDS):
            response = client.messages.create(
                model=LLM_MODEL,
                max_tokens=2048,
                system=_LLM_SYSTEM_PROMPT,
                tools=tools,
                output_config={"effort": "low"},
                messages=messages,
            )
            messages.append({"role": "assistant", "content": response.content})
            if response.stop_reason != "tool_use":
                final_response = response
                break

            tool_results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                result = _dispatch_llm_tool(block.name, block.input, ctx)
                payload = result.get("data")
                if isinstance(payload, list) and payload and isinstance(payload[0], dict):
                    last_list_data = payload
                tool_results.append(
                    {"type": "tool_result", "tool_use_id": block.id, "content": json.dumps(result, default=str)[:8000]}
                )
            messages.append({"role": "user", "content": tool_results})
        else:
            return None
    except Exception:
        return None

    if final_response is None:
        return None
    answer_text = "".join(b.text for b in final_response.content if b.type == "text").strip()
    if not answer_text:
        return None

    updated_context = dict(context) if context else {}
    updated_context["llm_history"] = messages[-_LLM_HISTORY_MESSAGES:]

    return {
        "matched": True,
        "query_type": "llm_answer",
        "answer": answer_text,
        "data": last_list_data,
        "source": "llm",
        "context": updated_context,
    }


YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")
TOP_N_RE = re.compile(r"\btop\s+(\d+)\b")
STAT_KEYWORDS = (
    "average", "strike rate", "wicket", "economy", "scorer", " runs",
    "century", "centuries", "hundred", "hundreds", "fifty", "fifties",
    "six", "sixes", "maximums", "four", "fours", "highest score",
    "bowling figures", "best figures", "batsman", "batter", "bowler",
)

# Longest phrase first within each phase so "death overs" matches before
# a hypothetical shorter alias would.
PHASE_KEYWORDS: dict[str, str] = {
    "powerplay": "Powerplay",
    "power play": "Powerplay",
    "death overs": "Death Overs",
    "death over": "Death Overs",
    "at the death": "Death Overs",
    "middle overs": "Middle Overs",
    "middle over": "Middle Overs",
}

SIMILARITY_KEYWORDS = (
    "similar to", "players like", "batsman like", "batter like", "comparable to",
    "similar players", "plays like", "player like",
)

BOWLER_TYPE_KEYWORDS = (
    "bowler type", "bowling type", "against spin", "against pace", "against left-arm",
    "against right-arm", "left-arm", "right-arm", "off spin", "off-spin", "leg spin",
    "leg-spin", "struggle against", "struggles against", "spin or pace", "pace or spin",
    "vs spin", "vs pace", "vs spinners", "vs pacers", "against spinners", "against pacers",
    "spin bowlers", "pace bowlers", "fast bowlers", "fast bowling", "seam bowlers",
)

# Common English words that happen to collide with a player's surname in this
# dataset ("SB More", "TM Head", "JE Root", ...) -- excluded from the bare-
# surname fallback below so an ordinary sentence ("who has more wickets")
# never gets silently misread as naming that player. Every other surname in
# the dataset is either unique or resolved by career-activity margin (see
# _resolve_surname_candidates), so this list only needs to cover the false-
# positive risk, not the whole roster.
_SURNAME_FALLBACK_BLOCKLIST = frozenset({"deep", "head", "hope", "more", "paul", "root", "salt", "wood"})

FOLLOW_UP_PATTERNS = (
    "what about", "how about", "and his", "and her", "and their", "what's his",
    "what's her", "whats his", "whats her", "and what about",
)

# Common abbreviations and historical/pre-rename names for IPL franchises,
# curated the same way as player_aliases.py -- every target is re-verified
# against the current `teams` pool at lookup time (see _find_teams), so a
# stale alias can never fabricate a match to a team that isn't actually in
# this (possibly season-scoped) view.
TEAM_ALIASES: dict[str, str] = {
    "csk": "Chennai Super Kings",
    "mi": "Mumbai Indians",
    "rcb": "Royal Challengers Bengaluru",
    "royal challengers bangalore": "Royal Challengers Bengaluru",
    "kkr": "Kolkata Knight Riders",
    "srh": "Sunrisers Hyderabad",
    "dc": "Delhi Capitals",
    "delhi daredevils": "Delhi Capitals",
    "pbks": "Punjab Kings",
    "kxip": "Punjab Kings",
    "kings xi punjab": "Punjab Kings",
    "rr": "Rajasthan Royals",
    "gt": "Gujarat Titans",
    "lsg": "Lucknow Super Giants",
    "gl": "Gujarat Lions",
    "rps": "Rising Pune Supergiant",
    "pwi": "Pune Warriors",
    "ktk": "Kochi Tuskers Kerala",
}

EXAMPLE_QUERIES = [
    "head to head between Bumrah and Kohli",
    "best batsman at Chinnaswamy Stadium",
    "how does Kohli perform against spin",
    "who is the best death-over batsman",
    "which team is strongest while chasing",
    "compare Kohli and Dhoni",
    "who has scored the most centuries",
    "win probability MI vs CSK",
    "recent form of Kohli",
    "players similar to Kohli",
    "who has hit the most sixes",
    "csk record",
]


def _find_entities(query_lower: str, names: list[str]) -> list[str]:
    """Longest-name-first, word-boundary match (so a full team name is
    matched whole rather than colliding with a shorter name it contains),
    then re-ordered by where each match actually appears in the query --
    so "compare Alice and Yusuf" reliably returns ["Alice", "Yusuf"], not
    an order determined by set iteration.

    Word boundaries matter here specifically because this dataset's player
    names are scorecard-abbreviated ("V Kohli", "T Kohli"). A plain
    substring check would match "T Kohli" inside a query naming "Virat
    Kohli" in full -- "virat kohli" contains "t kohli" as a substring
    spanning the word boundary ("vira[t kohli]") -- silently resolving to
    the wrong, unrelated player. Anchoring each needle to \\b...\\b rejects
    that spurious mid-word match.
    """
    remaining = query_lower
    positions: dict[str, int] = {}
    for name in sorted(set(names), key=len, reverse=True):
        needle = name.lower()
        if not needle:
            continue
        pattern = r"\b" + re.escape(needle) + r"\b"
        match = re.search(pattern, remaining)
        if match:
            positions[name] = match.start()
            remaining = re.sub(pattern, lambda m: " " * len(m.group()), remaining)
    return [name for name, _ in sorted(positions.items(), key=lambda item: item[1])]


def _surname_index(players: list[str]) -> dict[str, list[str]]:
    """Map each player's last name-token (lowercased) to every canonical
    name in the current pool sharing it. Built fresh per call -- `players`
    is a plain list of ~800 entries, so this is cheap, and building it
    fresh avoids any staleness across season/team-scoped pools.
    """
    index: dict[str, list[str]] = {}
    for p in players:
        surname = p.split()[-1].lower()
        index.setdefault(surname, []).append(p)
    return index


def _resolve_surname_candidates(candidates: list[str], deliveries: pd.DataFrame) -> str | None:
    """Resolve several same-surname players (e.g. "Kohli" matches both
    'T Kohli' and 'V Kohli') to whichever has overwhelmingly more career
    activity (balls faced + balls bowled) in this dataset -- almost
    always who a casual query means, and unlike a full-name alias this
    never claims to know a person's given name, only that one bearer of
    the surname dominates this dataset's real ball-by-ball record.
    Refuses to guess (returns None) unless the leading candidate has at
    least 3x the next closest one's activity -- a real margin, not a
    coin flip -- so a genuinely ambiguous surname is never fabricated
    into a specific player.
    """
    if len(candidates) == 1:
        return candidates[0]
    batted = deliveries.loc[deliveries["batter"].isin(candidates), "batter"].value_counts()
    bowled = deliveries.loc[deliveries["bowler"].isin(candidates), "bowler"].value_counts()
    activity = batted.add(bowled, fill_value=0).sort_values(ascending=False)
    if activity.empty:
        return None
    if len(activity) == 1 or activity.iloc[0] >= activity.iloc[1] * 3:
        return str(activity.index[0])
    return None


def _find_teams(query_lower: str, teams: list[str]) -> list[str]:
    """Find team mentions: exact full names first (see _find_entities),
    then common abbreviations and historical/pre-rename names
    (TEAM_ALIASES) -- e.g. "CSK" -> "Chennai Super Kings" -- since that's
    how most people actually refer to IPL franchises. An alias only ever
    resolves to a team actually present in the current `teams` pool.
    """
    direct = _find_entities(query_lower, teams)
    positions = {name: query_lower.find(name.lower()) for name in direct}

    team_set = set(teams)
    for alias, canonical in TEAM_ALIASES.items():
        if canonical in positions or canonical not in team_set:
            continue
        match = re.search(r"\b" + re.escape(alias) + r"\b", query_lower)
        if match:
            positions[canonical] = match.start()

    return [name for name, _ in sorted(positions.items(), key=lambda item: item[1])]


def _find_players(query_lower: str, players: list[str], deliveries: pd.DataFrame | None = None) -> list[str]:
    """Find player mentions: exact scorecard names first (see
    _find_entities), known full-name aliases (see
    player_aliases.PLAYER_ALIASES) for common full names this dataset's
    abbreviated scorecard format doesn't otherwise recognize (e.g.
    "Virat Kohli" -> "V Kohli"), then -- when `deliveries` is supplied --
    a bare-surname fallback ("Kohli", "Dhoni", "Bumrah") resolved via
    _resolve_surname_candidates, since that is how most people actually
    refer to star players in a casual question. An alias or surname is
    only ever resolved to a canonical name that is actually present in
    the current `players` pool -- one pointing at a player who isn't in
    this (possibly season/team-scoped) pool is silently skipped rather
    than fabricating a match. Positions are tracked so multi-player
    queries ("compare Virat Kohli and MS Dhoni") return players in the
    order they were mentioned, exactly like _find_entities.
    """
    direct = _find_entities(query_lower, players)
    positions = {name: query_lower.find(name.lower()) for name in direct}

    player_set = set(players)
    for alias, canonical in player_aliases.PLAYER_ALIASES.items():
        if canonical in positions or canonical not in player_set:
            continue
        match = re.search(r"\b" + re.escape(alias) + r"\b", query_lower)
        if match:
            positions[canonical] = match.start()

    if deliveries is not None:
        surnames = _surname_index(players)
        for token_match in re.finditer(r"[a-z]{4,}", query_lower):
            token = token_match.group()
            # Try the token as-is, then with a bare trailing "s" stripped --
            # covers the common no-apostrophe possessive ("kohlis economy",
            # "dhonis average") that an apostrophe'd "kohli's" wouldn't need
            # (the apostrophe already breaks it into its own token).
            for candidate_token in (token, token[:-1] if token.endswith("s") and len(token) > 4 else None):
                if not candidate_token or candidate_token in _SURNAME_FALLBACK_BLOCKLIST:
                    continue
                candidates = surnames.get(candidate_token)
                if not candidates:
                    continue
                resolved = _resolve_surname_candidates(candidates, deliveries)
                if resolved and resolved not in positions:
                    positions[resolved] = token_match.start()
                break

    return [name for name, _ in sorted(positions.items(), key=lambda item: item[1])]


def _normalize_venue(name: str) -> str:
    """Strip the city suffix and periods from a venue string for matching
    purposes ("M. Chinnaswamy Stadium, Bengaluru" -> "m chinnaswamy stadium").
    """
    base = name.split(",")[0].replace(".", "")
    return re.sub(r"\s+", " ", base).strip().lower()


def _venue_groups(venues: list[str]) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = {}
    for v in venues:
        groups.setdefault(_normalize_venue(v), []).append(v)
    return groups


_VENUE_STOPWORDS = {
    "stadium", "cricket", "ground", "international", "association", "the",
    "of", "sports", "complex", "and", "dr",
}


def _venue_core_tokens(norm_name: str) -> set[str]:
    """The distinctive words in a venue name (drops generic words like
    "Stadium"/"Cricket"/"International" and short tokens like "M"), so a
    user can say "Chinnaswamy Stadium" or just "Chinnaswamy" and match
    "M Chinnaswamy Stadium" without typing the exact full name.
    """
    return {t for t in norm_name.split() if t not in _VENUE_STOPWORDS and len(t) > 2}


def _find_venue(query_lower: str, venues: list[str]) -> tuple[str, list[str]] | None:
    """Match a venue mention by its distinctive words, so a user can say
    "Chinnaswamy Stadium" or bare "Chinnaswamy" and still match the full
    canonical name "M Chinnaswamy Stadium, Bengaluru" without typing it out.

    The dataset used to carry several raw spelling variants per physical
    ground (city suffixes added inconsistently, punctuation drift, and a
    few genuine venue renames -- see VENUE_NAME_REPLACEMENTS in
    src/data_cleaning.py). That's now resolved once, upstream, during
    cleaning, so `venues` here already has exactly one canonical string
    per ground; _venue_groups below is effectively a no-op grouping today,
    kept only because collapsing by distinctive tokens is still what
    enables the partial-name matching this function exists for.

    A venue matches if all of its distinctive (non-generic) words appear
    as whole words anywhere in the query. Returns (display_name, [raw
    variants]) for whichever qualifying venue has the most distinctive
    words matched (most specific), or None.
    """
    groups = _venue_groups(venues)
    query_tokens = set(re.findall(r"[a-z0-9]+", query_lower))
    best: tuple[str, list[str]] | None = None
    best_score = 0
    for norm_name, variants in groups.items():
        core = _venue_core_tokens(norm_name)
        if core and core.issubset(query_tokens) and len(core) > best_score:
            best_score = len(core)
            best = (min(variants, key=len), variants)
    return best


def _phase(query_lower: str) -> str | None:
    for phrase in sorted(PHASE_KEYWORDS, key=len, reverse=True):
        if phrase in query_lower:
            return PHASE_KEYWORDS[phrase]
    return None


def _year(query: str) -> int | None:
    m = YEAR_RE.search(query)
    return int(m.group()) if m else None


def _top_n(query: str, default: int = 5) -> int:
    m = TOP_N_RE.search(query.lower())
    return int(m.group(1)) if m else default


def _result(query_type: str, answer: str, data: Any = None, matched: bool = True, context: dict | None = None) -> dict[str, Any]:
    return {
        "matched": matched,
        "query_type": query_type,
        "answer": answer,
        "data": data,
        "source": "pattern-router" if matched else None,
        "context": context or {},
    }


def _scope(
    deliveries: pd.DataFrame,
    matches: pd.DataFrame,
    year: int | None,
    team: str | None,
    side: str,
    venue_variants: list[str] | None = None,
    phase: str | None = None,
    against: bool = False,
) -> tuple[pd.DataFrame, int]:
    """Narrow deliveries to any combination of season/team/venue/phase, and
    return a qualification threshold appropriate to that narrower scope
    (the whole-tournament default min_balls would silently zero out a
    narrowly-scoped view). `venue_variants` is a list because the same
    ground can appear under several inconsistent spellings in this
    dataset (see _find_venue) -- all of them must be included or matches
    played there under a different spelling would be silently dropped.

    `against` flips which side of the delivery `team` is matched against:
    by default `team` scopes to deliveries where `team` is the side doing
    the batting (for a batting stat) or bowling (for a bowling stat) --
    i.e. a stat *for* that team. "against" flips it to the opposing side
    of the ball -- runs scored *against* a team's bowling, or wickets
    taken *against* a team's batting -- which is what "most runs against
    Mumbai Indians" actually asks for (without this, it silently answered
    "most runs for Mumbai Indians" instead, the exact opposite question).
    """
    d, m = deliveries, matches
    scoped = False
    if year is not None and "season" in m.columns:
        m = m[m["season"] == year]
        d = d[d["match_id"].isin(m["match_id"])]
        scoped = True
    if venue_variants and "venue" in m.columns:
        m = m[m["venue"].isin(venue_variants)]
        d = d[d["match_id"].isin(m["match_id"])]
        scoped = True
    if team is not None:
        own_col = "batting_team" if side == "bat" else "bowling_team"
        opponent_col = "bowling_team" if side == "bat" else "batting_team"
        col = opponent_col if against else own_col
        d = d[d[col] == team]
        scoped = True
    if phase is not None and "phase" in d.columns:
        d = d[d["phase"] == phase]
        scoped = True
    min_balls = 30 if scoped else (200 if side == "bat" else 120)
    return d, min_balls


def _leaderboard_sentence(
    data: list[dict], name_key: str, value_key: str, label: str,
    year: int | None = None, team: str | None = None, venue: str | None = None, phase: str | None = None,
    against: bool = False,
) -> str:
    if not data:
        return f"No qualified data found for {label} under the current scope."
    top = data[0]
    scope = ""
    if team:
        scope += f" against {team}" if against else f" for {team}"
    if venue:
        scope += f" at {venue}"
    if phase:
        scope += f" in the {phase.lower()}"
    if year:
        scope += f" in {year}"
    value = top[value_key]
    value_str = f"{value:.2f}" if isinstance(value, float) else str(value)
    return f"{top[name_key]} leads {label}{scope} with {value_str}, from {len(data)} qualified entries shown."


def _apply_context(ql: str, context: dict[str, Any] | None) -> str:
    """If the query has no entity of its own and looks like a follow-up
    ("what about strike rate?"), splice the previously-discussed player/
    team into the query text so the rest of the pipeline resolves it
    exactly as if the user had named it explicitly.
    """
    if not context:
        return ql
    looks_like_followup = len(ql.split()) <= 6 or any(p in ql for p in FOLLOW_UP_PATTERNS)
    if not looks_like_followup:
        return ql
    last_player = context.get("last_player")
    last_team = context.get("last_team")
    extra = " ".join(x for x in (last_player, last_team) if x).lower()
    return f"{ql} {extra}".strip() if extra else ql


def answer_query(
    query: str,
    *,
    matches: pd.DataFrame,
    deliveries: pd.DataFrame,
    players: list[str] | None = None,
    teams: list[str] | None = None,
    venues: list[str] | None = None,
    win_model: dict[str, Any] | None = None,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Route a free-text cricket question to a real analytics function.

    Returns {"matched", "query_type", "answer", "data", "source", "context"}.
    `context` in the return value is the updated conversational state --
    pass it back in as `context=` on the next call to support follow-ups.
    """
    if not query or not query.strip():
        return _result("empty", "Ask a question about players, teams, or matches.", matched=False, context=context)

    q = query.strip()
    players = players if players is not None else pa.list_players(deliveries)
    teams = teams if teams is not None else sorted(set(matches["team1"].dropna()) | set(matches["team2"].dropna()))
    venues = venues if venues is not None else sorted(matches["venue"].dropna().unique()) if "venue" in matches.columns else []

    if _llm_configured():
        llm_result = _llm_answer(
            q, matches=matches, deliveries=deliveries, players=players, teams=teams,
            win_model=win_model, context=context,
        )
        if llm_result is not None:
            return llm_result

    ql_raw = q.lower()
    ql = _apply_context(ql_raw, context)

    found_players = _find_players(ql, players, deliveries)
    found_teams = _find_teams(ql, teams)
    venue_match = _find_venue(ql, venues)
    year = _year(q)
    phase = _phase(ql)
    n = _top_n(q)
    is_compare = bool(re.search(r"\bvs\b|\bversus\b|\bcompare\b", ql))
    is_h2h = any(k in ql for k in ("head to head", "head-to-head", "h2h"))

    def _remember(player: str | None = None, team: str | None = None) -> dict[str, Any]:
        updated = dict(context) if context else {}
        if player:
            updated["last_player"] = player
        if team:
            updated["last_team"] = team
        return updated

    # -- Head-to-head: one specific batter vs one specific bowler --
    if is_h2h and len(found_players) >= 2:
        p1, p2 = found_players[0], found_players[1]
        forward = pa.batter_vs_bowler(deliveries, p1, p2)
        reverse = pa.batter_vs_bowler(deliveries, p2, p1)
        matchup = forward if forward["batting"]["balls"] >= reverse["batting"]["balls"] else reverse
        if matchup["batting"]["balls"] == 0:
            answer = f"{p1} and {p2} have no recorded deliveries against each other in this dataset."
            return _result("head_to_head_none", answer, None, matched=False, context=_remember(p1))
        b, bo = matchup["batting"], matchup["bowling"]
        answer = (
            f"{matchup['batter']} vs {matchup['bowler']}: {b['runs']} runs off {b['balls']} balls "
            f"(SR {b['strike_rate']}, {b['dismissals']} dismissal(s){f', avg ' + str(b['average']) if b['average'] else ''}), "
            f"{b['fours']} fours, {b['sixes']} sixes, {b['dot_balls']} dot balls. "
            f"{matchup['bowler']}'s figures in this matchup: {bo['wickets']} wkt(s), economy {bo['economy']}."
        )
        return _result("head_to_head", answer, matchup, context=_remember(matchup["batter"]))

    # -- Similar players: unsupervised nearest-neighbor over career batting features --
    if found_players and any(k in ql for k in SIMILARITY_KEYWORDS):
        player = found_players[0]
        similarity = prediction.find_similar_batters(deliveries, player, n=n)
        if similarity is None:
            answer = f"{player} doesn't meet the qualification threshold for a similarity comparison in this view."
            return _result("similar_players", answer, None, matched=False, context=_remember(player))
        names = ", ".join(p["player"] for p in similarity["similar_players"])
        answer = (
            f"Batters with the most similar career profile to {player} (by average, strike rate, boundary %, "
            f"dot ball %, standardized against {similarity['qualified_pool']} qualified batters): {names}."
        )
        return _result("similar_players", answer, similarity["similar_players"], context=_remember(player))

    # -- Bowler-type matchup: how does one batter fare against a bowling category --
    if found_players and any(k in ql for k in BOWLER_TYPE_KEYWORDS):
        player = found_players[0]
        breakdown = pa.batting_vs_bowler_category(deliveries, player, bowler_styles.BOWLER_STYLES)
        coverage = pa.bowler_category_coverage(deliveries, player, bowler_styles.BOWLER_STYLES)
        if breakdown.empty:
            answer = f"No categorized bowling-style data available for {player}'s opponents in this view."
            return _result("bowler_type_matchup", answer, None, matched=False, context=_remember(player))
        worst = breakdown.dropna(subset=["average"]).nsmallest(1, "average")
        best = breakdown.dropna(subset=["average"]).nlargest(1, "average")
        worst_txt = f"struggles most against {worst.iloc[0]['category']} (avg {worst.iloc[0]['average']})" if not worst.empty else ""
        best_txt = f"is strongest against {best.iloc[0]['category']} (avg {best.iloc[0]['average']})" if not best.empty else ""
        joiner = "; " if worst_txt and best_txt else ""
        coverage_txt = f" Based on {coverage}% of {player}'s balls faced (bowlers with a known style)." if coverage else ""
        answer = f"{player} {best_txt}{joiner}{worst_txt}.{coverage_txt}"
        return _result("bowler_type_matchup", answer, breakdown.to_dict(orient="records"), context=_remember(player))

    if is_compare and len(found_players) >= 2:
        p1, p2 = found_players[0], found_players[1]
        b1, b2 = pa.batting_summary(deliveries, p1), pa.batting_summary(deliveries, p2)
        bo1, bo2 = pa.bowling_summary(deliveries, p1), pa.bowling_summary(deliveries, p2)
        answer = (
            f"{p1}: {b1['runs']} runs (avg {b1['average']}, SR {b1['strike_rate']}), "
            f"{bo1['wickets']} wickets (econ {bo1['economy']}). "
            f"{p2}: {b2['runs']} runs (avg {b2['average']}, SR {b2['strike_rate']}), "
            f"{bo2['wickets']} wickets (econ {bo2['economy']})."
        )
        return _result(
            "compare_players", answer, {"players": [p1, p2], "batting": [b1, b2], "bowling": [bo1, bo2]},
            context=_remember(p1),
        )

    if len(found_teams) >= 2 and (is_compare or any(k in ql for k in ("win", "predict", "chance", "probability"))):
        t1, t2 = found_teams[0], found_teams[1]
        if any(k in ql for k in ("win", "predict", "chance", "probability")):
            if win_model and win_model.get("trained"):
                pred_result = prediction.predict_match_win_probability(win_model["weights"], matches, t1, t2)
                if pred_result:
                    answer = (
                        f"Model estimate: {t1} {pred_result['team1_win_probability']:.0%} vs "
                        f"{t2} {pred_result['team2_win_probability']:.0%} win probability "
                        f"(historical win rates {pred_result['team1_historical_win_rate']:.0%} / "
                        f"{pred_result['team2_historical_win_rate']:.0%}). Model-generated estimate "
                        f"(test accuracy {win_model.get('test_accuracy', 'n/a')}) -- not a certainty."
                    )
                    return _result("win_probability", answer, pred_result, context=_remember(team=t1))
            r1, r2 = ta.team_record(matches, t1), ta.team_record(matches, t2)
            answer = (
                f"No trained win-probability model available for this view. Historical record -- "
                f"{t1}: {r1['win_pct']}% win rate ({r1['matches']} matches). "
                f"{t2}: {r2['win_pct']}% win rate ({r2['matches']} matches)."
            )
            return _result("win_probability_fallback", answer, {"team1": r1, "team2": r2}, context=_remember(team=t1))
        r1, r2 = ta.team_record(matches, t1), ta.team_record(matches, t2)
        answer = (
            f"{t1}: {r1['matches']} matches, {r1['win_pct']}% win rate. "
            f"{t2}: {r2['matches']} matches, {r2['win_pct']}% win rate."
        )
        return _result("compare_teams", answer, {"team1": r1, "team2": r2}, context=_remember(team=t1))

    if found_players and any(k in ql for k in ("form", "recent", "trend", "next innings")):
        player = found_players[0]
        projection = prediction.project_next_innings_runs(deliveries, matches, player)
        if projection:
            answer = (
                f"{player}'s last {projection['innings_used']} innings: {projection['recent_innings']}. "
                f"Projected next-innings runs: {projection['projected_runs']} "
                f"(career average {projection['career_average_runs']}). Model-generated projection, "
                f"not a guarantee."
            )
            return _result("form_projection", answer, projection, context=_remember(player))
        return _result(
            "form_projection", f"Not enough innings history for {player} to project form yet.",
            matched=False, context=_remember(player),
        )

    # -- Single-stat follow-up for one named player ("what about strike
    # rate?") -- answers with just that stat instead of the full profile,
    # since a follow-up asking for one number shouldn't get a data dump.
    if len(found_players) == 1:
        player = found_players[0]
        profile = pa.player_profile(deliveries, player)
        b, bo = profile["batting"], profile["bowling"]
        stat_answer = None
        if "strike rate" in ql:
            stat_answer = f"{player}'s strike rate: {b['strike_rate']}."
        elif "average" in ql and "bowl" not in ql:
            stat_answer = f"{player}'s batting average: {b['average']}."
        elif "economy" in ql:
            stat_answer = f"{player}'s economy: {bo['economy']}."
        elif "wicket" in ql:
            stat_answer = f"{player} has taken {bo['wickets']} wickets (avg {bo['bowling_average']}, econ {bo['economy']})."
        elif "dot ball" in ql:
            stat_answer = f"{player}'s dot ball %: {b['dot_ball_pct']} (batting), {bo['dot_ball_pct']} (bowling)."
        if stat_answer:
            return _result("player_stat", stat_answer, profile, context=_remember(player))

    if found_players:
        player = found_players[0]
        profile = pa.player_profile(deliveries, player)
        b, bo = profile["batting"], profile["bowling"]
        answer = (
            f"{player} ({profile['role']}, {profile['primary_team'] or 'team unknown'}): "
            f"{b['runs']} runs in {b['matches']} matches (avg {b['average']}, SR {b['strike_rate']}); "
            f"{bo['wickets']} wickets (econ {bo['economy']})."
        )
        return _result("player_profile", answer, profile, context=_remember(player))

    has_stat_keyword = any(k in f" {ql} " for k in STAT_KEYWORDS)

    def _leader_context(data: list[dict], key: str, is_team: bool = False) -> dict[str, Any]:
        if not data:
            return _remember()
        return _remember(team=data[0][key]) if is_team else _remember(player=data[0][key])

    # -- Chase/defend team strength (no specific team named) --
    if any(k in ql for k in ("strongest while chasing", "best chasing team", "strongest chasing", "best team chasing")):
        data = rankings.team_chase_defend_rankings(matches, mode="chase")[:n]
        return _result(
            "chase_strength_rankings", _leaderboard_sentence(data, "team", "chase_win_pct", "chase win rate"), data,
            context=_leader_context(data, "team", is_team=True),
        )

    if any(k in ql for k in ("strongest while defending", "best defending team", "strongest defending", "best team defending")):
        data = rankings.team_chase_defend_rankings(matches, mode="defend")[:n]
        return _result(
            "defend_strength_rankings", _leaderboard_sentence(data, "team", "defend_win_pct", "defend win rate"), data,
            context=_leader_context(data, "team", is_team=True),
        )

    if found_teams and not has_stat_keyword and not any(k in ql for k in ("rank", "standing", "best team")):
        team = found_teams[0]
        record = ta.team_record(matches, team)
        answer = (
            f"{team}: {record['matches']} matches, {record['wins']} wins, {record['losses']} losses, "
            f"{record['win_pct']}% win rate."
        )
        return _result("team_record", answer, record, context=_remember(team=team))

    scope_team = found_teams[0] if found_teams else None
    scope_venue = venue_match[0] if venue_match else None
    scope_venue_variants = venue_match[1] if venue_match else None
    # "most runs against Mumbai Indians" must scope to whoever batted
    # against MI's bowling, not to MI's own batters -- see _scope()'s
    # docstring for why this flip matters. Only meaningful when a team
    # is actually in scope; a bare "against" elsewhere in the sentence
    # with no team mention is a no-op.
    is_against = scope_team is not None and "against" in ql

    if "best" in ql and ("batsman" in ql or "batter" in ql):
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bat", scope_venue_variants, phase, is_against)
        data = rankings.best_batting_averages(d, n=n, min_balls=min_balls)
        return _result(
            "best_batsman", _leaderboard_sentence(data, "player", "average", "batting average", year, scope_team, scope_venue, phase, is_against), data,
            context=_leader_context(data, "player"),
        )

    if "best" in ql and "bowler" in ql:
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bowl", scope_venue_variants, phase, is_against)
        data = rankings.top_wicket_takers(d, n=n, min_balls=min_balls)
        return _result(
            "best_bowler", _leaderboard_sentence(data, "player", "wickets", "wickets", year, scope_team, scope_venue, phase, is_against), data,
            context=_leader_context(data, "player"),
        )

    if "scorer" in ql or (" runs" in f" {ql}" and "wicket" not in ql):
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bat", scope_venue_variants, phase, is_against)
        data = rankings.top_run_scorers(d, n=n, min_balls=min_balls)
        return _result(
            "top_run_scorers", _leaderboard_sentence(data, "player", "runs", "runs", year, scope_team, scope_venue, phase, is_against), data,
            context=_leader_context(data, "player"),
        )

    if "average" in ql and "bowl" not in ql:
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bat", scope_venue_variants, phase, is_against)
        data = rankings.best_batting_averages(d, n=n, min_balls=min_balls)
        return _result(
            "best_batting_averages",
            _leaderboard_sentence(data, "player", "average", "batting average", year, scope_team, scope_venue, phase, is_against),
            data, context=_leader_context(data, "player"),
        )

    if "strike rate" in ql:
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bat", scope_venue_variants, phase, is_against)
        data = rankings.best_strike_rates(d, n=n, min_balls=min_balls)
        return _result(
            "best_strike_rates",
            _leaderboard_sentence(data, "player", "strike_rate", "strike rate", year, scope_team, scope_venue, phase, is_against), data,
            context=_leader_context(data, "player"),
        )

    if "economy" in ql:
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bowl", scope_venue_variants, phase, is_against)
        data = rankings.best_bowling_economy(d, n=n, min_balls=min_balls)
        return _result(
            "best_bowling_economy",
            _leaderboard_sentence(data, "player", "economy", "economy", year, scope_team, scope_venue, phase, is_against), data,
            context=_leader_context(data, "player"),
        )

    if "wicket" in ql:
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bowl", scope_venue_variants, phase, is_against)
        data = rankings.top_wicket_takers(d, n=n, min_balls=min_balls)
        return _result(
            "top_wicket_takers",
            _leaderboard_sentence(data, "player", "wickets", "wickets", year, scope_team, scope_venue, phase, is_against), data,
            context=_leader_context(data, "player"),
        )

    if any(k in ql for k in ("century", "centuries", "hundred", "hundreds")):
        d, _ = _scope(deliveries, matches, year, scope_team, "bat", scope_venue_variants, phase, is_against)
        data = rankings.most_centuries(d, n=n)
        return _result(
            "most_centuries", _leaderboard_sentence(data, "player", "hundreds", "centuries", year, scope_team, scope_venue, phase, is_against), data,
            context=_leader_context(data, "player"),
        )

    if any(k in ql for k in ("fifty", "fifties")):
        d, _ = _scope(deliveries, matches, year, scope_team, "bat", scope_venue_variants, phase, is_against)
        data = rankings.most_fifties(d, n=n)
        return _result(
            "most_fifties", _leaderboard_sentence(data, "player", "fifties", "fifties", year, scope_team, scope_venue, phase, is_against), data,
            context=_leader_context(data, "player"),
        )

    if re.search(r"highest\s+(individual\s+)?score", ql) or "career high" in ql:
        d, _ = _scope(deliveries, matches, year, scope_team, "bat", scope_venue_variants, phase, is_against)
        data = rankings.highest_individual_scores(d, n=n)
        return _result(
            "highest_individual_scores", _leaderboard_sentence(data, "player", "runs", "highest individual score", year, scope_team, scope_venue, phase, is_against), data,
            context=_leader_context(data, "player"),
        )

    if any(k in ql for k in ("six", "sixes", "maximums")):
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bat", scope_venue_variants, phase, is_against)
        data = rankings.most_sixes(d, n=n, min_balls=min_balls)
        return _result(
            "most_sixes", _leaderboard_sentence(data, "player", "sixes", "sixes", year, scope_team, scope_venue, phase, is_against), data,
            context=_leader_context(data, "player"),
        )

    if any(k in ql for k in ("four", "fours")):
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bat", scope_venue_variants, phase, is_against)
        data = rankings.most_fours(d, n=n, min_balls=min_balls)
        return _result(
            "most_fours", _leaderboard_sentence(data, "player", "fours", "fours", year, scope_team, scope_venue, phase, is_against), data,
            context=_leader_context(data, "player"),
        )

    if any(k in ql for k in ("bowling figures", "best figures")):
        d, _ = _scope(deliveries, matches, year, scope_team, "bowl", scope_venue_variants, phase, is_against)
        data = rankings.best_bowling_figures(d, n=n)
        return _result(
            "best_bowling_figures", _leaderboard_sentence(data, "player", "figures", "single-innings bowling figures", year, scope_team, scope_venue, phase, is_against), data,
            context=_leader_context(data, "player"),
        )

    if "venue" in ql or "ground" in ql:
        data = rankings.venue_rankings(matches, deliveries)[:n]
        return _result(
            "venue_rankings", _leaderboard_sentence(data, "venue", "average_score", "average innings score"), data
        )

    if "team" in ql or any(k in ql for k in ("rank", "standing", "best team", "points table")):
        data = rankings.team_win_rankings(matches)[:n]
        return _result(
            "team_rankings", _leaderboard_sentence(data, "team", "win_pct", "win rate"), data,
            context=_leader_context(data, "team", is_team=True),
        )

    return _result(
        "unrecognized",
        "I couldn't match that to a supported query. Try one of: " + "; ".join(EXAMPLE_QUERIES[:4]) + ".",
        {"examples": EXAMPLE_QUERIES},
        matched=False,
        context=context,
    )
