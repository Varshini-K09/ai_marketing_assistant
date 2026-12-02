# ai_recommendations/validator.py
"""Never trust LLM output. Check the shape, and check it did not smuggle in numbers the crawler did not produce."""
import json
import re

from ai_recommendations.prompt import MAX_ACTIONS

EFFORTS = {"low", "medium", "high"}
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


class InvalidLLMOutput(ValueError):
    pass


def _numbers(text: str) -> set[str]:
    return set(_NUMBER.findall(text))


def parse_and_validate(raw: str, findings: list[dict]) -> list[dict]:
    text = raw.strip()
    if text.startswith("```"):                              # models sometimes wrap JSON in a fence anyway
        text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise InvalidLLMOutput("not_json") from exc

    actions = data.get("actions") if isinstance(data, dict) else None
    if not isinstance(actions, list) or not 1 <= len(actions) <= MAX_ACTIONS:
        raise InvalidLLMOutput("bad_actions_list")

    by_id = {f["id"]: f for f in findings}
    clean = []
    for a in actions:
        if not isinstance(a, dict):
            raise InvalidLLMOutput("bad_action")
        fid, action, why, effort = a.get("finding_id"), a.get("action"), a.get("why"), a.get("effort")
        if fid not in by_id:
            raise InvalidLLMOutput("unknown_finding_id")
        if not (isinstance(action, str) and action.strip() and isinstance(why, str) and why.strip()):
            raise InvalidLLMOutput("empty_text")
        if effort not in EFFORTS:
            raise InvalidLLMOutput("bad_effort")
        # A number in the advice must already appear in that finding, otherwise the LLM made it up.
        allowed = _numbers(" ".join(str(by_id[fid][k]) for k in ("title", "detail", "fix")))
        if _numbers(f"{action} {why}") - allowed:
            raise InvalidLLMOutput("invented_number")
        clean.append({
            "finding_id": fid,
            "action": action.strip(),
            "why": why.strip(),
            "effort": effort,
            "severity": by_id[fid]["severity"],
            "examples": by_id[fid]["examples"],
        })
    return clean