# Motivation Studio – Subtitle Alignment Safety Fix

## What this fixes

The upstream `app/services/subtitle.py` correction routine could append remaining
script lines with `00:00:00,000 --> 00:00:00,000` when it ran out of timed Whisper
segments. That is the source of the zero-duration final subtitle observed in the
Arunima Sinha SRT.

This patch changes the behavior to be safe:
- Keep the original Whisper SRT if the script has unmatched trailing lines.
- Do not invent timestamps or silently stretch an earlier caption.
- Validate all corrected SRT timings before writing the corrected file.
- Preserve normal correction when all script lines can be aligned.

The original evidence pack and narration are unaffected.

## Apply

1. Back up `app/services/subtitle.py` and `test/services/test_subtitle.py`.
2. Extract this ZIP into the project root (`D:\personal projects\skillfuel daily`).
3. Allow these two files to be replaced:
   - `app/services/subtitle.py`
   - `test/services/test_subtitle.py`
4. Run:

```powershell
python -m pytest -q test/services/test_subtitle.py
```

This is a defensive alignment fix. If the script cannot be aligned to the timed
Whisper output, the original Whisper captions are preserved and a warning is
logged. Review the final SRT before publishing.
