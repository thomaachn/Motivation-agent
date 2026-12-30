# Motivation Studio — Narration Engine V4.2

This is a patch for an existing Motivation Studio project. It is not a full project archive.
It builds on V4.1 and keeps the two-call writer/editor workflow (no additional LLM call).

## What changed

1. **Evidence-pack claim constraints**: optional `claim_constraints` can specify wording that the provided sources do not support. The loader validates the constraint IDs, phrases, severity, and source references.
2. **Event-order risk screening**: the local quality screen flags exact restricted phrases before candidate selection. This is a targeted lexical guardrail, not semantic fact verification.
3. **Safer candidate selection**: high-severity restricted claims take priority over score. Otherwise, the editor can be selected with a 0.5-point improvement only when it does not add evidence or style flags.
4. **Honest score labelling**: the saved JSON labels the score as a heuristic comparison, not a calibrated quality or factuality score.
5. **Arunima evidence update**: adds a Rajya Sabha record for the second train on the adjoining track and a constraint against saying the first train stopped.
6. **Prompt budget**: the updated evidence/context and editor brief stay within VideoForge's 2,000-character limit for the included example.

## Apply the patch

1. Back up your current project folder or at least these files:
   - `motivation_studio/draft.py`
   - `motivation_studio/evidence.py`
   - `motivation_studio/prompts.py`
   - `motivation_studio/quality.py`
   - `test/test_narration_v4.py`
2. Extract this ZIP into your project root (`D:\personal projects\skillfuel daily` in the current setup), preserving the folders and allowing those files to be replaced.
3. Keep your existing `config.toml`, `.venv`, and API keys unchanged.
4. The ZIP includes `examples/first_story_arunima_v4_2.json`. Use this file for the next Arunima test; your older evidence file is preserved.
5. Run the focused tests:

   ```powershell
   python -m pytest -q test/test_motivation_studio.py test/test_narration_v3.py test/test_narration_v4.py test/test_narration_v4_2.py
   ```

6. Generate a new draft without overwriting older versions:

   ```powershell
   python motivation_studio.py draft `
     --evidence examples/first_story_arunima_v4_2.json `
     --language english `
     --seconds 45 `
     --output storage/motivation/first_story_draft_v4_2.json
   ```

## What to inspect in the output

- `engine_version` should be `4.2`.
- `script_quality.evaluation_version` should be `narration-v4.2-heuristic`.
- `script_quality.evidence_screen.restricted_claims` should report any explicit claim-constraint matches.
- The script should not say that the first train stopped when she refused the chain.
- `approved_for_render` must remain `false` until a person checks every material claim against its source.

## Important limitations

- Exact phrase constraints catch only known wording. A paraphrased incorrect claim can still pass.
- The number/name screen is lexical, not semantic.
- The 0–100 score is a comparison aid, not an objective measure of quality, truth, or monetisation readiness.
- Human fact review remains mandatory.

## Validation performed for this patch

- Python compilation passed.
- 37 tests passed in the isolated patch workspace, using the starter project's rendering module for the base tests. The full application was not run end-to-end and no video was rendered here.
