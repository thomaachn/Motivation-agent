# Motivation Studio — Caption Formatter V2 (phrase-boundary support)

## Why this update is needed

Your Edge TTS diagnostic shows `WordBoundary` cues, but some cue contents contain
multiple words, e.g. `In 2011`, `21 May 2013`, and `10:55 am`. The previous formatter
rejected any cue with more than one whitespace-delimited token, then VideoForge
fell back to sentence-level alignment / Whisper.

V2 accepts both single-word and phrase-level boundary cues. A multiword cue remains
an atomic timed unit: the formatter preserves its original start/end and does not
invent individual word timings inside that cue. It aligns the complete token stream
to the canonical script, groups cues into readable caption blocks, and keeps names,
dates, times, and number/unit pairs together where possible.

## Install

1. Back up `app/services/caption_formatter.py` if it exists.
2. Copy the ZIP's `app/services/caption_formatter.py` into your project at:
   `app/services/caption_formatter.py`.
3. Copy `test/services/test_caption_formatter_phrase_cues.py` into your project's
   `test/services/` directory.
4. Do not replace `voice.py`; this patch preserves the existing V1 integration call.

If the ZIP was extracted into a nested folder, copy the files from that folder into
the corresponding project paths. The project root is the folder containing
`pyproject.toml` and `app/`.

## Run the focused tests

```powershell
python -m pytest -q test/services/test_caption_formatter_phrase_cues.py
```

Expected: `5 passed`.

## Regenerate captions

Use a new task ID and keep the same narration and TTS voice. Inspect the terminal for:

```text
formatted word-level TTS cues into ... readable caption blocks
```

If the formatter returns to sentence-level fallback, do not publish the SRT. Share
the warning and the new `subtitle.srt` so the remaining alignment mismatch can be
identified.

## Limitations

- Does not split a phrase-level cue into fabricated per-word timestamps.
- Preserves script spelling/punctuation after exact normalized token-sequence match.
- Still requires review for speech recognition / TTS pronunciation, content timing,
  and source accuracy.
- `max_words`, `max_chars`, `max_duration`, and `max_gap` are configurable in the
  existing `build_readable_caption_items(...)` integration.
