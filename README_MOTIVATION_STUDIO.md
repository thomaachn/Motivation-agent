# Motivation Studio — MVP overlay for VideoForge

Motivation Studio turns a **source-backed real-life story** into an editable
30–60 second vertical video with narration, stock footage and captions. It is
English-first, with Malayalam support as an optional second language.

This is an MVP overlay on the supplied VideoForge project. It keeps VideoForge's
existing script/voice/footage/subtitle/rendering services and adds an evidence-pack
workflow plus a mandatory human-approval step before rendering.

## What is included

- `motivation_studio/evidence.py`: validates that every fact points to at least
  one source record and that all source URLs are HTTP(S).
- `motivation_studio/draft.py`: runs a writer pass followed by a separate story-editor pass.
- `motivation_studio/prompts.py`: documentary-style writing and editing briefs with
  English/Malayalam duration guidance.
- `motivation_studio/quality.py`: rejects common AI refusals and template placeholders,
  counts narration words, and flags generic motivational phrases for human review.
- `motivation_studio/render.py`: sends an approved script through VideoForge's
  existing footage, TTS, subtitle and FFmpeg pipeline.
- `motivation_studio.py`: command-line launcher.
- `examples/story_evidence.template.json`: template for verified facts and sources.

Automatic publishing is deliberately disabled (the wrapper temporarily disables
VideoForge's Upload-Post auto-upload switch while rendering). Music is off by
default. The derivative starter omits bundled MP3s and font binaries because the
uploaded archive did not include separate, verifiable usage terms for those assets.
Add only music and fonts that you have the right to use.

## Requirements

- Python **3.11 or 3.12**. The supplied `pyproject.toml` explicitly excludes
  Python 3.13, even though the current workspace used for the source inspection
  had Python 3.13.
- FFmpeg available on PATH.
- A text-generation API key configured in `config.toml`.
- A Pixabay, Pexels or Coverr API key for stock footage.
- For the default official Azure Speech voice, an Azure Speech key and region.
- For Malayalam captions, a Malayalam-capable font installed under
  `resource/fonts/` (for example, Noto Sans Malayalam from its official source).

## Setup (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e .
Copy-Item config.example.toml config.toml
```

You can use `uv sync --frozen` instead of `pip install -e .` if you already use
uv and have Python 3.11 or 3.12 installed.

## Configure APIs

Edit `config.toml`:

1. Set `llm_provider = "groq"` and fill `groq_api_key` (or configure another
   provider supported by VideoForge).
2. Add a key to `pixabay_api_keys` (or configure Pexels/Coverr).
3. Under `[azure]`, fill `speech_key` and `speech_region` for official Azure TTS.
4. Keep `subtitle_provider = "edge"` when using Azure/Edge TTS boundary data.

The included `--tts-provider edge` mode uses the Edge Read Aloud service through
`edge-tts`; it is useful for a technical smoke test but is not the preferred
choice for a monetized channel. Check the relevant provider terms before
commercial use. The default `azure` mode uses the official Azure Speech SDK and
requires Azure credentials. Provider quotas, free grants and prices can change;
check the provider's current terms before relying on a free allowance.

## Step 1 — Prepare a verified story evidence pack

Copy `examples/story_evidence.template.json` and replace every placeholder.
Use facts that are directly supported by the cited sources. Each fact must
reference one or more source IDs. Prefer primary sources, official biographies,
interviews, institutional records and reputable reporting. The tool validates
source IDs and URL format; it does **not** independently prove that a source
supports a claim. A human must check the source content.

## Step 2 — Generate a narration draft

```powershell
python motivation_studio.py draft `
  --evidence examples/my_story.json `
  --language english `
  --seconds 45 `
  --output storage/motivation/my_story_draft.json
```

For Malayalam:

```powershell
python motivation_studio.py draft --evidence examples/my_story.json --language malayalam --seconds 45 --output storage/motivation/my_story_ml.json
```

Open the generated JSON and review the `script`, `script_versions`, all facts and
all sources. The `writer` version is the first model response; `story_editor` is the
polished version used by the renderer. `script_quality.warnings` flags possible
duration-fit or generic-phrase issues, but it is not a factual verification system.
The draft is not considered approved automatically.

## Step 3 — Render only after human review

```powershell
python motivation_studio.py render `
  --draft storage/motivation/my_story_draft.json `
  --approve `
  --video-source pixabay `
  --tts-provider azure
```

For Malayalam, ensure the Noto Sans Malayalam font file is present in
`resource/fonts/`, then pass its filename with `--font-name`:

```powershell
python motivation_studio.py render --draft storage/motivation/my_story_ml.json --approve --video-source pixabay --tts-provider azure --font-name NotoSansMalayalam-Regular.ttf
```

Default voices:

- English: `en-US-GuyNeural-V2-Male` (Azure) or `en-US-GuyNeural-Male` (Edge).
- Malayalam: `ml-IN-MidhunNeural-V2-Male` (Azure) or `ml-IN-MidhunNeural-Male` (Edge).

Use `--voice-name` to select another supported voice. Azure mode requires the
`[azure]` credentials; Edge mode does not use those credentials.

The rendered MP4 and `motivation_manifest.json` are saved under the VideoForge
`storage/tasks/<task_id>/` directory. No video is uploaded automatically.

## Narration quality workflow

Each draft now uses two LLM calls: a writer pass to build the story and a separate
editor pass to improve the hook, narrative progression, spoken rhythm, specificity
and ending. The editor is instructed to preserve source boundaries, avoid generic
motivational slogans, and remove unsupported drama. The first and edited versions
are both saved so a human can compare them. This uses more API tokens than a single
pass, but makes the writing workflow easier to inspect and improve.

The quality guard rejects obvious unfilled template placeholders and common refusal
messages instead of saving them as successful drafts. It also reports approximate
word count and editorial warnings. These checks do not prove factual accuracy; a
human must still open the cited sources and review the narration.

## First MVP limitations

1. Story research is supplied through the evidence pack. Automated web research
   and independent claim verification are intentionally not implemented yet.
2. Stock footage is selected from search terms generated by VideoForge. The
   current `MaterialInfo` format does not preserve all provider title/licence
   metadata, so asset-level provenance logging must be improved before a
   monetized publishing workflow.
3. The Malayalam font is not bundled. Add a properly licensed font yourself.
4. Voice and footage APIs require network access and credentials.
5. The project has only been syntax-checked in this workspace. A full runtime
   test is still pending because the workspace cannot download the pinned Python
   interpreter and dependencies. Use Python 3.11/3.12 for local validation.

## Source modifications in this starter

The uploaded `app/services/video.py` contained multiple unprefixed prose lines
inside comment blocks, causing Python syntax errors. The starter copy repairs
those comment markers without changing the executable statements. The original
uploaded ZIP remains untouched.
