"""Azure Speech SSML synthesis with word-boundary capture and optional post-synthesis pauses."""
from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import timedelta
from pathlib import Path
from typing import Any

from .core import DEFAULT_VOICE_NAME, build_ssml


_SENTENCE_END_CUES = {".", "!", "?", "…", "..."}
_PUNCTUATION_ONLY_RE = re.compile(r"^[\s.,!?;:…'\"“”‘’()\[\]{}—–-]+$")
_MAX_TARGET_GAP_MS = 2500


def _duration_seconds(value: Any) -> float:
    if isinstance(value, timedelta):
        return value.total_seconds()
    if isinstance(value, (int, float)):
        # Azure Speech SDK event durations and audio offsets are 100-ns ticks.
        return float(value) / 10_000_000
    return 0.0


def _is_sentence_end_cue(cue: dict[str, Any]) -> bool:
    return str(cue.get("text", "")).strip() in _SENTENCE_END_CUES


def _is_punctuation_only_cue(cue: dict[str, Any]) -> bool:
    text = str(cue.get("text", ""))
    return not text.strip() or bool(_PUNCTUATION_ONLY_RE.fullmatch(text))


def _plan_sentence_pause_insertions(
    segments: list[dict[str, Any]],
    cues: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Calculate extra silence needed to reach each segment's target total gap.

    A segment may specify ``target_gap_after_ms``. This is the desired total
    silence between the end of that segment and the first spoken cue of the
    following segment. Existing Azure-generated silence is deducted, so the
    audio is not slowed down unnecessarily.
    """
    warnings: list[str] = []
    ending_segment_indexes = [
        index
        for index, segment in enumerate(segments)
        if str(segment.get("text", "")).rstrip().endswith((".", "!", "?", "…"))
    ]
    requested = {
        index: segment.get("target_gap_after_ms", 0)
        for index, segment in enumerate(segments[:-1])
        if segment.get("target_gap_after_ms", 0) not in (None, "", 0, "0")
    }
    if not requested:
        return [], warnings

    sentence_end_cue_indexes = [
        index for index, cue in enumerate(cues) if _is_sentence_end_cue(cue)
    ]
    if len(sentence_end_cue_indexes) != len(ending_segment_indexes):
        warnings.append(
            "Sentence-pause processing was skipped: the number of Azure sentence-ending "
            f"punctuation cues ({len(sentence_end_cue_indexes)}) did not match the number "
            f"of punctuated plan segments ({len(ending_segment_indexes)}). Audio and cues "
            "were left unmodified."
        )
        return [], warnings

    cue_index_by_segment = dict(zip(ending_segment_indexes, sentence_end_cue_indexes))
    insertions: list[dict[str, Any]] = []

    for segment_index, raw_target in requested.items():
        try:
            target_ms = int(raw_target)
        except (TypeError, ValueError):
            warnings.append(
                f"Invalid target_gap_after_ms on segment {segment_index + 1}; expected an integer."
            )
            continue
        target_ms = max(0, min(_MAX_TARGET_GAP_MS, target_ms))
        if target_ms <= 0:
            continue

        boundary_index = cue_index_by_segment.get(segment_index)
        if boundary_index is None:
            continue

        boundary_cue = cues[boundary_index]
        boundary_seconds = float(boundary_cue.get("start_seconds", 0.0)) + float(
            boundary_cue.get("duration_seconds", 0.0)
        )
        next_speech_cue = next(
            (
                cue
                for cue in cues[boundary_index + 1 :]
                if not _is_punctuation_only_cue(cue)
                and float(cue.get("duration_seconds", 0.0)) > 0
            ),
            None,
        )
        if next_speech_cue is None:
            warnings.append(
                f"No following word-boundary cue was found after segment {segment_index + 1}; "
                "its target pause was skipped."
            )
            continue

        next_start = float(next_speech_cue.get("start_seconds", 0.0))
        natural_gap_ms = max(0, int(round((next_start - boundary_seconds) * 1000)))
        extra_ms = max(0, target_ms - natural_gap_ms)
        insertions.append(
            {
                "segment_index": segment_index,
                "cue_index": boundary_index,
                "at_seconds": boundary_seconds,
                "natural_gap_ms": natural_gap_ms,
                "target_gap_ms": target_ms,
                "insert_ms": extra_ms,
            }
        )

    return insertions, warnings


def _shift_cue_times(
    cues: list[dict[str, Any]],
    insertions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Shift cue starts after inserted pauses; cue durations remain unchanged."""
    shifted: list[dict[str, Any]] = []
    for cue_index, cue in enumerate(cues):
        shift_ms = sum(
            int(item["insert_ms"])
            for item in insertions
            if int(item["insert_ms"]) > 0 and int(item["cue_index"]) < cue_index
        )
        updated = dict(cue)
        updated["start_seconds"] = round(
            float(cue.get("start_seconds", 0.0)) + shift_ms / 1000.0,
            6,
        )
        shifted.append(updated)
    return shifted


def _new_temp_path(directory: Path, prefix: str, suffix: str) -> Path:
    descriptor, name = tempfile.mkstemp(prefix=prefix, suffix=suffix, dir=str(directory))
    os.close(descriptor)
    path = Path(name)
    path.unlink(missing_ok=True)
    return path


def _insert_silence_into_mp3(
    source_path: Path,
    output_path: Path,
    insertions: list[dict[str, Any]],
) -> None:
    """Insert PCM silence at original sentence-end offsets and export one MP3."""
    try:
        from pydub import AudioSegment
    except ImportError as exc:
        raise RuntimeError(
            "Pause processing requires pydub. Install the declared dependency with `pip install pydub==0.25.1`."
        ) from exc

    audio = AudioSegment.from_file(str(source_path), format="mp3")
    parts = []
    cursor_ms = 0

    for item in sorted(insertions, key=lambda value: float(value["at_seconds"])):
        extra_ms = int(item["insert_ms"])
        if extra_ms <= 0:
            continue
        boundary_ms = int(round(float(item["at_seconds"]) * 1000))
        boundary_ms = max(cursor_ms, min(boundary_ms, len(audio)))
        parts.append(audio[cursor_ms:boundary_ms])
        silence = AudioSegment.silent(
            duration=extra_ms,
            frame_rate=audio.frame_rate,
        ).set_channels(audio.channels).set_sample_width(audio.sample_width)
        parts.append(silence)
        cursor_ms = boundary_ms

    parts.append(audio[cursor_ms:])
    combined = AudioSegment.empty()
    for part in parts:
        combined += part

    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_output = _new_temp_path(output_path.parent, f".{output_path.stem}.", ".tmp.mp3")
    try:
        combined.export(str(temporary_output), format="mp3", bitrate="192k")
        os.replace(temporary_output, output_path)
    finally:
        temporary_output.unlink(missing_ok=True)


def synthesize_azure_ssml(
    plan: dict[str, Any],
    *,
    voice_name: str = DEFAULT_VOICE_NAME,
    audio_output: str | Path,
    ssml_output: str | Path,
    cues_output: str | Path,
    speech_key: str,
    speech_region: str,
    pronunciation_entries: list[dict[str, str]] | None = None,
    apply_named_styles: bool = True,
    voice_parameters: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not speech_key or not speech_region:
        raise ValueError(
            "Azure Speech credentials are missing. Set [azure].speech_key and [azure].speech_region in config.toml."
        )
    try:
        import azure.cognitiveservices.speech as speechsdk
    except ImportError as exc:
        raise RuntimeError(
            "Azure Speech SDK is not installed. Install the project's declared azure-cognitiveservices-speech dependency."
        ) from exc

    audio_path = Path(audio_output)
    ssml_path = Path(ssml_output)
    cues_path = Path(cues_output)
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    ssml_path.parent.mkdir(parents=True, exist_ok=True)
    cues_path.parent.mkdir(parents=True, exist_ok=True)

    ssml, warnings = build_ssml(
        plan,
        voice_name=voice_name,
        pronunciation_entries=pronunciation_entries,
        apply_named_styles=apply_named_styles,
        voice_parameters=voice_parameters,
    )
    ssml_path.write_text(ssml, encoding="utf-8")

    # Synthesize to a temporary file so an existing final output is not replaced
    # until Azure succeeds and optional pause processing has completed.
    raw_audio_path = _new_temp_path(audio_path.parent, f".{audio_path.stem}.", ".raw.mp3")
    speech_config = speechsdk.SpeechConfig(subscription=speech_key, region=speech_region)
    speech_config.set_speech_synthesis_output_format(
        speechsdk.SpeechSynthesisOutputFormat.Audio48Khz192KBitRateMonoMp3
    )
    audio_config = speechsdk.audio.AudioOutputConfig(filename=str(raw_audio_path))
    synthesizer = speechsdk.SpeechSynthesizer(
        speech_config=speech_config,
        audio_config=audio_config,
    )

    cues: list[dict[str, Any]] = []

    def on_word_boundary(event):
        cues.append(
            {
                "text": str(getattr(event, "text", "") or ""),
                "start_seconds": _duration_seconds(getattr(event, "audio_offset", 0)),
                "duration_seconds": _duration_seconds(getattr(event, "duration", 0)),
                "text_offset": getattr(event, "text_offset", None),
                "word_length": getattr(event, "word_length", None),
            }
        )

    synthesizer.synthesis_word_boundary.connect(on_word_boundary)
    try:
        result = synthesizer.speak_ssml_async(ssml).get()
        if result.reason != speechsdk.ResultReason.SynthesizingAudioCompleted:
            details = getattr(result, "cancellation_details", None)
            reason = getattr(details, "reason", "unknown")
            error = getattr(details, "error_details", "")
            raise RuntimeError(f"Azure SSML synthesis failed: reason={reason}; details={error}")
        if not raw_audio_path.exists() or raw_audio_path.stat().st_size == 0:
            raise RuntimeError("Azure reported synthesis success but the MP3 output is missing or empty")

        insertions, pause_warnings = _plan_sentence_pause_insertions(
            plan.get("segments", []), cues
        )
        warnings.extend(pause_warnings)
        active_insertions = [item for item in insertions if int(item["insert_ms"]) > 0]

        if active_insertions:
            try:
                _insert_silence_into_mp3(raw_audio_path, audio_path, active_insertions)
            except Exception as exc:
                raise RuntimeError(
                    "Azure synthesis succeeded, but sentence-pause processing failed. "
                    f"Unprocessed audio is preserved at: {raw_audio_path}. Cause: {exc}"
                ) from exc
            cues = _shift_cue_times(cues, active_insertions)
        else:
            os.replace(raw_audio_path, audio_path)

    except Exception:
        # Keep a non-empty raw file if pause post-processing failed; remove only
        # empty or incomplete temporary output from a failed Azure request.
        if raw_audio_path.exists() and raw_audio_path.stat().st_size == 0:
            raw_audio_path.unlink(missing_ok=True)
        raise
    else:
        raw_audio_path.unlink(missing_ok=True)

    pause_processing = {
        "method": "post_synthesis_mp3_silence_insertion",
        "target_field": "target_gap_after_ms",
        "inserted_pauses": insertions,
        "total_inserted_ms": sum(int(item["insert_ms"]) for item in insertions),
        "note": (
            "Cue timestamps include inserted silence. Existing natural gaps are deducted "
            "from each target, and the final segment has no trailing pause."
        ),
    }
    cues_payload = {
        "voice": voice_name,
        "profile": "balanced_documentary" if "DragonHDOmniLatestNeural" in voice_name else "custom_or_legacy",
        "audio_file": str(audio_path),
        "cue_count": len(cues),
        "cues": cues,
        "warnings": warnings,
        "pause_processing": pause_processing,
        "note": "Boundary events are captured from the same SSML synthesis request as the MP3; timestamps are adjusted for any inserted pauses.",
    }
    cues_path.write_text(json.dumps(cues_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "audio_file": str(audio_path),
        "ssml_file": str(ssml_path),
        "cues_file": str(cues_path),
        "cue_count": len(cues),
        "warnings": warnings,
        "pause_processing": pause_processing,
    }
