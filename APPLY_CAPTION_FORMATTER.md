# Motivation Studio — Caption Formatter V1

This patch adds paced, readable caption blocks for TTS providers that expose **word-level timing cues** (including the Edge TTS cue path).

## What it does

- Groups word-level cues into short phrase captions, usually 3–7 words.
- Limits each caption to two lines and approximately 34 characters per line.
- Uses sentence punctuation, timing gaps, cue duration and reading-speed estimates to choose boundaries.
- Keeps detected multiword names, dates, times and number/unit expressions together in the same caption block.
- Preserves the original cue start/end times. It does **not** stretch or invent intra-sentence timings.
- Falls back to the existing sentence-level formatter if cue text does not align one-to-one with the script or the provider supplies phrase-level cues.
- Leaves the written script and audio unchanged.

## Install on Windows / VS Code

1. Back up your project folder or commit your current changes to Git.
2. Extract this ZIP into the project root, for example `D:\personal projects\skillfuel daily`.
3. In the activated `.venv`, run:

   ```powershell
   python .\apply_caption_formatter_patch.py
   ```

   The script makes a one-time backup of `app/services/voice.py` before editing it. If the file does not match the expected source layout, it stops without changing it.
4. Run the formatter unit tests:

   ```powershell
   python -m pytest -q test/services/test_caption_formatter.py
   ```

5. Run the integration test (requires the project's normal TTS dependencies):

   ```powershell
   python -m pytest -q test/services/test_voice_caption_formatting.py
   ```

6. Check syntax:

   ```powershell
   python -m py_compile app/services/caption_formatter.py app/services/voice.py
   ```

## Regenerate captions

Existing SRT files cannot be accurately re-timed into word-level chunks because the old sentence-level file no longer contains the original per-word timestamps. Generate a **new task** so the TTS provider returns fresh word timings:

```powershell
python .\cli.py `
  --video-subject "Arunima Sinha's path to Everest" `
  --video-script $narration `
  --video-terms "Everest climbing,mountaineering training,Himalayan mountains" `
  --video-source pixabay `
  --stop-at subtitle `
  --voice-name "en-IN-PrabhatNeural-Male" `
  --voice-rate 0.95 `
  --voice-volume 1.0 `
  --task-id "arunima-caption-format-01"
```

Use the exact voice identifier that worked in your own voice test. If you auditioned a different Indian English voice, replace the example above. The task produces a new `audio.mp3` and matching `subtitle.srt` under `storage/tasks/arunima-caption-format-01/`.

## Important limitations

- Word-level formatting is used only when every timed cue aligns with a script token. Otherwise, the project safely retains its existing sentence-level path.
- For phrase-level providers, this patch does not invent word timings. Those providers need a separate word-alignment/transcription stage if short phrase captions are required.
- Caption grouping is a readability heuristic. Review the final SRT against the audio, especially proper names and fast passages.
- This patch formats SRT content and timing only. Visual styling (font, position, outline, highlighted words) remains a video-rendering setting and is not changed here.
