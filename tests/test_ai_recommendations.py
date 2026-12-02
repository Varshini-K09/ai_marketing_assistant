# tests/test_ai_recommendations.py
import asyncio
import json

import pytest

from ai_recommendations import recommend
from ai_recommendations.fallback import fallback_actions
from ai_recommendations.llm_client import LLMError
from ai_recommendations.validator import InvalidLLMOutput, parse_and_validate

FINDINGS = [{
    "id": "broken_links", "metric": "broken_links", "severity": "high", "priority": 12.0,
    "title": "3 internal link(s) are broken", "detail": "Example: /old (HTTP 404)",
    "fix": "Fix each link or redirect it.", "affected": 3, "total": 10, "examples": ["https://x.com/old"],
}]


def llm_json(**overrides):
    action = {"finding_id": "broken_links", "action": "Fix the broken links.", "why": "They hurt crawling.", "effort": "low"}
    action.update(overrides)
    return json.dumps({"actions": [action]})


def test_valid_llm_output_is_accepted():
    out = parse_and_validate(llm_json(), FINDINGS)
    assert out[0]["finding_id"] == "broken_links" and out[0]["severity"] == "high"


def test_json_wrapped_in_a_markdown_fence_is_accepted():
    assert parse_and_validate("```json\n" + llm_json() + "\n```", FINDINGS)


@pytest.mark.parametrize("raw", [
    "not json at all",
    json.dumps({"actions": []}),
    llm_json(finding_id="made_up"),
    llm_json(effort="huge"),
    llm_json(action="  "),
])
def test_bad_llm_output_is_rejected(raw):
    with pytest.raises(InvalidLLMOutput):
        parse_and_validate(raw, FINDINGS)


def test_number_the_crawler_never_produced_is_rejected():
    with pytest.raises(InvalidLLMOutput, match="invented_number"):
        parse_and_validate(llm_json(action="Fix the 47 broken links."), FINDINGS)


def test_number_that_the_finding_already_contains_is_allowed():
    assert parse_and_validate(llm_json(action="Fix the 3 broken links."), FINDINGS)


def test_fallback_builds_actions_from_findings():
    assert fallback_actions(FINDINGS)[0]["action"] == FINDINGS[0]["fix"]


def test_llm_failure_falls_back_to_rules(monkeypatch):
    async def boom(_prompt):
        raise LLMError("no_api_key")
    monkeypatch.setattr(recommend, "ask_llm", boom)
    r = asyncio.run(recommend.get_recommendations(FINDINGS, {"grade": "C"}))
    assert r["source"] == "fallback" and r["actions"]


def test_garbage_from_llm_falls_back_to_rules(monkeypatch):
    async def junk(_prompt):
        return "sorry, I cannot help"
    monkeypatch.setattr(recommend, "ask_llm", junk)
    assert asyncio.run(recommend.get_recommendations(FINDINGS, {"grade": "C"}))["source"] == "fallback"


def test_no_findings_means_no_llm_call(monkeypatch):
    async def must_not_run(_prompt):
        raise AssertionError("LLM should not be called")
    monkeypatch.setattr(recommend, "ask_llm", must_not_run)
    assert asyncio.run(recommend.get_recommendations([], {}))["actions"] == []