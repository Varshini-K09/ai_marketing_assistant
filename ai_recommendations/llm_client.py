# ai_recommendations/llm_client.py
"""Thin Gemini client over the REST API (no SDK needed). Raises LLMError on any failure."""
import logging
import os

import httpx

from ai_recommendations.prompt import SYSTEM_PROMPT

logger = logging.getLogger(__name__)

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

    # 1) Network-level problems (timeout, DNS, connection refused).
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            resp = await client.post(
                ENDPOINT.format(model=model), json=body, headers={"x-goog-api-key": api_key}
            )
    except httpx.HTTPError as exc:
        raise LLMError(f"llm_call_failed: {type(exc).__name__}") from exc

    # 2) HTTP errors: keep the status code and Google's message so the real cause is visible.
    #    The API key is sent in a header, so it never appears in this text.
    if resp.status_code >= 400:
        try:
            detail = resp.json()["error"]["message"]
        except (ValueError, KeyError, TypeError):
            detail = resp.text
        detail = detail[:200]
        logger.error("Gemini HTTP %s: %s", resp.status_code, detail)
        raise LLMError(f"llm_call_failed: HTTP {resp.status_code} - {detail}")

    # 3) Unexpected response shape.
    try:
        return resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, ValueError) as exc:
        raise LLMError(f"llm_call_failed: bad_response ({type(exc).__name__})") from exc