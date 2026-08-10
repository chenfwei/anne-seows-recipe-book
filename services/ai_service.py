"""
AI-assisted recipe structuring (V3).

Uses the OpenAI Chat Completions API. The API key stays server-side only.
"""

import json
import logging
import os

import requests

logger = logging.getLogger(__name__)

AI_API_URL = "https://api.openai.com/v1/chat/completions"
AI_MODEL = "gpt-4o-mini"
AI_TIMEOUT_SECONDS = 60


class AIServiceError(Exception):
    """Raised when AI structuring fails. Message is safe to show the user."""


def structure_recipe_text(ocr_text: str) -> dict:
    """
    Convert OCR text into structured recipe fields for human review.

    Returns a dict with keys: name, description, servings, prep_time,
    cooking_time, ingredients, instructions, notes, tags.
    """
    api_key = os.environ.get("AI_API_KEY", "").strip()
    if not api_key:
        raise AIServiceError("AI structuring is not configured. Set AI_API_KEY in your .env file.")

    if not ocr_text.strip():
        raise AIServiceError("No text was provided for AI structuring.")

    system_prompt = (
        "You structure family recipe text extracted by OCR. "
        "Return ONLY valid JSON with these keys: "
        "name, description, servings, prep_time, cooking_time, ingredients, instructions, notes, tags. "
        "Use newline-separated lines for ingredients and instructions. "
        "Do not invent ingredients or steps that are not supported by the source text. "
        "If information is missing, use an empty string."
    )

    payload = {
        "model": AI_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": ocr_text.strip()},
        ],
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
    }

    try:
        response = requests.post(
            AI_API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=AI_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        logger.error("AI request failed: %s", exc)
        raise AIServiceError("Could not reach the AI service. Please try again.") from exc

    if response.status_code == 401:
        raise AIServiceError("AI API key is invalid. Check AI_API_KEY in your .env file.")

    if response.status_code != 200:
        logger.error("AI API HTTP %s: %s", response.status_code, response.text[:300])
        raise AIServiceError("AI structuring is temporarily unavailable. Please try again.")

    try:
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        parsed = json.loads(content)
    except (KeyError, IndexError, json.JSONDecodeError) as exc:
        logger.error("Unexpected AI response format")
        raise AIServiceError("Received an unexpected response from the AI service.") from exc

    return {
        "name": str(parsed.get("name", "")).strip()[:200],
        "description": str(parsed.get("description", "")).strip(),
        "servings": str(parsed.get("servings", "")).strip(),
        "prep_time": str(parsed.get("prep_time", "")).strip(),
        "cooking_time": str(parsed.get("cooking_time", "")).strip(),
        "ingredients": str(parsed.get("ingredients", "")).strip(),
        "instructions": str(parsed.get("instructions", "")).strip(),
        "notes": str(parsed.get("notes", "")).strip(),
        "tags": str(parsed.get("tags", "")).strip(),
        "ai_raw_response": content,
    }
