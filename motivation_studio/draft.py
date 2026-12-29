"""Generate and editorially refine a human-reviewable narration draft."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .evidence import format_evidence_context, load_evidence_pack
from .prompts import (
    STORY_EDITOR_SYSTEM_PROMPT,
    STORY_WRITER_SYSTEM_PROMPT,
    build_editor_requirements,
    build_script_requirements,
)
from .quality import narration_word_count, quality_warnings, validate_generated_script


def create_script_draft(
    evidence_path: str | Path,
    output_path: str | Path,
    *,
    language: str = "english",
    target_seconds: int = 45,
) -> dict[str, Any]:
    """Generate a story, run a dedicated edit pass, and save it for human review.

    No rendering or publishing occurs here. The writer and editor are separate LLM
    passes so the editor can improve pacing and narrative clarity without inventing
    new facts. A human must still review the final script and evidence pack.
    """
    language = language.strip().lower()
    evidence = load_evidence_pack(evidence_path)
    context = format_evidence_context(evidence)
    requirements = build_script_requirements(language, target_seconds, context)

    # Import lazily so evidence validation and unit tests do not require the
    # full VideoForge runtime or any external AI SDKs.
    from app.services import llm

    language_name = "English" if language == "english" else "Malayalam"
    first_pass = llm.generate_script(
        video_subject=evidence["topic"],
        language=language_name,
        paragraph_number=1,
        video_script_prompt=requirements,
        custom_system_prompt=STORY_WRITER_SYSTEM_PROMPT,
    )
    first_pass = validate_generated_script(first_pass, stage="writer")

    editor_requirements = build_editor_requirements(
        language, target_seconds, evidence, first_pass
    )
    edited_script = llm.generate_script(
        video_subject=evidence["topic"],
        language=language_name,
        paragraph_number=1,
        video_script_prompt=editor_requirements,
        custom_system_prompt=STORY_EDITOR_SYSTEM_PROMPT,
    )
    final_script = validate_generated_script(edited_script, stage="story editor")

    word_count = narration_word_count(final_script, language)
    draft = {
        "draft_version": 2,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "topic": evidence["topic"],
        "person": evidence.get("person", ""),
        "language": language,
        "target_seconds": target_seconds,
        "script": final_script,
        "script_versions": {
            "writer": first_pass,
            "story_editor": final_script,
        },
        "script_quality": {
            "word_count": word_count,
            "editorial_passes": 1,
            "warnings": quality_warnings(final_script, language, target_seconds),
        },
        "facts": evidence["facts"],
        "sources": evidence["sources"],
        "editorial_note": evidence.get("editorial_note", ""),
        "human_review_required": True,
        "approved_for_render": False,
    }

    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return draft
