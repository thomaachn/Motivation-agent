from __future__ import annotations

import shutil
from pathlib import Path

PATCH_DIR = Path(__file__).resolve().parent
SOURCE_MODULE = PATCH_DIR / "app" / "services" / "caption_formatter.py"
SOURCE_TEST = PATCH_DIR / "test" / "services" / "test_caption_formatter_phrase_cues.py"


def find_project_root() -> Path | None:
    for candidate in (PATCH_DIR, *PATCH_DIR.parents):
        if (candidate / "pyproject.toml").is_file() and (
            candidate / "app" / "services" / "voice.py"
        ).is_file():
            return candidate
    return None


def main() -> None:
    root = find_project_root()
    if root is None:
        raise SystemExit(
            "Could not locate your Motivation Studio project. Run this installer "
            "from inside the extracted patch folder, which must be inside or under "
            "the project folder containing pyproject.toml and app/services/voice.py."
        )

    if not SOURCE_MODULE.is_file() or not SOURCE_TEST.is_file():
        raise SystemExit("Patch files are incomplete. Re-extract the full ZIP and retry.")

    voice_file = root / "app" / "services" / "voice.py"
    voice_source = voice_file.read_text(encoding="utf-8")
    if "build_readable_caption_items(" not in voice_source:
        raise SystemExit(
            "Your app/services/voice.py does not appear to have the earlier caption "
            "formatter integration. No files were changed. Apply Caption Formatter V1 "
            "integration first, then rerun this patch."
        )

    target_module = root / "app" / "services" / "caption_formatter.py"
    target_test = root / "test" / "services" / "test_caption_formatter_phrase_cues.py"
    target_module.parent.mkdir(parents=True, exist_ok=True)
    target_test.parent.mkdir(parents=True, exist_ok=True)

    if target_module.exists():
        backup = target_module.with_suffix(".py.before_phrase_boundary_v2.bak")
        if not backup.exists():
            shutil.copy2(target_module, backup)
        print(f"Existing formatter backed up to: {backup.relative_to(root)}")

    shutil.copy2(SOURCE_MODULE, target_module)
    shutil.copy2(SOURCE_TEST, target_test)

    print("Caption Formatter V2 installed successfully.")
    print(f"Project root: {root}")
    print("Updated: app/services/caption_formatter.py")
    print("Added: test/services/test_caption_formatter_phrase_cues.py")
    print("No changes made to voice.py, config.toml, or API credentials.")


if __name__ == "__main__":
    main()
