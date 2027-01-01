# Motivation Studio – Speech Director V1

This is an additive first version of an intent-aware narration stage. It does **not** replace or edit the approved narration, and it does not modify VideoForge's existing `voice.py` or CLI.

## What it does

1. Splits the approved script into sentences without asking an LLM to rewrite them.
2. Reuses the LLM provider already configured in `config.toml` (Groq in the current setup) to assign intent, delivery notes, restrained rate/pitch changes, pauses, focus words, and a pronunciation watchlist.
3. Validates that every sentence has exactly one direction and copies the original sentence text into the plan itself.
4. Builds SSML for Azure Speech using pauses, conservative prosody, moderate emphasis on selected focus words, and optional pronunciation aliases/IPA.
5. Synthesizes audio through the Azure Speech SDK and captures word-boundary events from the same synthesis request.

## Voice capability notes

- `en-IN-PrabhatNeural`: V1 uses generic SSML rate, pitch, pauses and emphasis. The current Microsoft voice table does not list named speaking styles for Prabhat, so the code does not send `mstts:express-as` styles to it.
- `en-IN-NeerjaNeural`: the current Microsoft voice table documents `empathetic`, `newscast`, and `cheerful`. V1 maps reflective intent to `empathetic` and factual intent to `newscast` only.
- Edge TTS does not consume the SSML produced here. Use Azure Speech SSML synthesis for this stage.

The model-generated plan is delivery metadata, not proof that the voice has human-level semantic understanding. Listen to the result and keep human approval in the workflow.

## Install

Copy these into the root of your existing project (merge folders; do not replace existing files):

- `speech_director/`
- `speech_director_cli.py`
- `examples/pronunciation_dictionary.json`
- `examples/arunima_narration.txt`
- `examples/arunima_speech_plan_preview.json` (optional preview only)

No existing source file is overwritten.

## Step A – Create a direction plan

```powershell
python .\speech_director_cli.py plan `
  --script-file examples\arunima_narration.txt `
  --locale en-IN `
  --output storage\speech\arunima_speech_plan.json
```

You can also point `--draft-json` to a generated draft JSON containing a `script` field.

This stage uses the LLM provider already configured in `config.toml`. No new LLM subscription or API key is introduced. It produces a plan only; it does not synthesize audio yet.

Open `storage\speech\arunima_speech_plan.json` and review the sentence-level intent/delivery notes. `source_script` and every segment's `text` must remain unchanged.

## Step B – Preview the SSML without Azure

```powershell
python .\speech_director_cli.py ssml `
  --plan storage\speech\arunima_speech_plan.json `
  --voice en-IN-PrabhatNeural `
  --output storage\speech\arunima_prabhat.ssml
```

This is local XML generation; it makes no TTS request. Open the `.ssml` file to inspect the pauses, prosody and emphasis tags.

## Step C – Configure Azure Speech (needed for intent-directed SSML synthesis)

Your existing `config.toml` already contains:

```toml
[azure]
speech_key = ""
speech_region = ""
```

Create an Azure Speech resource, then put its key and region into those two settings. Keep `config.toml` out of Git and never paste the key into chat/Copilot.

Microsoft's published F0 tier currently lists 500,000 standard neural TTS characters free per month; check current regional terms and quotas before relying on it: https://azure.microsoft.com/en-in/pricing/details/speech/.

## Step D – Synthesize directed speech and capture word timing

```powershell
python .\speech_director_cli.py synthesize `
  --plan storage\speech\arunima_speech_plan.json `
  --voice en-IN-PrabhatNeural `
  --pronunciation-file examples\pronunciation_dictionary.json `
  --audio-output storage\speech\arunima_prabhat_directed.mp3 `
  --ssml-output storage\speech\arunima_prabhat_directed.ssml `
  --cues-output storage\speech\arunima_prabhat_word_boundaries.json
```

The outputs are:

- MP3 audio.
- The exact SSML sent to Azure.
- Word-boundary cue JSON from that same synthesis request.

You can audition the documented style-enabled Indian-English voice with `--voice en-IN-NeerjaNeural`. It is a female voice and will use supported `empathetic`/`newscast` styles where the speech plan requests them. Prabhat remains the first male-voice option; its delivery direction is implemented with prosody, pauses and emphasis rather than named styles.

## Pronunciation dictionary

`examples/pronunciation_dictionary.json` starts empty deliberately. Add a pronunciation only after listening and confirming it with a reliable speaker/source. Each entry must contain exactly one of:

```json
{"written": "AIIMS", "alias": "Aims"}
```

or

```json
{"written": "some term", "ipa": "..."}
```

The captions continue to use the original written spelling. Do not add guessed IPA values.

## Tests

```powershell
python -m pytest -q tests/test_speech_director.py
```

The 11 tests validate planning, preservation of the exact narration, capability-aware styles, SSML generation, pronunciation aliases, and safe bounds on delivery controls. They do not test a live Azure account or the acoustic quality of a voice.
