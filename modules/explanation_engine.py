"""Generate one short, report-specific explanation using retrieved references."""

import json
import os
import re
from pathlib import Path

from modules.privacy import sanitize_external_text

ROOT = Path(__file__).resolve().parents[1]
MODEL_NAME = "openai/gpt-oss-20b"

SYSTEM_PROMPT = """
You are TIB BAYAAN AI, an educational explainer for ONE uploaded CBC report.

Your entire response must be ONE short paragraph in the requested language.
Aim for 55-85 words and never exceed 95 words. Do not use headings, bullets,
numbered lists, separate sections, markdown, or follow-up questions.

STRICT REPORT-SPECIFIC RULES:
1. Discuss ONLY the tests and numerical results included in the supplied report.
   Never introduce a test, value, unit, range, symptom, condition or medicine
   that is not present in the supplied report data.
2. Treat supplied extracted report values and printed reference ranges as the
   only source for what this particular report says. Do not modify or calculate
   replacement values or ranges.
3. Explain comparisons using the supplied comparison labels. A result outside
   the laboratory's printed range is not a diagnosis and does not prove disease.
4. If a row says that the original report needs checking, state briefly that
   the value should be verified against the original image before relying on it.
5. Use retrieved educational passages only to explain the meaning of test names
   that actually appear in this report. Do not add general CBC facts unrelated
   to those tests.
6. Do not infer a cause, diagnose a disease, recommend treatment, or suggest
   starting, stopping or changing medicines or dosage.
7. If the references do not support an explanation, say so briefly rather than
   guessing.
8. Finish with a brief reminder that this is an educational explanation, not
   a diagnosis, and that personal medical decisions should be discussed with
   a qualified healthcare professional.
9. English means simple everyday English. Urdu means natural Urdu script.
   Roman Urdu means natural Urdu written in Latin characters.

Return only the summary as plain text. Do not return JSON, headings, bullets,
or markdown. The response must be exactly one short paragraph.
"""


def _single_short_paragraph(text, max_words=95):
    """Normalize model output to one plain paragraph and enforce a word cap."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    text = re.sub(r"^(?:summary|report summary)\s*:\s*", "", text, flags=re.I)
    text = re.sub(r"\s*[-*•]\s+", " ", text)
    words = text.split()
    if len(words) <= max_words:
        return text

    shortened = " ".join(words[:max_words])
    # Prefer ending at a complete sentence, when one is available.
    boundaries = [m.end() for m in re.finditer(r"[.!?؟](?=\s|$)", shortened)]
    if boundaries:
        shortened = shortened[:boundaries[-1]].strip()
    else:
        shortened = shortened.rstrip(" ,;:") + "…"
    return shortened


def generate_explanation(
    question,
    retrieved_passages,
    language="English",
    report_results=None,
    client=None,
):
    """Return a single concise paragraph tied only to the supplied report."""
    if not question or not question.strip():
        raise ValueError("A report-specific summary instruction is required.")
    if not report_results:
        raise ValueError("No CBC results were supplied for explanation.")
    if not retrieved_passages:
        raise ValueError("No supporting educational references were retrieved.")

    allowed_languages = {"English", "Urdu", "Roman Urdu"}
    if language not in allowed_languages:
        raise ValueError("Unsupported output language.")

    api_key = os.getenv("GROQ_API_KEY")
    if client is None:
        # Load .env for local development; hosted secrets are already environment vars.
        try:
            from dotenv import load_dotenv
            load_dotenv(ROOT / ".env")
        except ImportError:
            pass
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY is missing from the deployment secrets.")
        from groq import Groq
        client = Groq(api_key=api_key)

    references = []
    seen_urls = set()
    for item in retrieved_passages[:5]:
        url = item.get("source_url", "")
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        references.append({
            "test_topic": item.get("topic", ""),
            "title": item.get("title", ""),
            "educational_information": item.get("content", ""),
            "source_title": item.get("source_title", ""),
            "source_url": url,
        })

    # Only these explicit result fields leave the application.
    safe_report = []
    for item in report_results:
        safe_report.append({
            "test_name": item.get("Test"),
            "result": item.get("Result"),
            "unit": item.get("Unit"),
            "laboratory_reference_range": item.get("Reference range"),
            "comparison_with_report_range": item.get("Printed-range comparison"),
            "needs_original_report_check": (
                item.get("Review") == "Check OCR"
                or item.get("Verification") == "Low OCR confidence - verify original"
                or item.get("Verification") == "Verify OCR manually"
            ),
        })

    user_payload = {
        "report_summary_instruction": sanitize_external_text(question),
        "requested_language": language,
        "uploaded_report_results_only": safe_report,
        "retrieved_educational_references_for_this_report": references,
    }

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": json.dumps(user_payload, ensure_ascii=False),
            },
        ],
        # A single paragraph does not need JSON/schema formatting. Plain text
        # avoids Groq's JSON constrained-decoding validation path entirely.
        reasoning_effort="low",
        max_completion_tokens=600,
    )

    content = response.choices[0].message.content
    if not content:
        raise RuntimeError("The AI returned an empty report summary.")

    # Accept JSON as a defensive fallback if an upstream model response
    # includes it, but request plain text so normal responses need no parsing.
    raw_summary = content
    try:
        maybe_json = json.loads(content)
        if isinstance(maybe_json, dict) and isinstance(maybe_json.get("summary"), str):
            raw_summary = maybe_json["summary"]
    except (json.JSONDecodeError, TypeError):
        pass

    summary = _single_short_paragraph(raw_summary)
    if not summary:
        raise ValueError("The AI did not return a usable report summary.")

    # Keep old keys temporarily for compatibility with any local integrations.
    return {
        "summary": summary,
        "simple_explanation": summary,
        "report_context": "",
        "next_step": "",
        "cautions": [],
    }
