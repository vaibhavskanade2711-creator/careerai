"""Pure Python career matching engine for CareerAI.

Calculates top career matches deterministically without relying on Gemini,
so assessment results always work even when the API is unavailable.
"""

from __future__ import annotations

import math
from typing import Any

from data.careers import (
    CAREERS,
    EDUCATION_LABELS,
    SUBJECTS,
    TRAIT_KEYS,
    TRAIT_LABELS,
)


def validate_assessment_payload(payload: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """Validate and normalize incoming assessment input."""
    if not isinstance(payload, dict):
        return None, "Please submit a valid assessment form."

    education_level = str(payload.get("education_level", "")).strip()
    if education_level not in EDUCATION_LABELS:
        return None, "Please select your current education level."

    raw_subjects = payload.get("subjects", [])
    if not isinstance(raw_subjects, list):
        return None, "Favourite subjects must be a list."
    valid_subjects_set = set(SUBJECTS)
    subjects = [s for s in dict.fromkeys(str(x).strip() for x in raw_subjects) if s in valid_subjects_set]
    if not subjects:
        return None, "Please choose at least one favourite subject."

    raw_ratings = payload.get("ratings", {})
    if not isinstance(raw_ratings, dict):
        return None, "Please rate all 10 strengths from 1 to 5."

    ratings: dict[str, int] = {}
    for key in TRAIT_KEYS:
        val = raw_ratings.get(key)
        try:
            num = int(val)
        except (TypeError, ValueError):
            return None, f"Please rate {TRAIT_LABELS[key]} between 1 and 5."
        if num < 1 or num > 5:
            return None, f"Rating for {TRAIT_LABELS[key]} must be between 1 and 5."
        ratings[key] = num

    return {
        "education_level": education_level,
        "education_label": EDUCATION_LABELS[education_level],
        "subjects": subjects,
        "ratings": ratings,
    }, None


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    mag_a = math.sqrt(sum(a * a for a in vec_a))
    mag_b = math.sqrt(sum(b * b for b in vec_b))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


def _score_career(user_ratings: dict[str, int], user_subjects: list[str], career: dict[str, Any]) -> tuple[int, list[str], list[str]]:
    """Return (match_percent, top_aligned_traits, matching_subjects)."""
    target_ratings: dict[str, int] = career["ratings"]

    # 1. Weighted closeness on the 1-5 scale (higher weight on traits core to the career).
    weighted_sum = 0.0
    total_weight = 0.0
    trait_contributions: list[tuple[float, str]] = []

    for key in TRAIT_KEYS:
        u = user_ratings[key]
        t = target_ratings[key]
        weight = 0.6 + (t * 0.35)  # core traits (t=5) weigh much more than low ones (t=1)
        closeness = 1.0 - (abs(u - t) / 4.0)
        weighted_sum += closeness * weight
        total_weight += weight

        # Alignment strength for explaining why this career fits
        if t >= 3:
            fit_score = (u * 0.6 + t * 0.4) * closeness
            trait_contributions.append((fit_score, key))

    closeness_score = weighted_sum / total_weight if total_weight else 0.0

    # 2. Directional alignment (cosine similarity).
    u_vec = [float(user_ratings[k]) for k in TRAIT_KEYS]
    t_vec = [float(target_ratings[k]) for k in TRAIT_KEYS]
    cosine_score = _cosine_similarity(u_vec, t_vec)

    # 3. Favourite subjects overlap bonus.
    career_subjects = set(career["subjects"])
    matching_subjects = [s for s in user_subjects if s in career_subjects]
    subject_score = len(matching_subjects) / max(1, min(len(career_subjects), len(user_subjects)))
    # Also reward raw coverage slightly
    coverage = len(matching_subjects) / max(1, len(career_subjects))
    blended_subject = min(1.0, subject_score * 0.65 + coverage * 0.35)

    # Weighted blend kept grounded and realistic (avoid inflating weak matches).
    raw_score = (closeness_score * 0.62) + (cosine_score * 0.20) + (blended_subject * 0.18)
    match_percent = int(round(max(28, min(97, raw_score * 100))))

    trait_contributions.sort(key=lambda pair: pair[0], reverse=True)
    top_traits = [TRAIT_LABELS[k] for _, k in trait_contributions[:3]]

    return match_percent, top_traits, matching_subjects


def build_fallback_explanation(career_match: dict[str, Any], profile: dict[str, Any]) -> str:
    """Create a clear, non-AI explanation based purely on matched signals."""
    traits = career_match["aligned_traits"]
    subjects = career_match["matching_subjects"]
    edu = profile["education_label"]

    parts: list[str] = []
    if traits:
        joined_traits = ", ".join(traits[:-1]) + (f" and {traits[-1]}" if len(traits) > 1 else traits[0])
        parts.append(
            f"Your self-reported strengths in {joined_traits} align well with the core focus of {career_match['title']}."
        )
    if subjects:
        joined_subjects = ", ".join(subjects[:-1]) + (f" and {subjects[-1]}" if len(subjects) > 1 else subjects[0])
        parts.append(f"It also connects directly with your interest in {joined_subjects}.")
    else:
        parts.append(
            f"Even without an exact subject overlap, your strength ratings point toward work similar to {career_match['field']} careers."
        )

    parts.append(
        f"As a {edu}, a helpful next step is to explore the first roadmap item below and talk with a teacher or mentor about this path."
    )
    return " ".join(parts)


def compute_matches(profile: dict[str, Any], top_n: int = 3) -> list[dict[str, Any]]:
    """Rank all careers against the student profile and return the top N matches."""
    user_ratings = profile["ratings"]
    user_subjects = profile["subjects"]
    scored: list[dict[str, Any]] = []

    for career in CAREERS:
        pct, aligned_traits, matching_subjects = _score_career(user_ratings, user_subjects, career)
        reasons: list[str] = []

        if aligned_traits:
            reasons.append(f"Strong alignment with {', '.join(aligned_traits)}.")
        if matching_subjects:
            reasons.append(f"Matches your favourite subject{'s' if len(matching_subjects) > 1 else ''}: {', '.join(matching_subjects)}.")
        else:
            reasons.append(f"Complements your profile through {career['field']} problem-solving.")
        reasons.append(career["work_style"])

        entry = {
            "id": career["id"],
            "title": career["title"],
            "field": career["field"],
            "summary": career["summary"],
            "match_percent": pct,
            "aligned_traits": aligned_traits,
            "matching_subjects": matching_subjects,
            "reasons": reasons,
            "skills": career["skills"],
            "roadmap": career["roadmap"],
            "education_path": career["education_path"],
            "work_style": career["work_style"],
            "environments": career["environments"],
            "subjects": career["subjects"],
            "day_to_day": career["day_to_day"],
            "challenges": career["challenges"],
        }
        entry["fallback_explanation"] = build_fallback_explanation(entry, profile)
        scored.append(entry)

    scored.sort(key=lambda item: (item["match_percent"], len(item["matching_subjects"])), reverse=True)
    return scored[:top_n]


def get_top_strengths(ratings: dict[str, int], count: int = 3) -> list[dict[str, Any]]:
    """Return the student's highest-rated strengths for display and reports."""
    ordered = sorted(TRAIT_KEYS, key=lambda k: ratings.get(k, 0), reverse=True)
    return [{"key": k, "label": TRAIT_LABELS[k], "score": ratings[k]} for k in ordered[:count]]
