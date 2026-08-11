"""Architecture placeholder for future player scouting reports.

Not implemented yet. When built, this should compose
src.analytics.player_analytics.player_profile() with percentile ranks
against a qualified peer group (see rankings.py) to produce a structured
strengths/weaknesses report -- still deterministic, not an LLM call.
A future RAG/LLM layer could then turn that structured report into
prose; this module should keep producing the structured data either way.
"""

from __future__ import annotations


def generate_scouting_report(*args, **kwargs):
    """Not implemented. Reserved for a future percentile-based scouting report."""
    raise NotImplementedError(
        "Scouting reports are not implemented yet. See the module docstring "
        "for the intended design (player_profile() + peer percentiles)."
    )
