"""Command-line entry point for Motivation Studio."""

from __future__ import annotations

import argparse
import json
import sys

from .draft import create_script_draft
from .render import render_approved_draft


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="motivation-studio",
        description="Create evidence-led motivational Shorts/Reels.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    draft = commands.add_parser("draft", help="Generate a script draft from an evidence pack")
    draft.add_argument("--evidence", required=True, help="Path to a story evidence JSON file")
    draft.add_argument("--output", default="storage/motivation/draft.json")
    draft.add_argument("--language", choices=["english", "malayalam"], default="english")
    draft.add_argument("--seconds", choices=[30, 45, 60], type=int, default=45)

    render = commands.add_parser("render", help="Render a human-approved draft")
    render.add_argument("--draft", required=True, help="Path to the reviewed draft JSON")
    render.add_argument(
        "--approve",
        action="store_true",
        help="Confirm that the narration and source notes have been reviewed",
    )
    render.add_argument("--video-source", choices=["pixabay", "pexels", "coverr"], default="pixabay")
    render.add_argument("--tts-provider", choices=["azure", "edge"], default="azure")
    render.add_argument("--voice-name", default=None, help="Override the default TTS voice")
    render.add_argument("--font-name", default=None, help="Font filename inside resource/fonts")
    render.add_argument(
        "--bgm-file",
        default=None,
        help="Optional licensed MP3 filename inside resource/songs; no music is used by default",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "draft":
            result = create_script_draft(
                args.evidence,
                args.output,
                language=args.language,
                target_seconds=args.seconds,
            )
        else:
            result = render_approved_draft(
                args.draft,
                approved=args.approve,
                video_source=args.video_source,
                tts_provider=args.tts_provider,
                voice_name=args.voice_name,
                font_name=args.font_name,
                bgm_file=args.bgm_file,
            )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
