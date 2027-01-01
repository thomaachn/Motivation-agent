# Motivation Studio — Time Caption Alignment Hotfix

This narrowly fixes a confirmed subtitle alignment bug: `split_string_by_punctuations()` treated the colon in a time such as `10:55 am` as a sentence break. The Edge TTS cue stream contains the time as one token/phrase, so the matcher could not match separate expected fragments (`10` and `55 am`) and fell back to Whisper.

## Apply

1. Extract this ZIP into the Motivation Studio project root.
2. Run:

   ```powershell
   python .\apply_time_caption_alignment_fix.py
   ```

   It makes a backup of `app/utils/utils.py` before editing it.
3. Run:

   ```powershell
   python -m pytest -q test/services/test_time_caption_alignment.py
   ```

4. Generate a new task with a fresh task ID. Keep the same script and voice for a fair comparison.

## What changes

- `10:55 am` stays together during the punctuation split used by subtitle alignment.
- Existing thousands-separator handling such as `6,150` remains intact.
- Other colons, such as sentence labels `First point:`, still create breaks.

This hotfix addresses the specific fallback observed in the supplied log. It does not yet guarantee the word-level caption formatter will activate; that formatter has a stricter one-to-one cue/script-token check and may need a separate compatibility improvement based on actual Edge TTS cue metadata. The patch does not alter narration, audio or visual caption styling.
