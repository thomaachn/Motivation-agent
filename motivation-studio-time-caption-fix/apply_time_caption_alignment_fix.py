from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "app" / "utils" / "utils.py"

INSERT_BEFORE = "        if char not in const.PUNCTUATIONS:\n"
NEW_BLOCK = '''        if char == ":" and previous_char.isdigit() and next_char.isdigit():
            # A colon between digits is part of a clock time (e.g. "10:55 am"),
            # not a subtitle sentence boundary. Splitting it creates separate
            # expected lines "10" and "55 am" that Edge TTS word cues cannot match.
            txt += char
            continue

'''



def main() -> None:
    if not TARGET.is_file():
        raise SystemExit(
            "Could not find app/utils/utils.py. Extract this patch into the project root."
        )
    source = TARGET.read_text(encoding="utf-8")
    if 'if char == ":" and previous_char.isdigit() and next_char.isdigit():' in source:
        print("Time-colon subtitle alignment fix is already applied; no changes made.")
        return
    if INSERT_BEFORE not in source:
        raise SystemExit(
            "Could not find the expected punctuation splitter in utils.py. "
            "No files were changed. Please share split_string_by_punctuations() for a targeted patch."
        )
    backup = TARGET.with_suffix(".py.before_time_caption_fix.bak")
    if not backup.exists():
        shutil.copy2(TARGET, backup)
    TARGET.write_text(source.replace(INSERT_BEFORE, NEW_BLOCK + INSERT_BEFORE, 1), encoding="utf-8")
    print("Time-colon subtitle alignment fix applied.")
    print(f"Backup: {backup.name}")


if __name__ == "__main__":
    main()
