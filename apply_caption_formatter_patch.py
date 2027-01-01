from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent
VOICE_FILE = ROOT / "app" / "services" / "voice.py"

IMPORT_OLD = "from app.config import config\nfrom app.utils import utils\n"
IMPORT_NEW = (
    "from app.config import config\n"
    "from app.services.caption_formatter import build_readable_caption_items\n"
    "from app.utils import utils\n"
)

OLD_BLOCK = '''    try:
        if hasattr(sub_maker, "cues") and sub_maker.cues:
            sub_items = _build_subtitle_items_from_edge_cues(sub_maker, script_lines)
        else:
            sub_items = _build_subtitle_items_from_legacy_submaker(
                sub_maker, script_lines
            )

        if len(sub_items) != len(script_lines):
            logger.warning(
                f"failed, sub_items len: {len(sub_items)}, script_lines len: {len(script_lines)}"
            )
            return

        _write_subtitle_items(sub_items, subtitle_file)
'''

NEW_BLOCK = '''    try:
        used_word_level_formatter = False
        if hasattr(sub_maker, "cues") and sub_maker.cues:
            # Edge TTS 7.x provides word-boundary timestamps. Prefer compact,
            # short-form caption blocks when every word cue maps to the script.
            # If cues are phrase-level or do not align exactly, preserve the
            # established sentence-level formatter instead of inventing timing.
            sub_items = build_readable_caption_items(
                sub_maker.cues,
                text,
                max_words=7,
                max_chars=56,
                max_line_chars=34,
                max_duration=3.8,
                max_gap=0.60,
                max_chars_per_second=22.0,
            )
            if sub_items:
                used_word_level_formatter = True
                logger.info(
                    f"formatted word-level TTS cues into {len(sub_items)} readable caption blocks"
                )
            else:
                logger.info(
                    "word-level caption formatting not applicable; using sentence-level subtitle alignment"
                )
                sub_items = _build_subtitle_items_from_edge_cues(
                    sub_maker, script_lines
                )
        else:
            sub_items = _build_subtitle_items_from_legacy_submaker(
                sub_maker, script_lines
            )

        if not used_word_level_formatter and len(sub_items) != len(script_lines):
            logger.warning(
                f"failed, sub_items len: {len(sub_items)}, script_lines len: {len(script_lines)}"
            )
            return
        if len(sub_items) == 0:
            logger.warning("failed to create any subtitle cues")
            return

        _write_subtitle_items(sub_items, subtitle_file)
'''


def main() -> None:
    if not VOICE_FILE.is_file():
        raise SystemExit(
            "Could not find app/services/voice.py. Extract this patch into the project root."
        )

    source = VOICE_FILE.read_text(encoding="utf-8")
    if "build_readable_caption_items(" in source and IMPORT_NEW in source:
        print("Caption formatter patch is already applied; no changes made.")
        return

    if IMPORT_NEW not in source:
        if IMPORT_OLD not in source:
            raise SystemExit(
                "Could not find the expected imports in app/services/voice.py. "
                "No files were changed. Please share this file for a safe manual patch."
            )
        source = source.replace(IMPORT_OLD, IMPORT_NEW, 1)

    if OLD_BLOCK not in source:
        raise SystemExit(
            "Could not find the expected create_subtitle block in app/services/voice.py. "
            "No files were changed. Your voice.py may differ from the audited version. "
            "Please share the create_subtitle function for a targeted patch."
        )

    backup = VOICE_FILE.with_suffix(".py.before_caption_formatter.bak")
    if not backup.exists():
        shutil.copy2(VOICE_FILE, backup)

    source = source.replace(OLD_BLOCK, NEW_BLOCK, 1)
    VOICE_FILE.write_text(source, encoding="utf-8")
    print("Caption formatter patch applied successfully.")
    print(f"Original voice.py backup: {backup.name}")
    print("New module: app/services/caption_formatter.py")


if __name__ == "__main__":
    main()
