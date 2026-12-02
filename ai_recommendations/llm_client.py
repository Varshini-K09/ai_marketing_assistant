# ai_recommendations/llm_client.py
"""Thin Gemini client over the REST API (no SDK needed). Raises LLMError on any failure."""
import os

import httpx

from ai_recommendations.prompt import SYSTEM_PROMPT

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_MODEL = "gemini-2.5-flash"      # override with GEMINI_MODEL in .env
TIMEOUT_SECONDS = 20


class LLMError(Exception):
    pass


async def ask_llm(user_prompt: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        raise LLMError("no_api_key")
    model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL)
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
    }
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            resp = await client.post(
                ENDPOINT.format(model=model), json=body, headers={"x-goog-api-key": api_key}
            )
        resp.raise_for_status()
        return resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
        raise LLMError(f"llm_call_failed: {type(exc).__name__}") from exc