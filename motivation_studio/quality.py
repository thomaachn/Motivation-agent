"""Guardrails for generated motivational narration."""

from __future__ import annotations

import re


class NarrationQualityError(ValueError):
    """Raised when an LLM response is not a usable narration draft."""


_REFUSAL_MARKERS = (
    "i'm sorry, but the information provided",
    "i am sorry, but the information provided",
    "i cannot create an accurate narration",
    "i can't create an accurate narration",
    "if you can share the actual facts",
    "please provide more information about the person",
)

_PLACEHOLDER_MARKERS = (
    "[person or subject]",
    "[full name",
    "[one concise",
    "[a second verified",
    "[a verified turning point",
    "[source title",
    "[publisher or organization",
    "[yyyy-mm-dd",
    "[optional context",
)

_GENERIC_PHRASES = (
    "against all odds",
    "never give up",
    "anything is possible",
    "believe in yourself",
    "the power of determination",
    "nothing is impossible",
    "dreams do come true",
    "imagine being",
    "have you ever wondered",
)

_GENERIC_OPENERS = (
    "imagine",
    "have you ever",
    "what if i told you",
    "a reminder that",
    "in a world where",
)


def reject_placeholder_evidence(value: str, field: str) -> None:
    """Reject obvious starter-template placeholders in story evidence fields."""
    lowered = value.casefold()
    if any(marker in lowered for marker in _PLACEHOLDER_MARKERS):
        raise NarrationQualityError(
            f"Evidence field '{field}' still contains a template placeholder. "
            "Replace it with researched information before generating a script."
        )
    # A whole field wrapped in square brackets is almost always an unfilled template.
    if re.fullmatch(r"\s*\[[^\]]{2,160}\]\s*", value):
        raise NarrationQualityError(
            f"Evidence field '{field}' appears to be an unfilled template placeholder."
        )


def validate_generated_script(script: str, *, stage: str) -> str:
    """Return cleaned narration or fail on refusals, placeholders, or empty output."""
    cleaned = re.sub(r"\s+", " ", (script or "")).strip()
    if not cleaned:
        raise NarrationQualityError(f"The {stage} stage returned an empty script.")

    lowered = cleaned.casefold()
    marker = next((item for item in _REFUSAL_MARKERS if item in lowered), None)
    if marker:
        raise NarrationQualityError(
            f"The {stage} stage returned an AI refusal instead of narration. "
            "Check that the evidence pack contains researched facts, not placeholders."
        )
    if any(marker in lowered for marker in _PLACEHOLDER_MARKERS):
        raise NarrationQualityError(
            f"The {stage} stage returned template placeholders instead of finished narration."
        )
    if len(cleaned) < 80:
        raise NarrationQualityError(
            f"The {stage} stage returned only {len(cleaned)} characters; expected a complete narration."
        )
    return cleaned


def narration_word_count(script: str, language: str) -> int:
    """Count whitespace-delimited words for an approximate narration-length check."""
    if language == "english":
        return len(re.findall(r"\b[\w’'-]+\b", script, flags=re.UNICODE))
    return len([word for word in script.split() if word.strip()])


def quality_warnings(
    script: str, language: str, target_seconds: int = 45
) -> list[str]:
    """Return editorial flags for human review; these are not factual verification."""
    lowered = script.casefold()
    warnings: list[str] = []
    if any(lowered.startswith(opener) for opener in _GENERIC_OPENERS):
        warnings.append("The opening may sound generic; consider starting with a specific story detail.")
    found_phrases = [phrase for phrase in _GENERIC_PHRASES if phrase in lowered]
    if found_phrases:
        warnings.append(
            "Consider replacing generic motivational wording: " + ", ".join(found_phrases) + "."
        )
    if language == "english":
        words = narration_word_count(script, language)
        # Broad guard bands around the requested word targets. Speech rate varies
        # by narrator, so these are review prompts rather than hard failures.
        acceptable_ranges = {
            30: (50, 85),
            45: (75, 125),
            60: (100, 155),
        }
        lower, upper = acceptable_ranges[target_seconds]
        if words < lower:
            warnings.append(
                f"The narration is short ({words} words) for {target_seconds} seconds; "
                "check whether pauses and delivery pace still fit the target."
            )
        elif words > upper:
            warnings.append(
                f"The narration is long ({words} words) for {target_seconds} seconds; "
                "consider trimming it or checking spoken timing before rendering."
            )
    return warnings
