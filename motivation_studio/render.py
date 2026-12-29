"""Render an approved story draft through VideoForge's existing pipeline."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any



DEFAULT_VOICES = {
    "english": {
        "azure": "en-US-GuyNeural-V2-Male",
        "edge": "en-US-GuyNeural-Male",
    },
    "malayalam": {
        "azure": "ml-IN-MidhunNeural-V2-Male",
        "edge": "ml-IN-MidhunNeural-Male",
    },
}


def render_approved_draft(
    draft_path: str | Path,
    *,
    approved: bool,
    video_source: str = "pixabay",
    tts_provider: str = "azure",
    voice_name: str | None = None,
    font_name: str | None = None,
    bgm_file: str | None = None,
) -> dict[str, Any]:
    """Render the reviewed script as one vertical video.

    Rendering is intentionally separate from drafting and requires an explicit
    approval flag. Automatic social publishing is not enabled by this workflow.
    """
    if not approved:
        raise ValueError(
            "Rendering is disabled until you have reviewed the script and passed approved=True."
        )

    draft_file = Path(draft_path)
    try:
        draft = json.loads(draft_file.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Draft file not found: {draft_file}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError("Draft file is not valid JSON") from exc

    language = str(draft.get("language", "")).lower()
    if language not in DEFAULT_VOICES:
        raise ValueError("Draft language must be 'english' or 'malayalam'")
    script = str(draft.get("script", "")).strip()
    topic = str(draft.get("topic", "")).strip()
    if not topic or not script:
        raise ValueError("Draft must contain a topic and a non-empty script")
    if video_source not in {"pixabay", "pexels", "coverr"}:
        raise ValueError("video_source must be pixabay, pexels, or coverr")
    if tts_provider not in {"azure", "edge"}:
        raise ValueError("tts_provider must be azure or edge")

    # Import the lightweight project helper only after the draft and approval
    # checks; it resolves the project's resource/fonts directory.
    from app.utils import utils

    selected_voice = voice_name or DEFAULT_VOICES[language][tts_provider]
    if language == "malayalam":
        selected_font = font_name or "NotoSansMalayalam-Regular.ttf"
    else:
        selected_font = font_name or "NotoSans-Bold.ttf"
    selected_font_path = Path(utils.font_dir()) / selected_font
    if not selected_font_path.is_file():
        raise ValueError(
            f"Caption font not found: {selected_font_path}. Add a properly licensed "
            "font file to resource/fonts/ or pass its filename using --font-name."
        )

    music_type = "custom" if bgm_file else ""
    # Import the engine at execution time, after all input checks have passed.
    from app.models.schema import VideoParams
    from app.services import task, upload_post

    params = VideoParams(
        video_subject=topic,
        video_script=script,
        video_terms=None,
        video_aspect="9:16",
        video_concat_mode="sequential",
        video_count=1,
        video_source=video_source,
        video_language="English" if language == "english" else "Malayalam",
        match_materials_to_script=True,
        video_clip_duration=5,
        voice_name=selected_voice,
        voice_volume=1.0,
        voice_rate=1.0,
        bgm_type=music_type,
        bgm_file=bgm_file or "",
        bgm_volume=0.12,
        subtitle_enabled=True,
        subtitle_position="bottom",
        font_name=selected_font,
        font_size=58,
        text_fore_color="#FFFFFF",
        text_background_color="#111111",
        rounded_subtitle_background=True,
        stroke_color="#000000",
        stroke_width=1.5,
        n_threads=2,
    )

    task_id = utils.get_uuid()
    # VideoForge can automatically cross-post when Upload-Post is enabled in
    # config.toml. Motivation Studio must never publish without a separate
    # explicit publishing workflow, so temporarily disable that global switch.
    previous_auto_upload = upload_post.upload_post_service.auto_upload
    upload_post.upload_post_service.auto_upload = False
    try:
        result = task.start(task_id=task_id, params=params, stop_at="video")
    finally:
        upload_post.upload_post_service.auto_upload = previous_auto_upload
    if not result or not result.get("videos"):
        raise RuntimeError(
            "VideoForge did not produce a final video. Check its logs, API keys, "
            "stock-footage provider settings, and TTS configuration."
        )

    actual_audio_seconds = result.get("audio_duration")
    duration_is_in_range = (
        isinstance(actual_audio_seconds, (int, float))
        and 30 <= actual_audio_seconds <= 60
    )
    manifest = {
        "task_id": task_id,
        "topic": topic,
        "language": language,
        "target_seconds": draft.get("target_seconds"),
        "actual_audio_seconds": actual_audio_seconds,
        "duration_30_to_60_seconds": duration_is_in_range,
        "script": script,
        "story_facts": draft.get("facts", []),
        "story_sources": draft.get("sources", []),
        "stock_footage_provider": video_source,
        "footage_search_terms": result.get("terms", []),
        "downloaded_footage_files": result.get("materials", []),
        "voice": selected_voice,
        "video_files": result["videos"],
        "auto_publishing": False,
        "human_approved": True,
        "asset_rights_warning": (
            "Verify each downloaded stock clip against the provider's current licence "
            "before publishing; the upstream engine does not preserve full asset-level "
            "licence metadata in this manifest."
        ),
    }
    manifest_path = Path(utils.task_dir(task_id)) / "motivation_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest
