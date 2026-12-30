# Motivation Studio — Narration Engine V4

V4 keeps the existing two-call writer/editor workflow, but no longer assumes the editor is better. It evaluates both drafts using transparent, deterministic heuristics and selects the higher-quality candidate, with a preference for the writer version when the scores are effectively tied.

## What changed

- Adds a persistent `documentary-storytelling-v1` channel writing profile.
- Removes the instruction to force a motivational reflection at the end; the factual achievement may be the ending.
- Scores both writer and editor drafts on story progression, opening specificity, spoken clarity, channel style, ending payoff, duration fit, and a lexical evidence screen.
- Screens script numbers and likely multiword proper names against the evidence pack. This is a warning system, not semantic fact verification.
- Records both candidate scores, breakdowns, warnings, and the selection rationale in `script_quality`.
- Sends compact source titles/publishers to the LLM while retaining full source URLs in the saved draft. This helps keep the upstream prompt within its 2,000-character limit.
- Keeps `human_review_required=true` and `approved_for_render=false` for every generated draft.
- Includes an updated Arunima Sinha evidence pack with the correct name, Nehru Institute of Mountaineering.

## Apply on Windows

1. Back up these four existing files:
   - `motivation_studio/draft.py`
   - `motivation_studio/prompts.py`
   - `motivation_studio/quality.py`
   - `motivation_studio/evidence.py`
2. Extract this ZIP into the project root (the folder containing `motivation_studio.py` and `pyproject.toml`). Allow the four application files to be replaced.
3. The ZIP also contains updated tests. Replace the corresponding files in `test/`:
   - `test/test_motivation_studio.py`
   - `test/test_narration_v3.py`
   - Add `test/test_narration_v4.py`
   The baseline test expectation was updated because V4 correctly rejects an editor rewrite that adds historical claims absent from a generic evidence pack.
4. Copy or keep `examples/first_story_arunima_v4.json` in the project's `examples/` directory.
5. Activate the existing virtual environment:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

6. Run the focused regression suite:

   ```powershell
   python -m pytest -q test/test_motivation_studio.py test/test_narration_v3.py test/test_narration_v4.py
   ```

   Expected result: `28 passed`.

7. Generate a new draft (do not overwrite earlier V2/V3 drafts):

   ```powershell
   python motivation_studio.py draft `
     --evidence examples/first_story_arunima_v4.json `
     --language english `
     --seconds 45 `
     --output storage/motivation/first_story_draft_v4.json
   ```

## Reading the V4 output

- `script`: selected narration for human review.
- `script_versions.writer`: original writer output.
- `script_versions.story_editor`: editor output.
- `script_quality.candidate_evaluations`: separate scores and category breakdowns for both candidates.
- `script_quality.selected_pass`: which candidate was selected and why.
- `script_quality.evidence_screen`: numeric/name mismatches detected by lexical rules.
- `script_quality.factual_verification`: explicit reminder that human source review is still required.

Scores are comparative editing signals, not an objective measure of creativity or truth. The lexical evidence screen cannot reliably detect paraphrased or implied factual errors. Review every final narration against its cited sources before approval or rendering.

## API cost

V4 still makes two Groq generation calls (writer + editor), the same as V3. Scoring and candidate selection run locally and require no extra API call.
