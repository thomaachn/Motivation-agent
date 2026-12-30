# Apply Motivation Studio narration upgrade v3

This patch improves the writer/editor briefs, adds phrase-level style warnings, and prevents the editor pass from being selected when it introduces more known over-written phrases than the writer draft. It does **not** automatically verify historical facts; human review remains mandatory.

## Apply on Windows

1. Back up these existing files:
   - `motivation_studio/prompts.py`
   - `motivation_studio/quality.py`
   - `motivation_studio/draft.py`
2. Extract this ZIP into the project root (the folder containing `motivation_studio.py` and `pyproject.toml`) and allow the three Python files to be replaced.
3. Copy `examples/first_story_arunima_v2.json` into your project's `examples` folder.
4. Activate your existing virtual environment:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

5. Run the focused test suite:

   ```powershell
   python -m pytest -q test/test_motivation_studio.py test/test_narration_v3.py
   ```

6. Generate a separate draft using the expanded evidence pack:

   ```powershell
   python motivation_studio.py draft `
     --evidence examples/first_story_arunima_v2.json `
     --language english `
     --seconds 45 `
     --output storage/motivation/first_story_draft_v3.json
   ```

The output preserves both LLM versions, records which version was selected, and includes style warnings. A simple phrase scanner can catch some overwriting, but it cannot prove that every historical claim is supported. Check the script against the sources and approve it manually before rendering.
