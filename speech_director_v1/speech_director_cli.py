from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Make the parent VideoForge project importable when this CLI is run from
# inside speech_director_v1 (for app.config and app.services.llm).
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from speech_director.core import (
    DEFAULT_VOICE_NAME,
    SpeechPlanError,
    build_ssml,
    create_speech_plan,
    load_pronunciation_dictionary,
    write_json,
)
from speech_director.azure_synth import synthesize_azure_ssml


def _read_script(args) -> str:
    if args.script_file:
        return Path(args.script_file).read_text(encoding="utf-8-sig").strip()
    if args.draft_json:
        data = json.loads(Path(args.draft_json).read_text(encoding="utf-8-sig"))
        script = data.get("script")
        if not isinstance(script, str) or not script.strip():
            raise ValueError("Draft JSON does not contain a non-empty 'script' field")
        return script.strip()
    raise ValueError("Provide either --script-file or --draft-json")


def _load_plan(path: str) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("Unsupported or invalid speech plan JSON")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Motivation Studio Speech Director: plan intent-aware narration and synthesize Azure SSML audio."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    plan_parser = subparsers.add_parser("plan", help="Generate a speech direction plan using the configured LLM")
    plan_input = plan_parser.add_mutually_exclusive_group(required=True)
    plan_input.add_argument("--script-file")
    plan_input.add_argument("--draft-json")
    plan_parser.add_argument("--output", default="storage/speech/speech_plan.json")
    plan_parser.add_argument("--locale", default="en-US")
    plan_parser.add_argument("--profile", default="documentary-storytelling")

    ssml_parser = subparsers.add_parser("ssml", help="Build SSML locally without calling Azure")
    ssml_parser.add_argument("--plan", required=True)
    ssml_parser.add_argument("--voice", default=DEFAULT_VOICE_NAME)
    ssml_parser.add_argument("--pronunciation-file", default="examples/pronunciation_dictionary.json")
    ssml_parser.add_argument("--output", default="storage/speech/speech_directed.ssml")
    ssml_parser.add_argument("--no-named-styles", action="store_true")

    synth_parser = subparsers.add_parser("synthesize", help="Synthesize SSML using configured Azure Speech credentials")
    synth_parser.add_argument("--plan", required=True)
    synth_parser.add_argument("--voice", default=DEFAULT_VOICE_NAME)
    synth_parser.add_argument("--pronunciation-file", default="examples/pronunciation_dictionary.json")
    synth_parser.add_argument("--audio-output", default="storage/speech/speech_directed.mp3")
    synth_parser.add_argument("--ssml-output", default="storage/speech/speech_directed.ssml")
    synth_parser.add_argument("--cues-output", default="storage/speech/word_boundaries.json")
    synth_parser.add_argument("--no-named-styles", action="store_true")
    args = parser.parse_args(argv)

    try:
        if args.command == "plan":
            script = _read_script(args)
            # Reuse the LLM provider already configured in VideoForge's config.toml.
            from app.services.llm import _generate_response

            speech_plan = create_speech_plan(
                script,
                llm_generate=lambda prompt: _generate_response(prompt=prompt),
                locale=args.locale,
                profile=args.profile,
            )
            write_json(args.output, speech_plan)
            print(f"Speech plan created: {args.output}")
            print(f"Segments: {len(speech_plan['segments'])}")
            print("Original narration preserved: yes")
            print("Human review required: yes")
            return 0

        plan = _load_plan(args.plan)
        pronunciation_entries = load_pronunciation_dictionary(args.pronunciation_file)
        if args.command == "ssml":
            ssml, warnings = build_ssml(
                plan,
                voice_name=args.voice,
                pronunciation_entries=pronunciation_entries,
                apply_named_styles=not args.no_named_styles,
            )
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(ssml, encoding="utf-8")
            print(f"SSML created: {output}")
            for warning in warnings:
                print(f"WARNING: {warning}")
            return 0

        from app.config import config

        azure_config = getattr(config, "azure", {})
        result = synthesize_azure_ssml(
            plan,
            voice_name=args.voice,
            audio_output=args.audio_output,
            ssml_output=args.ssml_output,
            cues_output=args.cues_output,
            speech_key=azure_config.get("speech_key", ""),
            speech_region=azure_config.get("speech_region", ""),
            pronunciation_entries=pronunciation_entries,
            apply_named_styles=not args.no_named_styles,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
