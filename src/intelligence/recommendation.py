"""Architecture placeholder for future matchup/strategy recommendations.

Not implemented yet. When built, this should combine phase-split
analytics (batting_phase_split/bowling_phase_split in
player_analytics.py) across two players or teams to surface matchup
edges (e.g. "this bowler's death-overs economy is well below this
batter's death-overs strike rate"). Still deterministic and rule-based;
a future RAG/LLM layer could phrase the output as prose.
"""

from __future__ import annotations


def generate_matchup_recommendation(*args, **kwargs):
    """Not implemented. Reserved for a future phase-split matchup comparison."""
    raise NotImplementedError(
        "Matchup recommendations are not implemented yet. See the module "
        "docstring for the intended design (phase-split comparison)."
    )
