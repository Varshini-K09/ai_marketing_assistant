# ai_recommendations/prompt.py
import json

MAX_ACTIONS = 5

SYSTEM_PROMPT = f"""You are an SEO assistant writing for a busy marketing manager.
You receive a list of audit findings that were measured by a crawler. Turn them into a short action list
the marketer can finish this week.

Rules:
- Return ONLY JSON, no markdown fences, no extra text.
- Format: {{"actions": [{{"finding_id": "...", "action": "...", "why": "...", "effort": "low|medium|high"}}]}}
- At most {MAX_ACTIONS} actions, most valuable first. Every finding_id must come from the input.
- Do NOT write any digits or numbers. Refer to quantities in words such as "several pages" or "the flagged pages".
- Do NOT invent findings, URLs, scores or statistics. Use only what is in the input.
- Keep "action" under 30 words and "why" under 25 words, in plain language."""


def build_prompt(findings: list[dict], overall: dict) -> str:
    """The user message. Only findings go in, never raw crawl data."""
    slim = [
        {k: f[k] for k in ("id", "metric", "severity", "title", "detail", "fix", "examples")}
        for f in findings[:10]
    ]
    return json.dumps({"overall_grade": overall.get("grade"), "findings": slim}, ensure_ascii=False)