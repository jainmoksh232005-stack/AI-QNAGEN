"""Validation and normalization for generated and edited questions."""

import re
from collections import Counter
from typing import Any

QUESTION_TYPES: tuple[str, ...] = ("MCQ", "Short answer", "Long answer")
DIFFICULTIES: tuple[str, ...] = ("Easy", "Medium", "Hard")
_DIFFICULTY_MAP = {item.lower(): item for item in DIFFICULTIES}
_TYPE_MAP = {item.lower(): item for item in QUESTION_TYPES}


class ValidationError(Exception):
    """Raised when a question batch fails structural or content validation."""


def _normalize_question_key(text: str) -> str:
    """Normalize question text into a comparison key for duplicate detection."""
    cleaned = re.sub(r"[^\w\s]", "", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def question_keys(questions: list[dict[str, Any]]) -> set[str]:
    """Return normalized deduplication keys for a sequence of question dicts."""
    keys: set[str] = set()
    for item in questions:
        raw = str(item.get("question", "")).strip()
        if raw:
            keys.add(_normalize_question_key(raw))
    return keys


def _normalize_type(raw_type: Any) -> str:
    text = str(raw_type or "").strip()
    normalized = _TYPE_MAP.get(text.lower())
    if not normalized:
        raise ValidationError(f"Unsupported question type: {text!r}.")
    return normalized


def _normalize_difficulty(raw_difficulty: Any, requested: str) -> str:
    text = str(raw_difficulty or "").strip()
    normalized = _DIFFICULTY_MAP.get(text.lower())
    if not normalized:
        if requested in DIFFICULTIES:
            return requested
        raise ValidationError(f"Invalid difficulty level: {text!r}.")
    if requested in DIFFICULTIES and normalized != requested:
        raise ValidationError(
            f"Expected {requested} difficulty, got {normalized}."
        )
    return normalized


def _validate_mcq(item: dict[str, Any]) -> tuple[dict[str, str], str]:
    raw_options = item.get("options")
    if not isinstance(raw_options, dict):
        raise ValidationError("MCQ questions must include options A, B, C, and D.")

    options: dict[str, str] = {}
    seen_values: set[str] = set()
    for letter in "ABCD":
        val = str(raw_options.get(letter, "")).strip()
        if not val:
            raise ValidationError(f"Option {letter} cannot be empty.")
        lowered = re.sub(r"\s+", " ", val.lower())
        if lowered in seen_values:
            raise ValidationError("MCQ options must be distinct.")
        seen_values.add(lowered)
        options[letter] = val

    answer = str(item.get("answer", "")).strip().upper()
    if answer not in ("A", "B", "C", "D"):
        raise ValidationError("MCQ answer must be one of A, B, C, or D.")

    return options, answer


def validate_batch(
    payload: dict[str, Any],
    expected_counts: dict[str, int],
    difficulty: str,
    existing_keys: set[str],
) -> list[dict[str, Any]]:
    """Validate and normalize a batch of questions against counts and duplicates."""
    if not isinstance(payload, dict) or not isinstance(payload.get("questions"), list):
        raise ValidationError("Response must contain a 'questions' list.")

    raw_questions = payload["questions"]
    seen_keys = set(existing_keys)
    validated: list[dict[str, Any]] = []

    for index, item in enumerate(raw_questions, start=1):
        if not isinstance(item, dict):
            raise ValidationError(f"Question {index} must be an object.")

        q_type = _normalize_type(item.get("type"))
        q_difficulty = _normalize_difficulty(item.get("difficulty"), difficulty)
        q_text = str(item.get("question", "")).strip()
        if len(q_text) < 5:
            raise ValidationError(f"Question {index} text is too short.")

        key = _normalize_question_key(q_text)
        if not key:
            raise ValidationError(f"Question {index} text is empty.")
        if key in seen_keys:
            raise ValidationError(f"Duplicate question detected: {q_text[:60]}")
        seen_keys.add(key)

        if q_type == "MCQ":
            options, answer = _validate_mcq(item)
        else:
            options = None
            answer = str(item.get("answer", "")).strip()
            if not answer:
                raise ValidationError(f"Model answer for question {index} cannot be empty.")

        validated.append(
            {
                "type": q_type,
                "difficulty": q_difficulty,
                "question": q_text,
                "options": options,
                "answer": answer,
            }
        )

    actual_counts = Counter(q["type"] for q in validated)
    expected_clean = {k: v for k, v in expected_counts.items() if v > 0}
    if dict(actual_counts) != expected_clean:
        raise ValidationError(
            f"Question mix mismatch: expected {expected_clean}, got {dict(actual_counts)}."
        )

    return validated
