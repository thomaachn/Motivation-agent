# Apply the Motivation Studio narration upgrade

This is a small source-code patch for an existing Motivation Studio project. It does
not include or replace `config.toml`, API keys, your evidence files, `.venv`, or
rendered videos.

## Apply on Windows

1. Download `motivation-studio-narration-upgrade.zip`.
2. Extract its contents directly into the root of your existing project folder
   (the folder containing `motivation_studio.py` and `pyproject.toml`).
3. Allow Windows to overwrite the matching source files.
4. In the VS Code terminal, activate your existing environment:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

5. Run the focused tests:

   ```powershell
   python -m pytest -q test/test_motivation_studio.py
   ```

6. Generate a new draft from your existing Arunima evidence file:

   ```powershell
   python motivation_studio.py draft `
     --evidence examples/first_story.json `
     --language english `
     --seconds 45 `
     --output storage/motivation/first_story_draft_v2.json
   ```

The new draft uses two LLM calls: a writer pass and a dedicated story-editor pass.
It saves both versions under `script_versions.writer` and
`script_versions.story_editor`. The top-level `script` is the editor's version and
is the text used by the renderer. `script_quality.warnings` contains generic-phrase and duration-fit flags for human
review; it does not certify facts.

Do not approve or render a script until you have reviewed the final narration and
checked the evidence against the listed sources. The patch does not change your
API configuration or publish anything automatically.
