"""Speech Director package for Motivation Studio."""

from .core import (
    SpeechPlanError,
    build_speech_director_prompt,
    build_ssml,
    create_speech_plan,
    load_pronunciation_dictionary,
    split_sentences,
    validate_directions,
)

__all__ = [
    "SpeechPlanError",
    "build_speech_director_prompt",
    "build_ssml",
    "create_speech_plan",
    "load_pronunciation_dictionary",
    "split_sentences",
    "validate_directions",
]
