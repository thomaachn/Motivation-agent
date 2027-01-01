"""Speech direction planning and SSML generation for Motivation Studio.

The approved narration is immutable in this module. The language model returns
only delivery metadata indexed by sentence; the exact sentence text is copied
from the source script by Python.
"""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

SSML_NS = "http://www.w3.org/2001/10/synthesis"
MSTTS_NS = "https://www.w3.org/2001/mstts"
XML_NS = "http://www.w3.org/XML/1998/namespace"
ET.register_namespace("", SSML_NS)
ET.register_namespace("mstts", MSTTS_NS)

ALLOWED_INTENTS = {
    "serious",
    "reflective",
    "determined",
    "factual",
    "achievement",
    "neutral",
}

# These are documented named styles for these specific standard en-IN voices.
# Other voices still receive generic SSML prosody and pauses, not invented styles.
VOICE_STYLE_SUPPORT: dict[str, set[str]] = {
    "en-IN-PrabhatNeural": set(),
    "en-IN-NeerjaNeural": {"empathetic", "newscast", "cheerful"},
}
INTENT_STYLE_MAP = {
    "reflective": "empathetic",
    "serious": "newscast",
    "factual": "newscast",
}


@dataclass(frozen=True)
class Sentence:
    index: int
    text: str


@dataclass(frozen=True)
class SegmentDirection:
    index: int
    intent: str
    delivery_note: str
    rate_delta_pct: int
    pitch_delta_st: float
    pause_before_ms: int
    focus_words: tuple[str, ...] = ()


class SpeechPlanError(ValueError):
    """Raised when a generated speech plan is incomplete or unsafe."""


def split_sentences(script: str) -> list[Sentence]:
    """Split a narration into sentences without asking the model to rewrite text."""
    text = (script or "").strip()
    if not text:
        raise SpeechPlanError("Narration is empty")

    # Keep punctuation attached. Paragraph breaks are also boundaries.
    chunks = re.split(r"(?<=[.!?])\s+|\n+", text)
    parts = [chunk.strip() for chunk in chunks if chunk and chunk.strip()]
    if not parts:
        raise SpeechPlanError("No sentences found in narration")
    return [Sentence(index=i + 1, text=part) for i, part in enumerate(parts)]


def _parse_json_response(response: str) -> dict[str, Any]:
    raw = (response or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end <= start:
            raise SpeechPlanError("Speech Director did not return valid JSON")
        try:
            value = json.loads(raw[start : end + 1])
        except json.JSONDecodeError as exc:
            raise SpeechPlanError(f"Speech Director returned malformed JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise SpeechPlanError("Speech Director response must be a JSON object")
    return value


def build_speech_director_prompt(
    sentences: Iterable[Sentence], *, locale: str = "en-IN", profile: str = "documentary-storytelling"
) -> str:
    numbered = "\n".join(f'{s.index}. {s.text}' for s in sentences)
    return f"""You are the Speech Director for a short-form real-life documentary narration.

Task: infer the communicative intent of each numbered sentence and provide restrained, actionable voice-delivery directions. This is NOT a rewriting task. Do not write, paraphrase, shorten, expand, reorder, or correct any sentence. Return directions by sentence index only.

Channel profile: {profile}
Language/locale: {locale}
Desired sound: natural Indian-English documentary narration; clear, sincere, emotionally intelligent, not theatrical, not a movie-trailer performance.

Allowed intent values: serious, reflective, determined, factual, achievement, neutral.
Allowed values:
- rate_delta_pct: integer from -10 to +5 (negative is slower; use 0 for normal)
- pitch_delta_st: number from -1.5 to +1.5 (small changes only)
- pause_before_ms: integer from 0 to 700
- delivery_note: short practical direction, maximum 120 characters
- focus_words: array of 0-2 exact words from that sentence; use only when a word deserves natural emphasis. Never invent a word.

Conservative directing rules:
- Use pauses to clarify a turning point or transition, not after every sentence.
- Keep factual passages steady and easy to understand.
- Use reflective delivery for recovery/decision moments.
- Use determined delivery for purposeful action.
- Let achievements sound earned and confident, not celebratory or shouted.
- Do not infer feelings, inner thoughts, or events not stated in the sentence.
- Do not make large pitch/rate changes. Natural delivery is the goal.

Also return a pronunciation_watchlist containing only exact expressions from the supplied sentences that may need a pronunciation audition (proper names, organisations, places, acronyms, or unusual terms). Do not invent phonetic spellings or IPA.

Return ONLY JSON in this shape:
{{"segments":[{{"index":1,"intent":"serious","delivery_note":"Measured, clear opening.","rate_delta_pct":-2,"pitch_delta_st":0.0,"pause_before_ms":120,"focus_words":["2011"]}}],"pronunciation_watchlist":["Arunima Sinha","AIIMS"]}}

Sentences:
{numbered}
"""


def validate_directions(
    sentences: list[Sentence], response: str | dict[str, Any]
) -> list[SegmentDirection]:
    payload = _parse_json_response(response) if isinstance(response, str) else response
    raw_segments = payload.get("segments")
    if not isinstance(raw_segments, list):
        raise SpeechPlanError("Speech Director response is missing a segments array")

    by_index: dict[int, dict[str, Any]] = {}
    for item in raw_segments:
        if not isinstance(item, dict):
            raise SpeechPlanError("Each speech direction must be an object")
        try:
            index = int(item.get("index"))
        except (TypeError, ValueError):
            raise SpeechPlanError("Each speech direction needs an integer index")
        if index in by_index:
            raise SpeechPlanError(f"Duplicate speech direction for sentence {index}")
        by_index[index] = item

    expected = {sentence.index for sentence in sentences}
    if set(by_index) != expected:
        missing = sorted(expected - set(by_index))
        extra = sorted(set(by_index) - expected)
        raise SpeechPlanError(f"Speech directions do not match sentence list; missing={missing}, extra={extra}")

    validated: list[SegmentDirection] = []
    for sentence in sentences:
        item = by_index[sentence.index]
        intent = str(item.get("intent", "neutral")).strip().lower()
        if intent not in ALLOWED_INTENTS:
            intent = "neutral"
        delivery_note = str(item.get("delivery_note", "")).strip()[:120]
        try:
            rate = int(item.get("rate_delta_pct", 0))
        except (TypeError, ValueError):
            rate = 0
        rate = max(-10, min(5, rate))
        try:
            pitch = float(item.get("pitch_delta_st", 0.0))
        except (TypeError, ValueError):
            pitch = 0.0
        pitch = max(-1.5, min(1.5, pitch))
        try:
            pause = int(item.get("pause_before_ms", 0))
        except (TypeError, ValueError):
            pause = 0
        pause = max(0, min(700, pause))

        focus_words_raw = item.get("focus_words", [])
        if not isinstance(focus_words_raw, list):
            focus_words_raw = []
        sentence_words = {w.casefold() for w in re.findall(r"[\w'-]+", sentence.text)}
        focus_words = tuple(
            word for word in focus_words_raw
            if isinstance(word, str) and word.casefold() in sentence_words
        )[:2]
        validated.append(
            SegmentDirection(
                index=sentence.index,
                intent=intent,
                delivery_note=delivery_note,
                rate_delta_pct=rate,
                pitch_delta_st=pitch,
                pause_before_ms=pause,
                focus_words=focus_words,
            )
        )
    return validated


def create_speech_plan(
    script: str,
    llm_generate: Callable[[str], str],
    *,
    locale: str = "en-IN",
    profile: str = "documentary-storytelling",
) -> dict[str, Any]:
    sentences = split_sentences(script)
    prompt = build_speech_director_prompt(sentences, locale=locale, profile=profile)
    response = llm_generate(prompt)
    payload = _parse_json_response(response)
    directions = validate_directions(sentences, payload)
    watchlist_raw = payload.get("pronunciation_watchlist", [])
    if not isinstance(watchlist_raw, list):
        watchlist_raw = []
    watchlist = []
    for item in watchlist_raw:
        if isinstance(item, str):
            phrase = item.strip()
            if phrase and phrase.casefold() in script.casefold() and phrase not in watchlist:
                watchlist.append(phrase)
    return {
        "schema_version": 1,
        "profile": profile,
        "locale": locale,
        "source_script": script.strip(),
        "segments": [
            {"text": sentence.text, **asdict(direction)}
            for sentence, direction in zip(sentences, directions)
        ],
        "pronunciation_watchlist": watchlist,
        "human_review_required": True,
        "notes": [
            "Speech direction is metadata; source_script is not rewritten.",
            "Named emotional styles are applied only when the selected voice documents support them.",
            "Pronunciation aliases/IPA must be reviewed by a human before use.",
        ],
    }


def load_pronunciation_dictionary(path: str | Path | None) -> list[dict[str, str]]:
    if not path:
        return []
    source = Path(path)
    if not source.exists():
        return []
    data = json.loads(source.read_text(encoding="utf-8-sig"))
    entries = data.get("entries", []) if isinstance(data, dict) else []
    if not isinstance(entries, list):
        raise SpeechPlanError("Pronunciation dictionary 'entries' must be a list")
    cleaned = []
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        written = str(entry.get("written", "")).strip()
        alias = str(entry.get("alias", "")).strip()
        ipa = str(entry.get("ipa", "")).strip()
        if not written or (bool(alias) == bool(ipa)):
            # Require exactly one of alias or IPA; ignore blank template rows.
            continue
        key = written.casefold()
        if key in seen:
            raise SpeechPlanError(f"Duplicate pronunciation dictionary entry: {written}")
        seen.add(key)
        cleaned.append({"written": written, "alias": alias, "ipa": ipa})
    return cleaned


def _append_text_with_pronunciations(
    parent: ET.Element,
    text: str,
    entries: list[dict[str, str]],
    focus_words: list[str] | tuple[str, ...] = (),
) -> None:
    """Append text while applying optional pronunciations and moderate emphasis.

    Text outside the SSML tags is retained verbatim. A pronunciation entry may
    wrap the written form in ``sub`` (alias) or ``phoneme`` (IPA); focus words
    receive a moderate emphasis tag. When both apply, emphasis wraps the
    pronunciation element.
    """
    candidates: list[tuple[str, str, dict[str, str] | None]] = []
    for entry in entries:
        candidates.append((entry["written"], "pronunciation", entry))
    for word in focus_words:
        if isinstance(word, str) and word.strip():
            candidates.append((word.strip(), "focus", None))
    if not candidates:
        parent.text = text
        return

    # Prefer longer phrases. For identical spans, a pronunciation entry wins;
    # the focus wrapper is then applied around it.
    candidates.sort(key=lambda item: (len(item[0]), item[1] == "pronunciation"), reverse=True)
    alternatives = "|".join(re.escape(item[0]) for item in candidates)
    pattern = re.compile(r"(?<![\w])(" + alternatives + r")(?![\w])", re.IGNORECASE)
    lookup: dict[str, tuple[str, dict[str, str] | None]] = {}
    for written, kind, entry in candidates:
        lookup.setdefault(written.casefold(), (kind, entry))

    cursor = 0
    last_node: ET.Element | None = None
    for match in pattern.finditer(text):
        preceding = text[cursor : match.start()]
        if last_node is None:
            parent.text = (parent.text or "") + preceding
        else:
            last_node.tail = (last_node.tail or "") + preceding

        kind, entry = lookup[match.group(0).casefold()]
        focus_match = any(match.group(0).casefold() == word.casefold() for word in focus_words)
        container = parent
        if focus_match:
            container = ET.SubElement(parent, f"{{{SSML_NS}}}emphasis", {"level": "moderate"})

        if kind == "pronunciation" and entry:
            if entry["ipa"]:
                node = ET.SubElement(container, f"{{{SSML_NS}}}phoneme", {"alphabet": "ipa", "ph": entry["ipa"]})
            else:
                node = ET.SubElement(container, f"{{{SSML_NS}}}sub", {"alias": entry["alias"]})
            node.text = match.group(0)
            last_node = container if focus_match else node
        else:
            node = ET.SubElement(container, f"{{{SSML_NS}}}emphasis", {"level": "moderate"}) if False else container
            node.text = (node.text or "") + match.group(0)
            last_node = node
        cursor = match.end()

    remainder = text[cursor:]
    if last_node is None:
        parent.text = text
    else:
        last_node.tail = (last_node.tail or "") + remainder


def build_ssml(
    plan: dict[str, Any],
    *,
    voice_name: str = "en-IN-PrabhatNeural",
    locale: str | None = None,
    pronunciation_entries: list[dict[str, str]] | None = None,
    apply_named_styles: bool = True,
) -> tuple[str, list[str]]:
    """Build conservative SSML. Returns (ssml, warnings)."""
    source_script = str(plan.get("source_script", "")).strip()
    segments = plan.get("segments", [])
    if not source_script or not isinstance(segments, list) or not segments:
        raise SpeechPlanError("Speech plan is missing source_script or segments")
    segment_texts = [str(seg.get("text", "")).strip() for seg in segments]
    if any(not text for text in segment_texts):
        raise SpeechPlanError("Speech plan contains an empty segment")
    normalise = lambda value: re.sub(r"\s+", " ", value).strip()
    if normalise(" ".join(segment_texts)) != normalise(source_script):
        raise SpeechPlanError("Segment text does not reconstruct the original narration; refusing to synthesize altered text")

    warnings: list[str] = []
    supported_styles = VOICE_STYLE_SUPPORT.get(voice_name, set())
    if apply_named_styles and not supported_styles:
        warnings.append(
            f"{voice_name} has no documented named emotional styles in the current voice table; using rate, pitch and pauses only."
        )

    root = ET.Element(
        f"{{{SSML_NS}}}speak",
        {
            "version": "1.0",
            f"{{{XML_NS}}}lang": locale or plan.get("locale", "en-IN"),
        },
    )
    voice = ET.SubElement(root, f"{{{SSML_NS}}}voice", {"name": voice_name})
    entries = pronunciation_entries or []

    for segment in segments:
        text = str(segment.get("text", "")).strip()
        if not text:
            continue
        pause_ms = max(0, min(700, int(segment.get("pause_before_ms", 0))))
        if pause_ms:
            ET.SubElement(voice, f"{{{SSML_NS}}}break", {"time": f"{pause_ms}ms"})

        container = voice
        intent = str(segment.get("intent", "neutral")).lower()
        requested_style = INTENT_STYLE_MAP.get(intent)
        if apply_named_styles and requested_style and requested_style in supported_styles:
            container = ET.SubElement(
                voice,
                f"{{{MSTTS_NS}}}express-as",
                {"style": requested_style},
            )

        try:
            rate_delta = max(-10, min(5, int(segment.get("rate_delta_pct", 0))))
        except (TypeError, ValueError):
            rate_delta = 0
        try:
            pitch_delta = max(-1.5, min(1.5, float(segment.get("pitch_delta_st", 0.0))))
        except (TypeError, ValueError):
            pitch_delta = 0.0

        prosody_attrs: dict[str, str] = {}
        if rate_delta:
            prosody_attrs["rate"] = f"{rate_delta:+d}%"
        if abs(pitch_delta) > 0.01:
            prosody_attrs["pitch"] = f"{pitch_delta:+g}st"
        text_parent = (
            ET.SubElement(container, f"{{{SSML_NS}}}prosody", prosody_attrs)
            if prosody_attrs else container
        )
        focus_words = segment.get("focus_words", [])
        if not isinstance(focus_words, (list, tuple)):
            focus_words = []
        _append_text_with_pronunciations(text_parent, text, entries, focus_words)

    xml = ET.tostring(root, encoding="unicode", xml_declaration=False)
    return xml, warnings


def write_json(path: str | Path, data: dict[str, Any]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
