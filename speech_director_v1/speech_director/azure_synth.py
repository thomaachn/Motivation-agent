"""Azure Speech SSML synthesis with word-boundary capture."""
from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from typing import Any

from .core import build_ssml


def _duration_seconds(value: Any) -> float:
    if isinstance(value, timedelta):
        return value.total_seconds()
    if isinstance(value, (int, float)):
        # Azure Speech SDK event durations and audio offsets are 100-ns ticks.
        return float(value) / 10_000_000
    return 0.0


def synthesize_azure_ssml(
    plan: dict[str, Any],
    *,
    voice_name: str,
    audio_output: str | Path,
    ssml_output: str | Path,
    cues_output: str | Path,
    speech_key: str,
    speech_region: str,
    pronunciation_entries: list[dict[str, str]] | None = None,
    apply_named_styles: bool = True,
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
    )
    ssml_path.write_text(ssml, encoding="utf-8")

    speech_config = speechsdk.SpeechConfig(subscription=speech_key, region=speech_region)
    speech_config.set_speech_synthesis_output_format(
        speechsdk.SpeechSynthesisOutputFormat.Audio48Khz192KBitRateMonoMp3
    )
    audio_config = speechsdk.audio.AudioOutputConfig(filename=str(audio_path))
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
    result = synthesizer.speak_ssml_async(ssml).get()
    if result.reason != speechsdk.ResultReason.SynthesizingAudioCompleted:
        details = getattr(result, "cancellation_details", None)
        reason = getattr(details, "reason", "unknown")
        error = getattr(details, "error_details", "")
        if audio_path.exists() and audio_path.stat().st_size == 0:
            audio_path.unlink(missing_ok=True)
        raise RuntimeError(f"Azure SSML synthesis failed: reason={reason}; details={error}")
    if not audio_path.exists() or audio_path.stat().st_size == 0:
        raise RuntimeError("Azure reported synthesis success but the MP3 output is missing or empty")

    cues_payload = {
        "voice": voice_name,
        "audio_file": str(audio_path),
        "cue_count": len(cues),
        "cues": cues,
        "warnings": warnings,
        "note": "Boundary events are captured from the same SSML synthesis request as the MP3.",
    }
    cues_path.write_text(json.dumps(cues_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "audio_file": str(audio_path),
        "ssml_file": str(ssml_path),
        "cues_file": str(cues_path),
        "cue_count": len(cues),
        "warnings": warnings,
    }
