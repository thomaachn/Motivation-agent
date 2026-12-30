"""Generate, compare, and save a human-reviewable narration draft."""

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
from .quality import (
    evaluate_narration,
    narration_word_count,
    style_flag_count,
    validate_generated_script,
)


def _evidence_flag_count(candidate_eval: dict[str, Any]) -> int:
    screen = candidate_eval["breakdown"]["evidence_screen"]
    return (
        len(screen.get("unsupported_numeric_values", []))
        + len(screen.get("unmatched_named_entities", []))
        + 2 * len(screen.get("critical_restricted_claims", []))
        + len([
            item for item in screen.get("restricted_claims", [])
            if item.get("severity") != "high"
        ])
    )


def _choose_candidate(writer_eval: dict[str, Any], editor_eval: dict[str, Any]) -> tuple[str, str]:
    """Choose a candidate using evidence constraints before editorial score.

    Explicit high-severity phrase constraints are hard selection signals. Otherwise,
    a modest score improvement (0.5 points) is enough only when the editor does not
    introduce more evidence/style flags. The score remains a heuristic comparison,
    never a calibrated quality or truth rating.
    """
    writer_score = float(writer_eval["score"])
    editor_score = float(editor_eval["score"])
    writer_evidence_flags = _evidence_flag_count(writer_eval)
    editor_evidence_flags = _evidence_flag_count(editor_eval)
    writer_critical = len(
        writer_eval["breakdown"]["evidence_screen"].get("critical_restricted_claims", [])
    )
    editor_critical = len(
        editor_eval["breakdown"]["evidence_screen"].get("critical_restricted_claims", [])
    )

    if editor_critical < writer_critical:
        return (
            "story_editor",
            "The editor removed one or more high-severity claims explicitly restricted by the evidence pack.",
        )
    if writer_critical < editor_critical:
        return (
            "writer_fallback",
            "The editor introduced or retained more high-severity restricted claims; the writer version was retained.",
        )

    if editor_evidence_flags < writer_evidence_flags and editor_score >= writer_score - 5:
        return (
            "story_editor",
            "The editor reduced evidence-screen flags without materially reducing the editorial comparison score.",
        )
    if writer_evidence_flags < editor_evidence_flags and writer_score >= editor_score - 5:
        return (
            "writer_fallback",
            "The writer version had fewer evidence-screen flags and a comparable editorial comparison score.",
        )

    writer_style_flags = style_flag_count(writer_eval.get("_script", ""))
    editor_style_flags = style_flag_count(editor_eval.get("_script", ""))
    if (
        editor_score >= writer_score + 0.5
        and editor_evidence_flags <= writer_evidence_flags
        and editor_style_flags <= writer_style_flags
    ):
        return (
            "story_editor",
            f"The editor improved the heuristic comparison score ({editor_score:.1f} vs {writer_score:.1f}) without adding evidence or style flags.",
        )
    if editor_style_flags > writer_style_flags:
        return (
            "writer_fallback",
            "The editor introduced more known style problems and did not make a safe, material improvement.",
        )
    return (
        "writer_tiebreak",
        f"The candidates were too close for a safe editorial preference ({writer_score:.1f} writer; {editor_score:.1f} editor); the original was retained.",
    )


def create_script_draft(
    evidence_path: str | Path,
    output_path: str | Path,
    *,
    language: str = "english",
    target_seconds: int = 45,
) -> dict[str, Any]:
    """Generate writer/editor alternatives and select the stronger one for review.

    V4 compares candidates using transparent deterministic heuristics covering story
    progression, opening specificity, spoken clarity, channel style, ending payoff,
    duration fit, and lexical evidence screening. These checks do not fact-check claims.
    """
    language = language.strip().lower()
    evidence = load_evidence_pack(evidence_path)
    context = format_evidence_context(evidence, include_urls=False)
    requirements = build_script_requirements(language, target_seconds, context)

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
    edited_script = validate_generated_script(edited_script, stage="story editor")

    writer_eval = evaluate_narration(
        first_pass, evidence, language=language, target_seconds=target_seconds
    )
    editor_eval = evaluate_narration(
        edited_script, evidence, language=language, target_seconds=target_seconds
    )
    # Keep the candidate text only in script_versions; the private copies are used
    # by _choose_candidate to compare legacy phrase counts when scores are tied.
    writer_eval_for_choice = {**writer_eval, "_script": first_pass}
    editor_eval_for_choice = {**editor_eval, "_script": edited_script}
    selected_pass, selection_note = _choose_candidate(
        writer_eval_for_choice, editor_eval_for_choice
    )

    if selected_pass == "story_editor":
        final_script = edited_script
        selected_eval = editor_eval
    else:
        final_script = first_pass
        selected_eval = writer_eval

    final_alignment = selected_eval["breakdown"]["evidence_screen"]
    final_warnings = list(selected_eval["warnings"])
    if not final_warnings:
        final_warnings.append(
            "No heuristic warning was raised. This does not establish that all claims are accurate."
        )

    draft = {
        "draft_version": 4,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "topic": evidence["topic"],
        "person": evidence.get("person", ""),
        "language": language,
        "target_seconds": target_seconds,
        "script": final_script,
        "script_versions": {
            "writer": first_pass,
            "story_editor": edited_script,
        },
        "script_quality": {
            "evaluation_version": "narration-v4.2-heuristic",
            "score_caveat": "Heuristic comparison score only; not a calibrated measure of quality or factual accuracy.",
            "selection_policy": "high-severity evidence constraints first; then evidence/style flags; then a guarded 0.5-point editorial improvement threshold",
            "word_count": narration_word_count(final_script, language),
            "editorial_passes": 1,
            "selected_pass": selected_pass,
            "selection_note": selection_note,
            "overall_score": selected_eval["score"],
            "score_max": selected_eval["score_max"],
            "candidate_evaluations": {
                "writer": writer_eval,
                "story_editor": editor_eval,
            },
            "writer_style_flags": style_flag_count(first_pass),
            "editor_style_flags": style_flag_count(edited_script),
            "writer_warnings": writer_eval["warnings"],
            "editor_warnings": editor_eval["warnings"],
            "warnings": final_warnings,
            "evidence_screen": {
                "unsupported_numeric_values": final_alignment["unsupported_numeric_values"],
                "unmatched_named_entities": final_alignment["unmatched_named_entities"],
                "restricted_claims": final_alignment.get("restricted_claims", []),
                "critical_restricted_claims": final_alignment.get("critical_restricted_claims", []),
                "screen_type": final_alignment["screen_type"],
            },
            "factual_verification": (
                "human review required; numeric/name matching is a lexical screen only "
                "and does not verify paraphrased or implied claims"
            ),
        },
        "facts": evidence["facts"],
        "sources": evidence["sources"],
        "editorial_note": evidence.get("editorial_note", ""),
        "claim_constraints": evidence.get("claim_constraints", []),
        "engine_version": "4.2",
        "channel_writing_profile": "documentary-storytelling-v1",
        "human_review_required": True,
        "approved_for_render": False,
    }

    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return draft
