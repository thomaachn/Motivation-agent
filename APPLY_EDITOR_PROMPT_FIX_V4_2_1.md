# Motivation Studio — V4.2.1 editor prompt budget fix

This is a small follow-up patch for a project that already has Motivation Studio V4.2 installed.
It fixes the editor-prompt overflow raised by the Arunima Sinha evidence pack.

## What changed

- Keeps the complete list of verified fact notes, all structured claim constraints, and the complete writer draft in the editor prompt.
- Removes duplicated long editorial instructions from the user prompt because the editor's detailed policy is already supplied separately through `STORY_EDITOR_SYSTEM_PROMPT`.
- Includes the optional free-text editorial note only when it fits. If omitted from the editor prompt, it remains in the original evidence pack and is saved in the generated draft.
- Never silently truncates facts or the generated draft.
- If genuinely oversized input still cannot fit, the error now reports the character counts for the brief, facts, constraints, draft, and total prompt.

For the supplied V4.2 Arunima evidence and the 107-word writer draft from the reported run, the editor prompt is 1,893 characters (under the 2,000-character limit). All seven fact notes, the C1 constraint, and the complete first draft remain present.

## Apply

1. Back up `motivation_studio/prompts.py`.
2. Extract this ZIP into your project root (`D:\personal projects\skillfuel daily`).
3. Allow `motivation_studio/prompts.py` to be replaced.
4. Copy `test/test_narration_v4_2_prompt_budget_fix.py` into your existing `test` folder.
5. Run the focused tests:

   ```powershell
   python -m pytest -q test/test_narration_v4_2.py test/test_narration_v4_2_prompt_budget_fix.py
   ```

6. Retry generation with a new output filename:

   ```powershell
   python motivation_studio.py draft `
     --evidence examples/first_story_arunima_v4_2.json `
     --language english `
     --seconds 45 `
     --output storage/motivation/first_story_draft_v4_2_1.json
   ```

## Important

- Do not change `config.toml` or API keys for this fix.
- Do not shorten or remove facts from the evidence JSON.
- The 2,000-character limit applies to the editor's user prompt; the system prompt remains separately supplied.
- The saved draft still retains the full evidence pack and requires human fact review.

## Validation performed

- Prompt length for the reported Arunima first-draft content: 1,893 characters.
- Confirmed all seven fact IDs, the C1 claim constraint, and the complete writer draft remain in the editor prompt.
- Focused V4.2 and prompt-budget regression tests: 11 passed.
- Combined V3, V4, V4.2 and prompt-budget tests: 24 passed.
- Python compilation passed.
