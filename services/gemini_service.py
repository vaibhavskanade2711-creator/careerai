"""Google Gemini service wrapper for CareerAI.

Uses the official google-genai SDK with the single GEMINI_MODEL config variable.
Only handles natural-language explanations and career counselling chat; career
matching percentages are always computed in Python (services/matcher.py).
"""

from __future__ import annotations

import json
import logging
import os
import re
import socket
from typing import Any

import config
from data.careers import TRAIT_LABELS

logger = logging.getLogger(__name__)
_PLACEHOLDER_KEYS = {"", "your_gemini_api_key_here", "YOUR_GEMINI_API_KEY", "changeme"}


def get_api_key() -> str:
    """Read GEMINI_API_KEY from the server environment (populated via .env)."""
    key = os.getenv("GEMINI_API_KEY", config.GEMINI_API_KEY).strip()
    return key


def is_api_key_configured() -> bool:
    """Return True if a non-placeholder GEMINI_API_KEY is present."""
    key = get_api_key()
    return bool(key) and key not in _PLACEHOLDER_KEYS


def _sanitize_error_text(text: str) -> str:
    """Redact anything that looks like an API key or bearer token before logging/returning."""
    cleaned = re.sub(r"AIza[0-9A-Za-z\-_]{10,}", "[REDACTED_KEY]", text)
    cleaned = re.sub(r"AQ\.[0-9A-Za-z\-_]{10,}", "[REDACTED_KEY]", cleaned)
    cleaned = re.sub(r"(key|token)=[^&\s\"']+", r"\1=[REDACTED]", cleaned, flags=re.IGNORECASE)
    return cleaned[:220]


def classify_gemini_error(exc: Exception) -> dict[str, Any]:
    """Translate SDK/network exceptions into clear, student-friendly error payloads."""
    raw_msg = _sanitize_error_text(str(exc))
    lower = raw_msg.lower()
    exc_type = type(exc).__name__
    exc_type_lower = exc_type.lower()

    status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    try:
        status_int = int(status_code) if status_code is not None else None
    except (TypeError, ValueError):
        status_int = None

    logger.warning("Gemini API error [%s status=%s]: %s", exc_type, status_int, raw_msg)

    # Quota / Rate Limit
    if status_int == 429 or any(tok in lower for tok in ("resource_exhausted", "quota", "rate limit", "too many requests")):
        return {
            "ok": False,
            "error_code": "quota_exceeded",
            "title": "Gemini quota exceeded",
            "message": (
                "The Gemini API usage quota or rate limit has been reached. "
                "Please wait a short while or check your API plan, then try again."
            ),
        }

    # Authentication / Invalid key (Gemini may return 400 API_KEY_INVALID, 401, or 403)
    if status_int in (401, 403) or any(
        tok in lower
        for tok in (
            "api_key_invalid",
            "invalid api key",
            "api key not valid",
            "api key expired",
            "permission_denied",
            "unauthorized",
            "unauthenticated",
        )
    ):
        return {
            "ok": False,
            "error_code": "invalid_key",
            "title": "Invalid Gemini API key",
            "message": (
                "Your GEMINI_API_KEY was rejected by Google Gemini. "
                "Verify the key from Google AI Studio in your server environment variables (.env or Vercel settings) and redeploy/restart."
            ),
        }

    # Connection / Timeout / DNS
    if isinstance(exc, (ConnectionError, TimeoutError, socket.gaierror, OSError)) or any(
        tok in lower + " " + exc_type_lower
        for tok in ("connect", "timeout", "timed out", "network", "unreachable", "dns", "name or service not known", "ssl", "eof", "readerror")
    ):
        return {
            "ok": False,
            "error_code": "network_error",
            "title": "Connection lost",
            "message": (
                "CareerAI could not reach Google Gemini. "
                "Please check your internet connection and try again."
            ),
        }

    # Model / Not Found
    if status_int == 404 or ("not found" in lower and "model" in lower):
        return {
            "ok": False,
            "error_code": "model_error",
            "title": "Model unavailable",
            "message": (
                f"The configured Gemini model ({config.GEMINI_MODEL}) could not be found or accessed. "
                "Check GEMINI_MODEL in config.py or your environment variables."
            ),
        }

    # Malformed key (newlines/whitespace pasted multiple times into env var)
    if "illegal header value" in lower or "localprotocolerror" in exc_type_lower:
        return {
            "ok": False,
            "error_code": "invalid_key",
            "title": "Invalid Gemini API key format",
            "message": (
                "Your GEMINI_API_KEY contains line breaks or extra text (it may have been pasted more than once). "
                "Delete it in Vercel Environment Variables, paste a single clean key from Google AI Studio, and redeploy."
            ),
        }

    return {
        "ok": False,
        "error_code": "service_error",
        "title": "AI service unavailable",
        "message": (
            "CareerAI could not generate an AI response right now. "
            "Your Python match results and roadmap are still ready to use."
        ),
    }


def _missing_key_error() -> dict[str, Any]:
    return {
        "ok": False,
        "error_code": "missing_key",
        "title": "Gemini API key missing",
        "message": (
            "Add GEMINI_API_KEY to your server .env file to enable AI explanations and chat. "
            "See .env.example for the format. Your match results still work without it."
        ),
    }


def _get_client():
    from google import genai  # Lazy import keeps startup & tests light

    return genai.Client(api_key=get_api_key())


def _extract_json_object(text: str) -> dict[str, Any] | None:
    """Robustly pull a JSON object out of a Gemini text response."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None


def generate_match_explanations(
    profile: dict[str, Any],
    matches: list[dict[str, Any]],
) -> dict[str, Any]:
    """Ask Gemini to explain WHY the Python-calculated top 3 careers fit the student.

    Note: Match percentages are NOT calculated by Gemini.
    """
    if not is_api_key_configured():
        return _missing_key_error()

    try:
        from google.genai import types

        ratings_summary = ", ".join(
            f"{TRAIT_LABELS[k]}: {v}/5" for k, v in profile["ratings"].items()
        )
        careers_block = "\n".join(
            f"- id={m['id']} | title={m['title']} | field={m['field']} | "
            f"python_match={m['match_percent']}% | aligned_traits={', '.join(m['aligned_traits'])} | "
            f"matching_subjects={', '.join(m['matching_subjects']) or 'None directly'} | "
            f"summary={m['summary']}"
            for m in matches
        )

        system_instruction = (
            "You are a warm, honest student career guide for CareerAI. "
            "Your job is ONLY to explain why the Python-matched careers fit this student's self-reported strengths and suggest one gentle first step. "
            "Strict rules:\n"
            "1. Do NOT recalculate, question, or change the match percentages.\n"
            "2. NEVER invent salaries, pay ranges, income figures, job counts, growth percentages, or statistics.\n"
            "3. Present ideas strictly as exploratory guidance, not a validated aptitude test or guarantee.\n"
            "4. Keep each explanation warm, concrete, encouraging, and concise (3–4 sentences max).\n"
            "5. Respond strictly as valid JSON with this shape: "
            '{"overview": "1-2 sentence encouraging summary", "explanations": {"<career_id>": "3-4 sentence explanation"}}'
        )

        prompt = (
            f"Student education level: {profile['education_label']}\n"
            f"Favourite subjects: {', '.join(profile['subjects'])}\n"
            f"Self-reported strength ratings (1–5): {ratings_summary}\n\n"
            f"Top {len(matches)} careers already matched by Python:\n{careers_block}\n\n"
            "Write a JSON response with an overview and one tailored explanation for each career id."
        )

        client = _get_client()
        response = client.models.generate_content(
            model=config.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.5,
                response_mime_type="application/json",
            ),
        )
        raw_text = (response.text or "").strip()
        parsed = _extract_json_object(raw_text)
        if not parsed or "explanations" not in parsed or not isinstance(parsed["explanations"], dict):
            return {
                "ok": False,
                "error_code": "parse_error",
                "title": "Could not format AI explanation",
                "message": "Gemini returned an unexpected format. Your Python match results and fallback guidance are still shown below.",
            }

        explanations: dict[str, str] = {}
        for m in matches:
            text_val = parsed["explanations"].get(m["id"])
            if isinstance(text_val, str) and text_val.strip():
                explanations[m["id"]] = text_val.strip()

        return {
            "ok": True,
            "model": config.GEMINI_MODEL,
            "overview": str(parsed.get("overview", "")).strip(),
            "explanations": explanations,
        }
    except Exception as exc:
        return classify_gemini_error(exc)


def generate_chat_reply(
    history: list[dict[str, str]],
    user_message: str,
    profile: dict[str, Any] | None = None,
    matches: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Generate a friendly, context-aware career counsellor reply using Gemini."""
    if not is_api_key_configured():
        return _missing_key_error()

    try:
        from google.genai import types

        context_lines = [
            "You are CareerAI's friendly, supportive, practical student career counsellor.",
            "Strict rules:",
            "- Remember the conversation and refer back to earlier messages naturally.",
            "- NEVER invent salaries, pay ranges, income figures, job counts, placement percentages, or statistics.",
            "- If a student asks about salary, politely explain that CareerAI does not quote invented or generalized pay figures and suggest researching verified local labor guides or speaking with professionals in the field.",
            "- Present recommendations as exploratory guidance, never as a validated aptitude test or absolute verdict.",
            "- Keep replies concise, well-structured (short paragraphs or bullet points), warm, and actionable for students.",
        ]

        if profile and matches:
            match_names = ", ".join(f"{m['title']} ({m['match_percent']}%)" for m in matches)
            context_lines.append(
                "\nContext from this student's recent CareerAI self-assessment:\n"
                f"- Education level: {profile.get('education_label', '')}\n"
                f"- Favourite subjects: {', '.join(profile.get('subjects', []))}\n"
                f"- Top Python-calculated matches: {match_names}"
            )

        contents: list[Any] = []
        # Keep the last 16 turns so context stays focused and responsive.
        for msg in history[-16:]:
            role = "model" if msg.get("role") == "assistant" else "user"
            text = str(msg.get("text", "")).strip()
            if text:
                contents.append(types.Content(role=role, parts=[types.Part.from_text(text=text)]))

        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_message.strip())]))

        client = _get_client()
        response = client.models.generate_content(
            model=config.GEMINI_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction="\n".join(context_lines),
                temperature=0.65,
            ),
        )
        reply = (response.text or "").strip()
        if not reply:
            return {
                "ok": False,
                "error_code": "empty_response",
                "title": "Empty response",
                "message": "Gemini returned an empty message. Please try phrasing your question differently.",
            }

        return {
            "ok": True,
            "model": config.GEMINI_MODEL,
            "reply": reply,
        }
    except Exception as exc:
        return classify_gemini_error(exc)
