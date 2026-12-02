# ai_recommendations/fallback.py
"""Rule-based action list, used whenever the LLM is unavailable or returns something invalid."""
from ai_recommendations.prompt import MAX_ACTIONS

_EFFORT = {"high": "medium", "medium": "medium", "low": "low"}


def fallback_actions(findings: list[dict]) -> list[dict]:
    return [
        {
            "finding_id": f["id"],
            "action": f["fix"],
            "why": f["title"],
            "effort": _EFFORT[f["severity"]],
            "severity": f["severity"],
            "examples": f["examples"],
        }
        for f in findings[:MAX_ACTIONS]
    ]