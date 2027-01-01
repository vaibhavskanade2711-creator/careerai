"""Automated tests for CareerAI."""

from __future__ import annotations

import os
import re
from unittest.mock import patch

import pytest

import app as careerai_app
import config
from data.careers import CAREERS, FIELDS, TRAIT_KEYS
from services.gemini_service import classify_gemini_error
from services.matcher import compute_matches, validate_assessment_payload


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    careerai_app.app.config["TESTING"] = True
    with careerai_app.app.test_client() as c:
        yield c


def _sample_assessment(ratings_override=None, subjects=None, edu="senior_secondary"):
    ratings = {k: 3 for k in TRAIT_KEYS}
    if ratings_override:
        ratings.update(ratings_override)
    return {
        "education_level": edu,
        "subjects": subjects or ["Computer Science", "Mathematics"],
        "ratings": ratings,
    }


def test_single_model_config_default():
    assert config.GEMINI_MODEL == "gemini-3.5-flash-lite"


def test_careers_dataset_integrity_and_no_salaries():
    assert len(CAREERS) >= 20
    field_counts = {f: 0 for f in FIELDS}
    forbidden = re.compile(r"(\$|salary|lpa|per year|per annum|wage|₹)", re.IGNORECASE)

    for career in CAREERS:
        field_counts[career["field"]] += 1
        assert set(career["ratings"].keys()) == set(TRAIT_KEYS)
        assert len(career["skills"]) >= 4
        assert len(career["roadmap"]) >= 4
        blob = " ".join(
            [
                career["title"],
                career["summary"],
                career["work_style"],
                career["education_path"],
                career["day_to_day"],
                career["challenges"],
                *career["roadmap"],
            ]
        )
        assert not forbidden.search(blob), f"Found forbidden salary text in {career['id']}"

    assert set(field_counts.keys()) == {"Science", "Commerce", "Arts", "Vocational"}
    assert all(count >= 5 for count in field_counts.values())


def test_matcher_deterministic_and_sensitive_to_profile():
    tech_profile, err = validate_assessment_payload(
        _sample_assessment(
            {"technology": 5, "analysis": 5, "science": 4, "helping": 1, "writing": 2},
            subjects=["Computer Science", "Mathematics"],
        )
    )
    assert err is None
    tech_matches = compute_matches(tech_profile, top_n=3)
    assert len(tech_matches) == 3
    assert tech_matches[0]["match_percent"] >= tech_matches[1]["match_percent"] >= tech_matches[2]["match_percent"]
    assert any(m["id"] in ("software-developer", "data-analyst", "robotics-automation-engineer") for m in tech_matches)

    care_profile, err2 = validate_assessment_payload(
        _sample_assessment(
            {"helping": 5, "communication": 5, "writing": 4, "science": 4, "technology": 1, "business": 1},
            subjects=["Psychology", "Biology"],
        )
    )
    assert err2 is None
    care_matches = compute_matches(care_profile, top_n=3)
    assert any(m["id"] in ("clinical-psychologist", "physiotherapist-rehab", "educator-learning-designer") for m in care_matches)


def test_all_pages_render_without_key(client):
    for route in ("/", "/assessment", "/results", "/explore", "/chat", "/report"):
        resp = client.get(route)
        assert resp.status_code == 200, f"Route {route} failed with {resp.status_code}"
        body = resp.get_data(as_text=True)
        assert "GEMINI_API_KEY" not in body or route == "/chat"


def test_assessment_results_and_pdf_work_without_gemini(client):
    payload = _sample_assessment(
        {"creativity": 5, "writing": 5, "communication": 5, "technology": 2},
        subjects=["Literature & Languages", "Media & Communication"],
    )
    post = client.post("/api/assessment", json=payload)
    assert post.status_code == 200
    data = post.get_json()
    assert data["ok"] is True
    assert len(data["matches"]) == 3

    import html as html_lib

    results_page = client.get("/results")
    assert results_page.status_code == 200
    rendered_results = html_lib.unescape(results_page.get_data(as_text=True))
    assert data["matches"][0]["title"] in rendered_results
    assert "not a validated aptitude test" in rendered_results.lower()

    # Gemini explanation endpoint clearly reports missing_key
    exp_resp = client.post("/api/results/explain", json={})
    assert exp_resp.status_code == 503
    exp_data = exp_resp.get_json()
    assert exp_data["ok"] is False
    assert exp_data["error_code"] == "missing_key"

    # Report preview page works
    report_page = client.get("/report")
    assert report_page.status_code == 200
    assert data["matches"][0]["title"] in html_lib.unescape(report_page.get_data(as_text=True))

    # PDF download returns real PDF bytes
    pdf_resp = client.get("/api/report/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.mimetype == "application/pdf"
    assert pdf_resp.data.startswith(b"%PDF")
    assert len(pdf_resp.data) > 1500


def test_chat_missing_key_and_clear(client):
    resp = client.post("/api/chat", json={"message": "What careers mix art and tech?"})
    assert resp.status_code == 503
    data = resp.get_json()
    assert data["error_code"] == "missing_key"

    clear_resp = client.post("/api/chat/clear")
    assert clear_resp.status_code == 200
    assert clear_resp.get_json()["ok"] is True


def test_chat_memory_with_mocked_gemini(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-fake-key")
    with patch("app.generate_chat_reply") as mock_reply:
        mock_reply.return_value = {"ok": True, "reply": "Let's explore UX design and front-end engineering.", "model": config.GEMINI_MODEL}
        r1 = client.post("/api/chat", json={"message": "I like design and coding."})
        assert r1.status_code == 200
        assert r1.get_json()["history_length"] == 2

        r2 = client.post("/api/chat", json={"message": "Which projects should I start first?"})
        assert r2.status_code == 200
        assert r2.get_json()["history_length"] == 4
        # Verify prior conversation history was passed on the second call
        passed_history = mock_reply.call_args.kwargs["history"]
        assert len(passed_history) == 2
        assert passed_history[0]["role"] == "user"
        assert "design and coding" in passed_history[0]["text"]


def test_error_classification_quota_and_connection():
    quota_err = classify_gemini_error(Exception("429 RESOURCE_EXHAUSTED: quota exceeded"))
    assert quota_err["error_code"] == "quota_exceeded"

    conn_err = classify_gemini_error(ConnectionError("Network unreachable"))
    assert conn_err["error_code"] == "network_error"

    auth_err = classify_gemini_error(Exception("401 API_KEY_INVALID"))
    assert auth_err["error_code"] == "invalid_key"
