# VideoForge source audit and Motivation Studio starter report

## Source received

- Uploaded archive: `videoforge-main.zip`
- Archive size: approximately 56 MB
- Archive listing: 143 files
- Project metadata: VideoForge 1.3.0, MIT license
- Declared Python range: `>=3.11,<3.13` (Python 3.11 or 3.12)

The original uploaded ZIP is not modified. The starter is a separate working copy.

## Main findings

1. The repository already contains a modular video pipeline: LLM script generation, search-term generation, stock-footage retrieval, TTS, subtitle generation and FFmpeg/MoviePy composition.
2. The CLI entry point is `cli.py`; `main.py` launches the FastAPI application. The upstream README's quick-start command and JSON config filename do not match the current code: it refers to `main.py --topic` and `config.example.json`, while the current files provide `cli.py` with `--video-subject` and `config.example.toml`.
3. The supplied `app/services/video.py` had multiple prose lines inside code blocks that were missing comment markers. Those lines caused syntax errors. The Motivation Studio copy repairs comment markers only; executable statements in that file were not changed.
4. The source archive included MP3 and font binaries without separate, verifiable per-asset usage terms in the archive. The derivative starter omits those binaries. Add only music and fonts that you have permission to use.
5. The upstream material model does not retain sufficient per-clip licence/provenance information for a robust publishing audit. The starter warns about this; a complete asset-rights register is future work.

## What was added

- `motivation_studio/evidence.py`: validates source records, fact records, source IDs and HTTP(S) URL shapes. This validates structure only; it does not verify that a cited source truly supports a claim.
- `motivation_studio/prompts.py`: English and Malayalam narration instructions, duration guidance, anti-hallucination instructions and source-text prompt-injection handling.
- `motivation_studio/draft.py`: generates a narration draft using the LLM provider configured in VideoForge.
- `motivation_studio/render.py`: renders a human-approved draft through the existing VideoForge pipeline; supports Pixabay/Pexels/Coverr and Azure/Edge voice configuration. Automatic Upload-Post publishing is temporarily disabled during this workflow. Music is off by default.
- `motivation_studio/cli.py` and `motivation_studio.py`: `draft` and `render` commands.
- `examples/story_evidence.template.json`: source-linked evidence-pack template.
- `README_MOTIVATION_STUDIO.md`: setup and operating instructions.
- `NOTICE.md`: upstream source and asset notice.

## Validation performed

- `python -m compileall -q app motivation_studio motivation_studio.py webui/Main.py`: passed.
- `pytest -q test/test_motivation_studio.py`: 7 passed.
- `python motivation_studio.py --help`: passed.
- `python motivation_studio.py draft --help`: passed.
- `python motivation_studio.py render --help`: passed.

## Not yet validated

- The full upstream test suite was not run successfully. The workspace lacks several declared runtime packages, including Streamlit, Edge TTS, Faster-Whisper, LiteLLM, Azure Speech SDK, DashScope and Google Generative AI.
- The workspace has Python 3.13.5, which is outside the project's declared Python range. Installing Python 3.11 from the network was blocked, so the supported interpreter environment could not be created here.
- No real LLM, TTS, stock-footage or end-to-end render test was performed. The required provider credentials are not configured.
- Automated web research and independent claim verification are not implemented. The first MVP requires a human-prepared evidence pack and human review of the generated narration.
- The asset manifest does not yet record all provider-specific licence fields. Check every downloaded clip and music track against its current licence before publication.

## Recommended next step

Set up the project in Python 3.11 or 3.12, add your own API credentials and licensed caption fonts, then run a single English 45-second story through `draft`, review it, and only then run `render`. Do not enable automated publishing until we add asset-level rights tracking and complete runtime tests.
