"""CareerAI — Flask web application.

Student career guidance platform combining deterministic Python matching,
optional Google Gemini explanations/chat (via google-genai), career
exploration across 24 paths, and downloadable PDF reports.
"""

from __future__ import annotations

import threading
import uuid
from typing import Any

from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)

import config
from data.careers import (
    CAREERS,
    EDUCATION_LEVELS,
    FIELDS,
    SUBJECTS,
    TRAITS,
    TRAIT_LABELS,
)
from services.gemini_service import (
    generate_chat_reply,
    generate_match_explanations,
    is_api_key_configured,
)
from services.matcher import (
    compute_matches,
    get_top_strengths,
    validate_assessment_payload,
)
from services.pdf_service import build_report_pdf

app = Flask(__name__)
app.secret_key = config.SECRET_KEY

# Lightweight in-memory store for chat histories & cached AI explanations so
# cookies stay well under the browser 4 KB limit.
_store_lock = threading.Lock()
_SESSION_STORE: dict[str, dict[str, Any]] = {}


def _get_store() -> dict[str, Any]:
    uid = session.get("uid")
    if not uid:
        uid = uuid.uuid4().hex
        session["uid"] = uid
    with _store_lock:
        if uid not in _SESSION_STORE:
            _SESSION_STORE[uid] = {
                "chat_history": [],
                "ai_overview": "",
                "ai_explanations": {},
                "profile_hash": "",
            }
        return _SESSION_STORE[uid]


def _profile_signature(profile: dict[str, Any]) -> str:
    ratings_part = ",".join(f"{k}:{v}" for k, v in sorted(profile["ratings"].items()))
    subjects_part = ",".join(sorted(profile["subjects"]))
    return f"{profile['education_level']}|{subjects_part}|{ratings_part}"


@app.context_processor
def inject_globals() -> dict[str, Any]:
    return {
        "app_name": config.APP_NAME,
        "disclaimer_text": config.DISCLAIMER_TEXT,
        "has_results": bool(session.get("assessment_profile")),
        "gemini_configured": is_api_key_configured(),
        "active_endpoint": request.endpoint or "",
    }


# ---------------------------------------------------------------------------
# HTML Pages
# ---------------------------------------------------------------------------


@app.get("/")
def home():
    field_counts = {f: sum(1 for c in CAREERS if c["field"] == f) for f in FIELDS}
    return render_template("home.html", total_careers=len(CAREERS), field_counts=field_counts)


@app.get("/assessment")
def assessment():
    saved_profile = session.get("assessment_profile")
    return render_template(
        "assessment.html",
        education_levels=EDUCATION_LEVELS,
        subjects=SUBJECTS,
        traits=TRAITS,
        saved_profile=saved_profile,
    )


@app.get("/results")
def results():
    profile = session.get("assessment_profile")
    if not profile:
        return render_template("results.html", profile=None, matches=[], top_strengths=[])

    matches = compute_matches(profile, top_n=3)
    top_strengths = get_top_strengths(profile["ratings"], count=3)
    store = _get_store()
    sig = _profile_signature(profile)
    cached_explanations = store["ai_explanations"] if store.get("profile_hash") == sig else {}
    cached_overview = store["ai_overview"] if store.get("profile_hash") == sig else ""

    return render_template(
        "results.html",
        profile=profile,
        matches=matches,
        top_strengths=top_strengths,
        trait_labels=TRAIT_LABELS,
        cached_explanations=cached_explanations,
        cached_overview=cached_overview,
    )


@app.get("/explore")
def explore():
    return render_template(
        "explore.html",
        careers=CAREERS,
        fields=FIELDS,
        trait_labels=TRAIT_LABELS,
    )


@app.get("/chat")
def chat():
    store = _get_store()
    profile = session.get("assessment_profile")
    matches = compute_matches(profile, top_n=3) if profile else []

    if matches:
        top_titles = [m["title"] for m in matches]
        suggested_questions = [
            f"Why might {top_titles[0]} suit someone with my strengths?",
            f"How do {top_titles[0]} and {top_titles[1]} differ day to day?",
            "What small project can I start this month to explore my matches?",
            "How should I talk to my parents or teachers about keeping my options open?",
        ]
    else:
        suggested_questions = [
            "I enjoy both creativity and science—what careers combine them?",
            "How can I explore vocational careers with hands-on learning?",
            "What subjects keep the widest range of career options open?",
            "How do I choose between two careers I like equally?",
        ]

    return render_template(
        "chat.html",
        history=store["chat_history"],
        suggested_questions=suggested_questions,
        profile=profile,
        matches=matches,
    )


@app.get("/report")
def report():
    profile = session.get("assessment_profile")
    if not profile:
        return render_template("report.html", profile=None, matches=[], explanations={}, ai_overview="")

    matches = compute_matches(profile, top_n=3)
    store = _get_store()
    sig = _profile_signature(profile)
    explanations = store["ai_explanations"] if store.get("profile_hash") == sig else {}
    ai_overview = store["ai_overview"] if store.get("profile_hash") == sig else ""

    return render_template(
        "report.html",
        profile=profile,
        matches=matches,
        explanations=explanations,
        ai_overview=ai_overview,
        traits=TRAITS,
    )


# ---------------------------------------------------------------------------
# JSON & File APIs
# ---------------------------------------------------------------------------


@app.get("/api/careers")
def api_careers():
    return jsonify({"ok": True, "count": len(CAREERS), "careers": CAREERS})


@app.post("/api/assessment")
def api_assessment():
    payload = request.get_json(silent=True) or {}
    profile, error = validate_assessment_payload(payload)
    if error or not profile:
        return jsonify({"ok": False, "error": error or "Invalid input."}), 400

    session["assessment_profile"] = profile
    matches = compute_matches(profile, top_n=3)

    # Reset cached AI explanations if the profile changed.
    store = _get_store()
    new_sig = _profile_signature(profile)
    if store.get("profile_hash") != new_sig:
        store["ai_overview"] = ""
        store["ai_explanations"] = {}
        store["profile_hash"] = new_sig

    return jsonify(
        {
            "ok": True,
            "redirect": url_for("results"),
            "matches": matches,
        }
    )


@app.post("/api/results/explain")
def api_results_explain():
    profile = session.get("assessment_profile")
    if not profile:
        return jsonify(
            {
                "ok": False,
                "error_code": "no_assessment",
                "title": "No assessment found",
                "message": "Complete the assessment first so CareerAI can explain your matched careers.",
            }
        ), 400

    matches = compute_matches(profile, top_n=3)
    store = _get_store()
    sig = _profile_signature(profile)
    force_refresh = bool((request.get_json(silent=True) or {}).get("force"))

    if not force_refresh and store.get("profile_hash") == sig and store.get("ai_explanations"):
        return jsonify(
            {
                "ok": True,
                "cached": True,
                "model": config.GEMINI_MODEL,
                "overview": store["ai_overview"],
                "explanations": store["ai_explanations"],
            }
        )

    result = generate_match_explanations(profile, matches)
    if result.get("ok"):
        store["ai_overview"] = result.get("overview", "")
        store["ai_explanations"] = result.get("explanations", {})
        store["profile_hash"] = sig
        return jsonify(result)

    return jsonify(result), 503 if result.get("error_code") in ("missing_key", "network_error", "quota_exceeded") else 502


@app.post("/api/chat")
def api_chat():
    payload = request.get_json(silent=True) or {}
    user_message = str(payload.get("message", "")).strip()
    if not user_message:
        return jsonify({"ok": False, "error_code": "empty_message", "title": "Empty message", "message": "Please type a question before sending."}), 400
    if len(user_message) > 1500:
        return jsonify({"ok": False, "error_code": "too_long", "title": "Message too long", "message": "Please keep your message under 1,500 characters."}), 400

    store = _get_store()
    profile = session.get("assessment_profile")
    matches = compute_matches(profile, top_n=3) if profile else None

    result = generate_chat_reply(
        history=list(store["chat_history"]),
        user_message=user_message,
        profile=profile,
        matches=matches,
    )

    if not result.get("ok"):
        status = 503 if result.get("error_code") in ("missing_key", "network_error", "quota_exceeded") else 502
        return jsonify(result), status

    store["chat_history"].append({"role": "user", "text": user_message})
    store["chat_history"].append({"role": "assistant", "text": result["reply"]})

    # Keep history bounded cleanly in memory.
    if len(store["chat_history"]) > 40:
        store["chat_history"] = store["chat_history"][-40:]

    return jsonify(
        {
            "ok": True,
            "reply": result["reply"],
            "model": result.get("model", config.GEMINI_MODEL),
            "history_length": len(store["chat_history"]),
        }
    )


@app.post("/api/chat/clear")
def api_chat_clear():
    store = _get_store()
    store["chat_history"] = []
    return jsonify({"ok": True})


@app.get("/api/report/pdf")
def api_report_pdf():
    profile = session.get("assessment_profile")
    if not profile:
        return redirect(url_for("assessment"))

    matches = compute_matches(profile, top_n=3)
    store = _get_store()
    sig = _profile_signature(profile)
    explanations = store["ai_explanations"] if store.get("profile_hash") == sig else {}
    ai_overview = store["ai_overview"] if store.get("profile_hash") == sig else ""

    pdf_buffer = build_report_pdf(
        profile=profile,
        matches=matches,
        explanations=explanations,
        ai_overview=ai_overview,
    )
    return send_file(
        pdf_buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name="CareerAI-Guidance-Report.pdf",
    )


@app.get("/api/health")
def api_health():
    return jsonify(
        {
            "ok": True,
            "app": config.APP_NAME,
            "model": config.GEMINI_MODEL,
            "gemini_configured": is_api_key_configured(),
            "careers_count": len(CAREERS),
        }
    )


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
