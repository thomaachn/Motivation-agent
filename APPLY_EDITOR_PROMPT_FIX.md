# Motivation Studio V4.1 — editor prompt size fix

## Why this patch exists

V4 generated the writer draft successfully, but the editor stage stopped because the combined editor brief exceeded VideoForge's 2,000-character custom-prompt limit. This patch shortens the editor instructions and removes redundant source-ID prose while preserving:

- every complete verified fact text;
- the full first-draft narration;
- the evidence pack's editorial note whenever it fits;
- the existing documentary-style and factuality requirements in the editor system prompt.

The full evidence pack and source records continue to be saved in the output draft. Nothing is deleted from `first_story_arunima_v4.json`.

## Apply the patch

1. Back up `motivation_studio/prompts.py`.
2. Extract this ZIP into the project root:
   `D:\personal projects\skillfuel daily`
3. Allow `motivation_studio/prompts.py` to be replaced.
4. The ZIP also includes a new regression test. Copy it into the existing `test` directory.

No changes are required to `config.toml`, API keys, `draft.py`, or your evidence JSON.

## Run the focused tests

```powershell
python -m pytest -q test/test_narration_editor_prompt_limit.py test/test_narration_v4.py
```

## Retry the same draft command

```powershell
python motivation_studio.py draft `
  --evidence examples/first_story_arunima_v4.json `
  --language english `
  --seconds 45 `
  --output storage/motivation/first_story_draft_v4.json
```

If the destination file already exists, use a new filename such as `first_story_draft_v4_1.json` so the previous attempt is preserved.

## Expected behaviour

The editor prompt for the exact first-draft text shared in the support conversation is 1,944 characters, below the 2,000-character limit. All six facts and the full draft remain in the prompt. If a different story still exceeds the limit after optional editorial-note omission, the code raises a clear error rather than silently truncating facts or narration.

This is a prompt-size fix only; it does not independently verify factual claims or guarantee a better rewrite.
