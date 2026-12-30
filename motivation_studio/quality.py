"""Deterministic editorial and evidence-screening checks for narration drafts.

These checks help compare candidate scripts. They do not establish that a story is
factually true; source review by a person remains mandatory.
"""

from __future__ import annotations

import re
from typing import Any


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
    "a testament to",
    "unbreakable spirit",
    "defied all odds",
    "added a historic chapter",
    "a historic chapter",
    "the journey proves",
    "set a new benchmark",
    "an inspiration to millions",
    "this shows that anything",
    "proof that you can",
)

_GENERIC_OPENERS = (
    "imagine",
    "have you ever",
    "what if i told you",
    "a reminder that",
    "in a world where",
    "one day",
)

_GENERIC_ENDINGS = (
    "never give up",
    "anything is possible",
    "believe in yourself",
    "the power of determination",
    "set a new benchmark",
    "an inspiration to millions",
    "the sky is the limit",
    "her journey proves",
    "his journey proves",
)

_OVERWRITTEN_PHRASES = (
    "sprawled on the tracks",
    "the train took her leg",
    "the train that threw her also took her",
    "undeterred",
    "forged her stamina",
    "honed her technique",
    "sharpened her technique",
    "rigorous regimen",
    "climbing drills",
    "altitude conditioning",
    "the world turned to pain",
    "her world turning to pain",
    "indomitable spirit",
    "lion-hearted",
    "historic chapter",
    "set a new benchmark",
)

# These are broad narrative cues, not a rigid formula. They are currently used for
# English scoring only; Malayalam candidates receive a neutral structure estimate.
_STORY_BEAT_PATTERNS = {
    "challenge": re.compile(
        r"\b(accident|injur\w*|lost|pushed|thrown|illness|diagnos\w*|setback|"
        r"rejected|failed|failure|poverty|obstacle|crisis|surviv\w*|attack|"
        r"displaced|war|prison|recovery|recovering|challenge)\b",
        re.IGNORECASE,
    ),
    "decision_or_turning_point": re.compile(
        r"\b(decid\w*|chose|choose|choice|goal|aim\w*|set out|committed|"
        r"resolved|wanted to|dream\w* of|made a decision)\b",
        re.IGNORECASE,
    ),
    "preparation_or_action": re.compile(
        r"\b(train\w*|prepar\w*|practi[cs]\w*|stud\w*|course|build\w*|"
        r"work\w*|learn\w*|rehears\w*|climb\w*|develop\w*|competed|"
        r"enrolled|founded|created|launched|wrote|designed|saved|organised|organized)\b",
        re.IGNORECASE,
    ),
    "documented_outcome": re.compile(
        r"\b(reach\w*|summit\w*|won|award\w*|became|achiev\w*|completed|"
        r"record\w*|published|graduated|created|founded|launched|earned|"
        r"finished|qualified|succeeded)\b",
        re.IGNORECASE,
    ),
}

_NUMBER_PATTERN = re.compile(r"(?<![A-Za-z])\d{1,3}(?:,\d{3})+(?:\.\d+)?|(?<![A-Za-z])\d+(?:\.\d+)?(?![A-Za-z])")
_PROPER_NAME_PATTERN = re.compile(
    r"\b(?:[A-Z][A-Za-zÀ-ÖØ-öø-ÿ'’&-]*|[A-Z]{2,})"
    r"(?:\s+(?:(?:of|the|and)\s+)?"
    r"(?:[A-Z][A-Za-zÀ-ÖØ-öø-ÿ'’&-]*|[A-Z]{2,})){1,5}\b"
)
_ACRONYM_PATTERN = re.compile(r"\b[A-Z]{2,6}\b")
_SENTENCE_PATTERN = re.compile(r"(?<=[.!?])\s+")
_WORD_PATTERN = re.compile(r"\b[\w’'-]+\b", re.UNICODE)

_STOP_WORDS = {
    "about", "above", "after", "again", "against", "also", "among", "and",
    "are", "around", "because", "been", "before", "being", "below", "between",
    "both", "but", "came", "can", "could", "did", "does", "doing", "down",
    "during", "each", "even", "ever", "every", "from", "had", "has", "have",
    "here", "hers", "him", "his", "how", "into", "itself", "just", "less",
    "many", "more", "most", "much", "must", "near", "only", "other", "over",
    "same", "she", "should", "since", "some", "such", "than", "that", "the",
    "their", "them", "then", "there", "these", "they", "this", "those", "through",
    "under", "until", "very", "was", "were", "what", "when", "where", "which",
    "while", "who", "will", "with", "would", "year", "years", "from", "after",
    "before", "into", "onto", "over", "during", "while", "herself", "himself",
}


def reject_placeholder_evidence(value: str, field: str) -> None:
    """Reject obvious starter-template placeholders in story evidence fields."""
    lowered = value.casefold()
    if any(marker in lowered for marker in _PLACEHOLDER_MARKERS):
        raise NarrationQualityError(
            f"Evidence field '{field}' still contains a template placeholder. "
            "Replace it with researched information before generating a script."
        )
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
    """Count words approximately for narration timing."""
    if language == "english":
        return len(_WORD_PATTERN.findall(script))
    return len([word for word in script.split() if word.strip()])


def style_flags(script: str) -> list[str]:
    """Return known cliches and over-written phrases found in a script."""
    lowered = script.casefold()
    return sorted(
        {
            phrase
            for phrase in (*_GENERIC_PHRASES, *_OVERWRITTEN_PHRASES)
            if phrase in lowered
        }
    )


def style_flag_count(script: str) -> int:
    """Count known style flags (retained for V3 test/backwards compatibility)."""
    return len(style_flags(script))


def quality_warnings(
    script: str, language: str, target_seconds: int = 45
) -> list[str]:
    """Return editorial warnings; this does not verify historical facts."""
    lowered = script.casefold()
    warnings: list[str] = []
    if any(lowered.startswith(opener) for opener in _GENERIC_OPENERS):
        warnings.append(
            "The opening may sound generic; consider starting with a specific story detail."
        )

    generic = [phrase for phrase in _GENERIC_PHRASES if phrase in lowered]
    if generic:
        warnings.append(
            "Consider replacing generic motivational wording: " + ", ".join(generic) + "."
        )

    overwritten = [phrase for phrase in _OVERWRITTEN_PHRASES if phrase in lowered]
    if overwritten:
        warnings.append(
            "Possible over-written or unsupported phrasing; review against the evidence: "
            + ", ".join(overwritten)
            + "."
        )

    if language == "english":
        words = narration_word_count(script, language)
        acceptable_ranges = {30: (50, 85), 45: (75, 125), 60: (100, 155)}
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


def _number_values(text: str) -> set[str]:
    values: set[str] = set()
    for match in _NUMBER_PATTERN.findall(text or ""):
        try:
            number = float(match.replace(",", ""))
            values.add(str(int(number)) if number.is_integer() else str(number))
        except ValueError:
            continue
    return values


def _normalise_text(text: str) -> str:
    return re.sub(r"[^\w]+", " ", (text or "").casefold(), flags=re.UNICODE).strip()


def _proper_name_candidates(script: str) -> set[str]:
    """Find likely multiword proper names and acronyms without an NLP dependency."""
    found = set(_PROPER_NAME_PATTERN.findall(script or ""))
    found.update(_ACRONYM_PATTERN.findall(script or ""))

    # Sentence starters can be capitalised without being names. Check their suffixes
    # as candidates, but do not flag the starter itself as an entity.
    starters = {
        "after", "although", "and", "as", "at", "before", "but", "during",
        "following", "he", "her", "here", "his", "in", "it", "later", "meanwhile",
        "on", "once", "she", "since", "the", "then", "there", "this", "to", "when",
        "while",
    }
    candidates: set[str] = set()
    for name in found:
        pieces = name.split()
        if pieces and pieces[0].casefold() in starters and len(pieces) > 2:
            candidates.add(" ".join(pieces[1:]))
        else:
            candidates.add(name)
    return {item.strip() for item in candidates if item.strip()}


def screen_claim_alignment(script: str, evidence: dict[str, Any]) -> dict[str, Any]:
    """Flag numbers and likely proper names not found in the evidence notes.

    This is a lexical screen, not semantic fact-checking. Paraphrased or implied
    claims can still be wrong without being caught here.
    """
    fact_text = " ".join(
        [str(evidence.get("topic", "")), str(evidence.get("person", ""))]
        + [str(item.get("text", "")) for item in evidence.get("facts", [])]
    )
    metadata_text = " ".join(
        str(value)
        for source in evidence.get("sources", [])
        for value in (source.get("title", ""), source.get("publisher", ""))
    )
    allowed_text = _normalise_text(fact_text + " " + metadata_text)

    evidence_numbers = _number_values(fact_text)
    script_numbers = _number_values(script)
    unsupported_numbers = sorted(script_numbers - evidence_numbers, key=lambda value: float(value))

    unmatched_names: list[str] = []
    seen: set[str] = set()
    for name in sorted(_proper_name_candidates(script)):
        normalised = _normalise_text(name)
        if not normalised or normalised in seen:
            continue
        seen.add(normalised)
        if not re.search(rf"\b{re.escape(normalised)}\b", allowed_text):
            unmatched_names.append(name)

    # User-authored constraints capture high-risk relation errors that simple
    # number/name matching cannot detect (for example, claiming that a train stopped
    # when the sources do not establish that sequence).
    lowered_script = re.sub(r"\s+", " ", (script or "").casefold()).strip()
    restricted_claims: list[dict[str, Any]] = []
    for constraint in evidence.get("claim_constraints", []):
        matched = [
            phrase for phrase in constraint.get("forbidden_phrases", [])
            if re.sub(r"\s+", " ", phrase.casefold()).strip() in lowered_script
        ]
        if matched:
            restricted_claims.append({
                "constraint_id": constraint.get("id", ""),
                "matched_phrases": matched,
                "reason": constraint.get("reason", "Review this claim against its sources."),
                "severity": constraint.get("severity", "high"),
                "source_ids": constraint.get("source_ids", []),
            })

    warnings: list[str] = []
    if unsupported_numbers:
        warnings.append(
            "Possible unsupported numeric details not present in the fact notes: "
            + ", ".join(unsupported_numbers)
            + ". Check dates, measurements, durations, and quantities against the sources."
        )
    if unmatched_names:
        warnings.append(
            "Possible proper-name mismatches or unsupported names: "
            + ", ".join(unmatched_names)
            + ". Check spelling and identity against the evidence pack."
        )
    if restricted_claims:
        warnings.append(
            "The script contains wording explicitly restricted by the evidence pack: "
            + ", ".join(
                f"{item['constraint_id']} ({', '.join(item['matched_phrases'])})"
                for item in restricted_claims
            )
            + ". Review the event sequence and source wording."
        )

    return {
        "unsupported_numeric_values": unsupported_numbers,
        "unmatched_named_entities": unmatched_names,
        "restricted_claims": restricted_claims,
        "critical_restricted_claims": [
            item for item in restricted_claims if item.get("severity") == "high"
        ],
        "warnings": warnings,
        "screen_type": (
            "lexical number/name matching plus explicit evidence-pack phrase constraints; "
            "not semantic fact verification"
        ),
    }


def _sentences(script: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_PATTERN.split(script.strip()) if part.strip()]


def _content_tokens(text: str) -> set[str]:
    return {
        token.casefold()
        for token in _WORD_PATTERN.findall(text or "")
        if len(token) >= 4 and token.casefold() not in _STOP_WORDS and not token.isdigit()
    }


def evaluate_narration(
    script: str,
    evidence: dict[str, Any],
    *,
    language: str = "english",
    target_seconds: int = 45,
) -> dict[str, Any]:
    """Score a candidate for comparison and return transparent heuristic reasons."""
    sentences = _sentences(script)
    words = narration_word_count(script, language)
    flags = style_flags(script)
    warnings = quality_warnings(script, language, target_seconds)
    alignment = screen_claim_alignment(script, evidence)
    warnings.extend(alignment["warnings"])

    # 1) Story progression: challenge, turning point, action/preparation, outcome.
    if language == "english":
        beats = {
            name: bool(pattern.search(script))
            for name, pattern in _STORY_BEAT_PATTERNS.items()
        }
        story_arc_score = round(25 * sum(beats.values()) / len(beats), 1)
    else:
        beats = {
            "challenge": None,
            "decision_or_turning_point": None,
            "preparation_or_action": None,
            "documented_outcome": None,
        }
        story_arc_score = 22.5
        warnings.append(
            "Story-arc keyword scoring is English-only; review Malayalam structure manually."
        )

    # 2) Opening specificity: does the opening connect to a person or evidence detail?
    first_sentence = sentences[0] if sentences else script
    first_lower = first_sentence.casefold()
    is_generic_opening = any(first_lower.startswith(item) for item in _GENERIC_OPENERS)
    person = str(evidence.get("person", "")).strip().casefold()
    fact_tokens = _content_tokens(
        " ".join(str(item.get("text", "")) for item in evidence.get("facts", []))
    )
    opening_tokens = _content_tokens(first_sentence)
    overlap = len(opening_tokens & fact_tokens)
    name_in_opening = bool(person and person in first_lower)
    if is_generic_opening:
        opening_score = 0.0
    elif name_in_opening or overlap >= 3:
        opening_score = 15.0
    elif overlap >= 1:
        opening_score = 10.0
    else:
        opening_score = 6.0

    # 3) Speakability: average and maximum sentence length.
    sentence_word_counts = [narration_word_count(sentence, language) for sentence in sentences]
    average_sentence_words = (
        sum(sentence_word_counts) / len(sentence_word_counts) if sentence_word_counts else words
    )
    longest_sentence_words = max(sentence_word_counts, default=words)
    speakability_score = 15.0
    if not 4 <= len(sentences) <= 9:
        speakability_score -= 2.0
    if average_sentence_words > 22:
        speakability_score -= min(7.0, (average_sentence_words - 22) * 0.8)
    elif average_sentence_words < 7 and len(sentences) > 2:
        speakability_score -= 3.0
    if longest_sentence_words > 30:
        speakability_score -= min(5.0, (longest_sentence_words - 30) * 0.5)
    speakability_score = round(max(0.0, speakability_score), 1)

    # 4) Style: penalise known cliches and over-written stock language.
    style_score = max(0.0, round(15.0 - 2.5 * len(flags), 1))

    # 5) Ending: reward a concrete payoff; penalise a stock slogan.
    last_sentence = sentences[-1].casefold() if sentences else script.casefold()
    if any(phrase in last_sentence for phrase in _GENERIC_ENDINGS):
        ending_score = 0.0
    else:
        ending_tokens = _content_tokens(last_sentence)
        ending_overlap = len(ending_tokens & fact_tokens)
        if _STORY_BEAT_PATTERNS["documented_outcome"].search(last_sentence):
            ending_score = 10.0
        elif ending_overlap >= 2:
            ending_score = 9.0
        elif ending_overlap == 1:
            ending_score = 7.0
        else:
            ending_score = 5.0

    # 6) Timing: wide range is deliberately used; actual TTS duration is checked later.
    if language == "english":
        ideal_ranges = {30: (60, 75), 45: (90, 110), 60: (120, 140)}
        broad_ranges = {30: (50, 85), 45: (75, 125), 60: (100, 155)}
        ideal_low, ideal_high = ideal_ranges[target_seconds]
        broad_low, broad_high = broad_ranges[target_seconds]
        if ideal_low <= words <= ideal_high:
            timing_score = 10.0
        elif broad_low <= words <= broad_high:
            timing_score = 7.0
        else:
            timing_score = 3.0
    else:
        ideal_ranges = {30: (40, 55), 45: (60, 85), 60: (80, 110)}
        low, high = ideal_ranges[target_seconds]
        timing_score = 10.0 if low <= words <= high else 6.0

    # 7) Evidence screen: an unmatched numeral/name is a review flag, not proof of error.
    alignment_flags = (
        len(alignment["unsupported_numeric_values"])
        + len(alignment["unmatched_named_entities"])
        + (2 * len(alignment.get("critical_restricted_claims", [])))
        + len([
            item for item in alignment.get("restricted_claims", [])
            if item.get("severity") != "high"
        ])
    )
    evidence_score = max(0.0, round(10.0 - 3.0 * alignment_flags, 1))

    breakdown = {
        "story_arc": {
            "score": story_arc_score,
            "max": 25,
            "beats_detected": beats,
        },
        "opening_specificity": {"score": opening_score, "max": 15},
        "spoken_clarity": {
            "score": speakability_score,
            "max": 15,
            "sentence_count": len(sentences),
            "average_sentence_words": round(average_sentence_words, 1),
            "longest_sentence_words": longest_sentence_words,
        },
        "channel_style": {"score": style_score, "max": 15, "flags": flags},
        "ending_payoff": {"score": ending_score, "max": 10},
        "duration_fit": {"score": timing_score, "max": 10, "word_count": words},
        "evidence_screen": {"score": evidence_score, "max": 10, **alignment},
    }
    overall = round(sum(item["score"] for item in breakdown.values()), 1)

    return {
        "score": overall,
        "score_max": 100,
        "breakdown": breakdown,
        "warnings": list(dict.fromkeys(warnings)),
        "requires_human_fact_review": True,
    }
