# ai_recommendations/recommend.py
from ai_recommendations.fallback import fallback_actions
from ai_recommendations.llm_client import LLMError, ask_llm
from ai_recommendations.prompt import build_prompt
from ai_recommendations.validator import InvalidLLMOutput, parse_and_validate


async def get_recommendations(findings: list[dict], overall: dict) -> dict:
    """Always returns something usable. `source` tells the UI whether the LLM or the fallback wrote it."""
    if not findings:
        return {"source": "none", "note": "No issues found, nothing to fix.", "actions": []}
    try:
        raw = await ask_llm(build_prompt(findings, overall))
        return {"source": "llm", "actions": parse_and_validate(raw, findings)}
    except (LLMError, InvalidLLMOutput) as exc:
        return {"source": "fallback", "note": f"LLM not used ({exc}).", "actions": fallback_actions(findings)}