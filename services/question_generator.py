"""LLM-backed question generation supporting Cloud APIs and local Ollama."""

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from config import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GROQ_MODEL,
    DEFAULT_OPENAI_BASE_URL,
    DEFAULT_OPENAI_MODEL,
    MAX_RETRIES,
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
    get_setting,
)
from services.validator import ValidationError, question_keys, validate_batch

_TIMEOUT_SECONDS = 120


class GenerationError(Exception):
    """Raised when question generation fails due to backend or output errors."""


@dataclass(frozen=True)
class LLMTarget:
    """Resolved LLM backend configuration."""

    provider: str
    model: str
    api_key: str = ""
    base_url: str = ""

    @property
    def display_label(self) -> str:
        labels = {
            "gemini": "Gemini API",
            "groq": "Groq API",
            "openai": "OpenAI-compatible API",
            "ollama": "local Ollama",
        }
        return labels.get(self.provider, self.provider)


def resolve_llm_target(override: dict[str, str] | None = None) -> LLMTarget:
    """Determine which LLM backend to use from UI overrides, secrets, or env."""
    override = override or {}
    preferred = (override.get("provider") or get_setting("QNAGEN_LLM_PROVIDER", "auto")).lower()

    gemini_key = override.get("gemini_api_key") or get_setting("GEMINI_API_KEY") or get_setting("GOOGLE_API_KEY")
    groq_key = override.get("groq_api_key") or get_setting("GROQ_API_KEY")
    openai_key = override.get("openai_api_key") or get_setting("OPENAI_API_KEY")

    gemini_model = override.get("gemini_model") or get_setting("QNAGEN_GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    groq_model = override.get("groq_model") or get_setting("QNAGEN_GROQ_MODEL", DEFAULT_GROQ_MODEL)
    openai_model = override.get("openai_model") or get_setting("QNAGEN_OPENAI_MODEL", DEFAULT_OPENAI_MODEL)
    openai_base = (override.get("openai_base_url") or get_setting("OPENAI_BASE_URL", DEFAULT_OPENAI_BASE_URL)).rstrip("/")
    ollama_model = override.get("ollama_model") or get_setting("QNAGEN_OLLAMA_MODEL", OLLAMA_MODEL)
    ollama_base = (override.get("ollama_base_url") or get_setting("OLLAMA_BASE_URL", OLLAMA_BASE_URL)).rstrip("/")

    if preferred == "auto":
        if gemini_key:
            preferred = "gemini"
        elif groq_key:
            preferred = "groq"
        elif openai_key:
            preferred = "openai"
        else:
            preferred = "ollama"

    if preferred == "gemini":
        if not gemini_key:
            raise GenerationError(
                "Gemini API key is missing. Add GEMINI_API_KEY in Streamlit secrets / .env "
                "or paste a key in the AI Backend sidebar."
            )
        return LLMTarget(provider="gemini", model=gemini_model, api_key=gemini_key)

    if preferred == "groq":
        if not groq_key:
            raise GenerationError(
                "Groq API key is missing. Add GROQ_API_KEY in Streamlit secrets / .env "
                "or paste a key in the AI Backend sidebar."
            )
        return LLMTarget(
            provider="groq",
            model=groq_model,
            api_key=groq_key,
            base_url="https://api.groq.com/openai/v1",
        )

    if preferred == "openai":
        if not openai_key:
            raise GenerationError(
                "OpenAI-compatible API key is missing. Add OPENAI_API_KEY in Streamlit secrets / .env "
                "or paste a key in the AI Backend sidebar."
            )
        return LLMTarget(
            provider="openai",
            model=openai_model,
            api_key=openai_key,
            base_url=openai_base,
        )

    if preferred == "ollama":
        return LLMTarget(provider="ollama", model=ollama_model, base_url=ollama_base)

    raise GenerationError(f"Unsupported LLM provider: {preferred!r}.")


def _http_post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    req_headers = {"Content-Type": "application/json", "User-Agent": "QnaGen/1.0"}
    if headers:
        req_headers.update(headers)
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=req_headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT_SECONDS) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:350]
        raise GenerationError(f"LLM API returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise GenerationError(str(exc.reason)) from exc
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise GenerationError("LLM backend returned non-JSON HTTP response.") from exc


def _call_gemini_once(model: str, api_key: str, system_prompt: str, user_prompt: str) -> str:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": 0.4,
            "responseMimeType": "application/json",
        },
    }
    data = _http_post_json(url, payload)
    candidates = data.get("candidates") or []
    if not candidates:
        raise GenerationError("Gemini returned no candidates. Check your prompt or safety filters.")
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(part.get("text", "") for part in parts).strip()
    if not text:
        raise GenerationError("Gemini returned an empty response.")
    return text


def _call_llm(target: LLMTarget, system_prompt: str, user_prompt: str) -> str:
    if target.provider == "gemini":
        candidates = [target.model]
        for fallback in ("gemini-3.5-flash-lite", "gemini-3.8-flash"):
            if fallback not in candidates:
                candidates.append(fallback)
        last_exc: GenerationError | None = None
        for model_name in candidates:
            try:
                return _call_gemini_once(model_name, target.api_key, system_prompt, user_prompt)
            except GenerationError as exc:
                last_exc = exc
                err = str(exc)
                if "HTTP 404" in err or "HTTP 503" in err or "HTTP 429" in err:
                    continue
                raise
        assert last_exc is not None
        raise last_exc

    if target.provider in ("groq", "openai"):
        url = f"{target.base_url}/chat/completions"
        payload = {
            "model": target.model,
            "temperature": 0.4,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        data = _http_post_json(
            url,
            payload,
            headers={"Authorization": f"Bearer {target.api_key}"},
        )
        choices = data.get("choices") or []
        if not choices:
            raise GenerationError(f"{target.display_label} returned no choices.")
        content = choices[0].get("message", {}).get("content", "").strip()
        if not content:
            raise GenerationError(f"{target.display_label} returned an empty response.")
        return content

    # Local Ollama
    url = f"{target.base_url}/api/chat"
    payload = {
        "model": target.model,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.4},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    try:
        data = _http_post_json(url, payload)
    except GenerationError as exc:
        msg = str(exc)
        if "HTTP 404" in msg or "not found" in msg.lower():
            raise GenerationError(
                f"Ollama model '{target.model}' is not pulled yet. Run `ollama pull {target.model}`, "
                "or switch to Gemini/Groq in the AI Backend sidebar."
            ) from exc
        raise GenerationError(
            f"Could not reach local Ollama at {target.base_url} ({msg}). "
            "Start Ollama locally (`ollama serve`), or choose Gemini/Groq in the AI Backend sidebar."
        ) from exc

    content = (data.get("message") or {}).get("content", "").strip()
    if not content:
        raise GenerationError("Local Ollama returned an empty response.")
    return content


def _extract_json_payload(raw_text: str) -> dict[str, Any]:
    """Parse JSON from raw model text, stripping reasoning tags or markdown fences."""
    cleaned = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()
    fence_match = re.search(r"```(?:json)?\s*(.*?)```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start_obj = cleaned.find("{")
        end_obj = cleaned.rfind("}")
        if start_obj != -1 and end_obj > start_obj:
            parsed = json.loads(cleaned[start_obj : end_obj + 1])
        else:
            start_arr = cleaned.find("[")
            end_arr = cleaned.rfind("]")
            if start_arr != -1 and end_arr > start_arr:
                parsed = json.loads(cleaned[start_arr : end_arr + 1])
            else:
                raise ValueError("No valid JSON object found in model output.")

    if isinstance(parsed, list):
        return {"questions": parsed}
    if not isinstance(parsed, dict):
        raise ValueError("Model JSON must be an object containing a 'questions' list.")
    return parsed


def _build_prompts(
    source_chunks: list[str],
    type_counts: dict[str, int],
    difficulty: str,
    slots: tuple[Any, ...],
    existing_questions: set[str] | None,
    feedback: str = "",
) -> tuple[str, str]:
    system_prompt = (
        "You are an expert academic exam setter. Create accurate, self-contained exam questions "
        "strictly grounded in the provided study material. Always respond with valid JSON only—no "
        "markdown prose or explanations outside the JSON object."
    )

    excerpts = "\n\n---\n\n".join(
        f"[Excerpt {idx}]\n{chunk}" for idx, chunk in enumerate(source_chunks, start=1)
    )

    if slots:
        slot_lines = []
        for idx, slot in enumerate(slots, start=1):
            co_hint = f", CO={slot.default_co}" if getattr(slot, "default_co", "") else ""
            sec_hint = f", section={slot.section}" if getattr(slot, "section", "") else ""
            slot_lines.append(
                f"{idx}. label={slot.label}, type={slot.type}, marks={slot.marks}{sec_hint}{co_hint}"
            )
        requirements = "Follow these exact ordered question slots:\n" + "\n".join(slot_lines)
    else:
        mix = ", ".join(f"{count} x {q_type}" for q_type, count in type_counts.items() if count > 0)
        requirements = f"Generate exactly these question counts in order: {mix}."

    difficulty_rule = (
        "Use a balanced mix of Easy, Medium, and Hard difficulties."
        if difficulty == "Mixed"
        else f"Set EVERY question's difficulty strictly to {difficulty!r}."
    )

    avoid_block = ""
    if existing_questions:
        avoid_list = "; ".join(sorted(existing_questions)[:15])
        avoid_block = f"\nAvoid repeating or paraphrasing these existing questions: {avoid_list}\n"

    feedback_block = f"\nCorrection required from previous attempt: {feedback}\n" if feedback else ""

    user_prompt = f"""Study material:
{excerpts}

Task:
{requirements}
Difficulty rule: {difficulty_rule}
{avoid_block}{feedback_block}
Return a single JSON object with this exact schema:
{{
  "questions": [
    {{
      "type": "MCQ" | "Short answer" | "Long answer",
      "difficulty": "Easy" | "Medium" | "Hard",
      "question": "Clear question text",
      "options": {{"A": "...", "B": "...", "C": "...", "D": "..."}} | null,
      "answer": "A" | "B" | "C" | "D" (for MCQ) OR full model answer (for Short/Long answer)
    }}
  ]
}}

Rules:
- For "MCQ": "options" MUST have 4 distinct non-empty strings for A, B, C, D, and "answer" MUST be one letter ("A", "B", "C", or "D").
- For "Short answer" and "Long answer": "options" MUST be null, and "answer" MUST be a thorough model answer (2-4 sentences for Short answer; structured multi-point explanation for Long answer).
- Every question must be distinct and answerable from the study material.
"""
    return system_prompt, user_prompt


def generate_questions(
    source_chunks: list[str],
    type_counts: dict[str, int],
    difficulty: str,
    *,
    slots: tuple[Any, ...] = (),
    existing_questions: set[str] | None = None,
    llm_override: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Generate and validate exam questions from study text chunks."""
    clean_counts = {k: v for k, v in type_counts.items() if v > 0}
    if not clean_counts:
        raise ValueError("Select at least one question to generate.")
    if not source_chunks:
        raise ValueError("No study material excerpts were provided.")

    target = resolve_llm_target(llm_override)
    existing = set(existing_questions or set())
    feedback = ""
    last_error: Exception | None = None

    for _attempt in range(MAX_RETRIES + 1):
        system_prompt, user_prompt = _build_prompts(
            source_chunks, clean_counts, difficulty, slots, existing, feedback
        )
        raw = _call_llm(target, system_prompt, user_prompt)
        try:
            payload = _extract_json_payload(raw)
            validated = validate_batch(payload, clean_counts, difficulty, existing)
            if slots:
                # Reorder validated questions to align with slot types if needed.
                buckets: dict[str, list[dict[str, Any]]] = {}
                for item in validated:
                    buckets.setdefault(item["type"], []).append(item)
                ordered: list[dict[str, Any]] = []
                for slot in slots:
                    q_item = buckets[slot.type].pop(0)
                    if getattr(slot, "default_co", ""):
                        q_item["course_outcomes"] = slot.default_co
                    ordered.append(q_item)
                return ordered
            return validated
        except (ValidationError, ValueError, json.JSONDecodeError, KeyError, IndexError) as exc:
            last_error = exc
            feedback = str(exc)

    raise GenerationError(
        f"Failed to generate valid questions after {MAX_RETRIES + 1} attempts: {last_error}"
    )
