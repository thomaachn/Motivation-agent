"""Readable short-form caption formatting from Edge TTS boundary cues.

Edge TTS WordBoundary events are not guaranteed to contain one whitespace-delimited
word. Some events contain a phrase (for example, ``"In 2011"``, ``"21 May 2013"`
or ``"10:55 am"``). This formatter aligns the *sequence* of tokens from those
phrase/word cues against the supplied script, while retaining each original cue's
time interval as an atomic unit. It never invents intra-cue word timings.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from html import unescape
from typing import Iterable, Optional


@dataclass(frozen=True)
class TimedCue:
    """One original TTS boundary cue, possibly containing multiple words."""

    text: str
    start: float
    end: float
    token_count: int


_WORD_RE = re.compile(r"\S+")
_PROPER_NAME_RE = re.compile(
    r"\b[A-Z][A-Za-zÀ-ÖØ-öø-ÿ0-9'’-]*"
    r"(?:\s+(?:(?:of|the|and)\s+)?"
    r"[A-Z][A-Za-zÀ-ÖØ-öø-ÿ0-9'’-]*)+\b"
)
_DATE_RE = re.compile(
    r"\b(?:0?[1-9]|[12][0-9]|3[01])\s+"
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{4}\b",
    re.IGNORECASE,
)
_TIME_RE = re.compile(r"\b\d{1,2}:\d{2}\s*(?:a\.?m\.?|p\.?m\.?)\b", re.IGNORECASE)
_NUMBER_UNIT_RE = re.compile(
    r"\b\d[\d,]*(?:\.\d+)?\s*(?:metres?|meters?|kilometres?|kilometers?|m|km)\b",
    re.IGNORECASE,
)


def _normalize_token(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    return "".join(char for char in value if char.isalnum())


def _seconds(value) -> float:
    if hasattr(value, "total_seconds"):
        return float(value.total_seconds())
    return float(value)


def _tokens(text: str) -> list[str]:
    return [token for token in _WORD_RE.findall(text or "") if _normalize_token(token)]


def _format_timestamp(seconds: float) -> str:
    milliseconds = max(0, int(round(seconds * 1000)))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{whole_seconds:02d},{millis:03d}"


def _protected_word_boundaries(script_tokens: list[str]) -> set[int]:
    """Return script-token offsets that must not be split across caption cues."""
    script = " ".join(script_tokens)
    patterns = (_PROPER_NAME_RE, _DATE_RE, _TIME_RE, _NUMBER_UNIT_RE)
    normalized = [_normalize_token(token) for token in script_tokens]
    protected: set[int] = set()

    for pattern in patterns:
        for match in pattern.finditer(script):
            phrase_tokens = [_normalize_token(t) for t in _tokens(match.group(0))]
            phrase_tokens = [t for t in phrase_tokens if t]
            if len(phrase_tokens) < 2:
                continue
            width = len(phrase_tokens)
            for start in range(0, len(normalized) - width + 1):
                if normalized[start : start + width] == phrase_tokens:
                    protected.update(range(start + 1, start + width))
    return protected


def _cue_count(cues: list[TimedCue]) -> int:
    return sum(cue.token_count for cue in cues)


def _cue_text(cues: list[TimedCue]) -> str:
    return " ".join(cue.text for cue in cues).strip()


def _ends_sentence(cue: TimedCue) -> bool:
    return bool(re.search(r"[.!?][\"'’”)}\]]*$", cue.text.strip()))


def _ends_clause(cue: TimedCue) -> bool:
    return bool(re.search(r"[,;:][\"'’”)}\]]*$", cue.text.strip()))


def _wrap_two_lines(text: str, max_line_chars: int) -> Optional[str]:
    words = text.split()
    if not words:
        return None
    if len(text) <= max_line_chars:
        return text

    protected = _protected_word_boundaries(words)
    candidates: list[tuple[int, str, str]] = []
    for split_at in range(1, len(words)):
        first = " ".join(words[:split_at])
        second = " ".join(words[split_at:])
        if len(first) <= max_line_chars and len(second) <= max_line_chars:
            penalty = abs(len(first) - len(second))
            if split_at in protected:
                penalty += 1000
            if len(words[split_at:]) == 1:
                penalty += 4
            candidates.append((penalty, first, second))

    if not candidates:
        return None
    _, first, second = min(candidates, key=lambda item: item[0])
    return f"{first}\n{second}"


def _align_cues_to_script(cues: Iterable, script_text: str) -> Optional[list[TimedCue]]:
    """Align phrase/word cues sequentially to script tokens without splitting cue time."""
    script_tokens = _tokens(script_text)
    if len(script_tokens) < 2:
        return None
    script_norm = [_normalize_token(token) for token in script_tokens]

    aligned: list[TimedCue] = []
    script_index = 0
    previous_start = -1.0

    for cue in cues or []:
        cue_text = unescape(str(getattr(cue, "content", "") or "")).strip()
        cue_tokens = _tokens(cue_text)
        if not cue_tokens:
            continue
        width = len(cue_tokens)
        if script_index + width > len(script_tokens):
            return None

        cue_norm = [_normalize_token(token) for token in cue_tokens]
        if cue_norm != script_norm[script_index : script_index + width]:
            return None

        try:
            start = _seconds(cue.start)
            end = _seconds(cue.end)
        except (AttributeError, TypeError, ValueError):
            return None
        if start < 0 or end <= start or start < previous_start:
            return None

        # Display the canonical script spelling/capitalization/punctuation, but
        # preserve the original cue interval as one atomic timed chunk.
        display_text = " ".join(script_tokens[script_index : script_index + width])
        aligned.append(TimedCue(display_text, start, end, width))
        script_index += width
        previous_start = start

    if script_index != len(script_tokens) or not aligned:
        return None
    return aligned


def _group_cues(
    cues: list[TimedCue],
    protected_word_boundaries: set[int],
    *,
    max_words: int,
    max_chars: int,
    max_duration: float,
    max_gap: float,
    max_chars_per_second: float,
) -> list[list[TimedCue]]:
    groups: list[list[TimedCue]] = []
    current: list[TimedCue] = []
    words_consumed = 0

    def flush() -> None:
        nonlocal current, words_consumed
        if current:
            groups.append(current)
            current = []

    for cue in cues:
        boundary_before = words_consumed in protected_word_boundaries
        if current:
            gap = cue.start - current[-1].end
            candidate = current + [cue]
            candidate_text = _cue_text(candidate)
            candidate_words = _cue_count(candidate)
            candidate_duration = max(0.001, candidate[-1].end - candidate[0].start)

            must_break = (
                gap > max_gap
                or candidate_words > max_words
                or len(candidate_text) > max_chars
                or candidate_duration > max_duration
                or (candidate_words >= 4 and len(candidate_text) / candidate_duration > max_chars_per_second)
            )
            # Keep protected names, dates, times, and number/unit pairs together.
            if must_break and not boundary_before:
                flush()

        current.append(cue)
        words_consumed += cue.token_count

        if _ends_sentence(cue):
            flush()
        elif _ends_clause(cue) and _cue_count(current) >= 5:
            flush()

    flush()
    return groups


def build_readable_caption_items(
    cues: Iterable,
    script_text: str,
    *,
    max_words: int = 7,
    max_chars: int = 56,
    max_line_chars: int = 34,
    max_duration: float = 3.8,
    max_gap: float = 0.60,
    max_chars_per_second: float = 22.0,
) -> Optional[list[str]]:
    """Create readable SRT blocks from Edge phrase/word boundary cues.

    Cue text may contain one or more words. Phrase cues such as ``"In 2011"``
and ``"10:55 am"`` remain atomic: their original start/end timestamps are
    preserved, and no intra-phrase word timing is fabricated.

    Returns ``None`` if the complete cue sequence cannot be aligned exactly to
    the script. The caller can then use its existing sentence-level fallback.
    """
    script_tokens = _tokens(script_text)
    aligned = _align_cues_to_script(cues, script_text)
    if not aligned:
        return None

    protected = _protected_word_boundaries(script_tokens)
    groups = _group_cues(
        aligned,
        protected,
        max_words=max_words,
        max_chars=max_chars,
        max_duration=max_duration,
        max_gap=max_gap,
        max_chars_per_second=max_chars_per_second,
    )

    result: list[str] = []
    previous_end = -1.0
    for index, group in enumerate(groups, start=1):
        start = group[0].start
        end = group[-1].end
        if start < previous_end or end <= start:
            return None
        wrapped = _wrap_two_lines(_cue_text(group), max_line_chars)
        if not wrapped:
            return None
        result.append(
            f"{index}\n{_format_timestamp(start)} --> {_format_timestamp(end)}\n{wrapped}\n"
        )
        previous_end = end

    return result or None
