"""Deterministic, pattern-based natural-language query router.

No LLM runs here. This module recognizes a fixed set of query
*patterns* -- leaderboards (optionally scoped by season/team/venue/
phase), player profiles, player-vs-player comparisons, batter-vs-
bowler head-to-head, batter-vs-bowler-type matchups, team records
(including chase/defend strength), win probability, and form
projection -- extracts the entities mentioned (player/team/venue
names, a year, a phase, a "top N" count), and calls the corresponding
real function in src/analytics or src/intelligence directly. Every
returned "answer" is a plain sentence built from a number this
codebase actually computed -- never a model-generated guess. A query
that doesn't match a recognized pattern returns an honest "not
understood" result with example queries it can answer, rather than a
fabricated best-effort response.

Conversational follow-ups: pass the `context` dict returned by a
previous call back in as `context=` on the next call, and a query with
no explicit player/team ("what about strike rate?") will resolve
against the last-mentioned player/team instead of falling through to
"unrecognized" -- see _apply_context().

Architecture seam for a future real LLM: if CPIS_LLM_PROVIDER is set in
the environment, answer_query() attempts `_llm_answer()` first (a
not-implemented stub below) and only falls back to the deterministic
router if that returns None. Without a provider configured -- the
default, since this project ships no LLM client or API key -- the
router never pretends an LLM is running; it just answers with the
pattern-based path directly.
"""

from __future__ import annotations

import os
import re
from typing import Any

import pandas as pd

from src.analytics import player_analytics as pa
from src.analytics import team_analytics as ta
from src.intelligence import bowler_styles, prediction, rankings

LLM_PROVIDER = os.environ.get("CPIS_LLM_PROVIDER", "").strip()


def _llm_configured() -> bool:
    return bool(LLM_PROVIDER)


def _llm_answer(query: str, context: dict[str, Any]) -> dict[str, Any] | None:
    """Placeholder seam for a real LLM-backed answer.

    Not implemented: this codebase does not ship an LLM client or API
    key. If CPIS_LLM_PROVIDER is ever set to a supported value, this is
    where a grounded request would be built -- e.g. tool-calling against
    rankings.py / prediction.py so the model can only cite numbers this
    codebase actually computed, never free-floating generation. Always
    returns None today, so answer_query() falls back to the
    deterministic router, which is always available.
    """
    return None


YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")
TOP_N_RE = re.compile(r"\btop\s+(\d+)\b")
STAT_KEYWORDS = ("average", "strike rate", "wicket", "economy", "scorer", " runs")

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

SIMILARITY_KEYWORDS = ("similar to", "players like", "batsman like", "batter like", "comparable to", "similar players")

BOWLER_TYPE_KEYWORDS = (
    "bowler type", "bowling type", "against spin", "against pace", "against left-arm",
    "against right-arm", "left-arm", "right-arm", "off spin", "off-spin", "leg spin",
    "leg-spin", "struggle against", "struggles against", "spin or pace", "pace or spin",
)

FOLLOW_UP_PATTERNS = (
    "what about", "how about", "and his", "and her", "and their", "what's his",
    "what's her", "whats his", "whats her", "and what about",
)

EXAMPLE_QUERIES = [
    "head to head between Bumrah and Kohli",
    "best batsman at Chinnaswamy Stadium",
    "how does V Kohli perform against spin",
    "who is the best death-over batsman",
    "which team is strongest while chasing",
    "compare V Kohli and MS Dhoni",
    "best batsman in 2024",
    "win probability Mumbai Indians vs Chennai Super Kings",
    "recent form of V Kohli",
    "players similar to V Kohli",
]


def _find_entities(query_lower: str, names: list[str]) -> list[str]:
    """Longest-name-first substring match (so a full team name is matched
    whole rather than colliding with a shorter name it contains), then
    re-ordered by where each match actually appears in the query -- so
    "compare Alice and Yusuf" reliably returns ["Alice", "Yusuf"], not an
    order determined by set iteration.
    """
    remaining = query_lower
    positions: dict[str, int] = {}
    for name in sorted(set(names), key=len, reverse=True):
        needle = name.lower()
        if needle and needle in remaining:
            positions[name] = query_lower.find(needle)
            remaining = remaining.replace(needle, " ")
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
    """Match a venue mention against every raw spelling variant of that
    venue. The underlying dataset has known inconsistent venue strings
    (the same ground appears under several slightly different spellings
    across seasons), so matching against only one exact string would
    silently miss matches played there under a different spelling.

    A venue matches if all of its distinctive (non-generic) words appear
    as whole words anywhere in the query -- so "Chinnaswamy Stadium" or
    bare "Chinnaswamy" both match "M Chinnaswamy Stadium" without the
    query needing the exact full name. Returns (display_name, [raw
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
) -> tuple[pd.DataFrame, int]:
    """Narrow deliveries to any combination of season/team/venue/phase, and
    return a qualification threshold appropriate to that narrower scope
    (the whole-tournament default min_balls would silently zero out a
    narrowly-scoped view). `venue_variants` is a list because the same
    ground can appear under several inconsistent spellings in this
    dataset (see _find_venue) -- all of them must be included or matches
    played there under a different spelling would be silently dropped.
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
        col = "batting_team" if side == "bat" else "bowling_team"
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
) -> str:
    if not data:
        return f"No qualified data found for {label} under the current scope."
    top = data[0]
    scope = ""
    if team:
        scope += f" for {team}"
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

    if _llm_configured():
        llm_result = _llm_answer(query, {"matches": matches, "deliveries": deliveries})
        if llm_result is not None:
            return llm_result

    q = query.strip()
    ql_raw = q.lower()
    ql = _apply_context(ql_raw, context)

    players = players if players is not None else pa.list_players(deliveries)
    teams = teams if teams is not None else sorted(set(matches["team1"].dropna()) | set(matches["team2"].dropna()))
    venues = venues if venues is not None else sorted(matches["venue"].dropna().unique()) if "venue" in matches.columns else []

    found_players = _find_entities(ql, players)
    found_teams = _find_entities(ql, teams)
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

    if "best" in ql and ("batsman" in ql or "batter" in ql):
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bat", scope_venue_variants, phase)
        data = rankings.best_batting_averages(d, n=n, min_balls=min_balls)
        return _result(
            "best_batsman", _leaderboard_sentence(data, "player", "average", "batting average", year, scope_team, scope_venue, phase), data,
            context=_leader_context(data, "player"),
        )

    if "best" in ql and "bowler" in ql:
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bowl", scope_venue_variants, phase)
        data = rankings.top_wicket_takers(d, n=n, min_balls=min_balls)
        return _result(
            "best_bowler", _leaderboard_sentence(data, "player", "wickets", "wickets", year, scope_team, scope_venue, phase), data,
            context=_leader_context(data, "player"),
        )

    if "scorer" in ql or (" runs" in f" {ql}" and "wicket" not in ql):
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bat", scope_venue_variants, phase)
        data = rankings.top_run_scorers(d, n=n, min_balls=min_balls)
        return _result(
            "top_run_scorers", _leaderboard_sentence(data, "player", "runs", "runs", year, scope_team, scope_venue, phase), data,
            context=_leader_context(data, "player"),
        )

    if "average" in ql and "bowl" not in ql:
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bat", scope_venue_variants, phase)
        data = rankings.best_batting_averages(d, n=n, min_balls=min_balls)
        return _result(
            "best_batting_averages",
            _leaderboard_sentence(data, "player", "average", "batting average", year, scope_team, scope_venue, phase),
            data, context=_leader_context(data, "player"),
        )

    if "strike rate" in ql:
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bat", scope_venue_variants, phase)
        data = rankings.best_strike_rates(d, n=n, min_balls=min_balls)
        return _result(
            "best_strike_rates",
            _leaderboard_sentence(data, "player", "strike_rate", "strike rate", year, scope_team, scope_venue, phase), data,
            context=_leader_context(data, "player"),
        )

    if "economy" in ql:
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bowl", scope_venue_variants, phase)
        data = rankings.best_bowling_economy(d, n=n, min_balls=min_balls)
        return _result(
            "best_bowling_economy",
            _leaderboard_sentence(data, "player", "economy", "economy", year, scope_team, scope_venue, phase), data,
            context=_leader_context(data, "player"),
        )

    if "wicket" in ql:
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bowl", scope_venue_variants, phase)
        data = rankings.top_wicket_takers(d, n=n, min_balls=min_balls)
        return _result(
            "top_wicket_takers",
            _leaderboard_sentence(data, "player", "wickets", "wickets", year, scope_team, scope_venue, phase), data,
            context=_leader_context(data, "player"),
        )

    if "venue" in ql:
        data = rankings.venue_rankings(matches, deliveries)[:n]
        return _result(
            "venue_rankings", _leaderboard_sentence(data, "venue", "average_score", "average innings score"), data
        )

    if "team" in ql or any(k in ql for k in ("rank", "standing", "best team")):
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
