# Motivation Studio — Speech Director V2 patch

This overlay is based on the public repository at commit `926c2949c3f41da63577b62166084aaa72547bc1`.

## What changes

- Makes the user's tested `balanced_documentary` Dragon HD Omni profile the default.
- Uses `en-US-Andrew:DragonHDOmniLatestNeural` with `temperature=0.8`, `top_p=0.8`, `top_k=30`, and `cfg_scale=1.4`.
- Applies documented sentence-level styles: serious (1.2), reflective (1.2), determined (1.4), confident (1.3), and proud (1.4). The `achievement` intent maps to `proud`.
- Uses `<sub alias="...">` for manually reviewed pronunciation aliases.
- Skips IPA `<phoneme>` entries for Dragon HD Omni, which does not support that element.
- Does not emit unsupported `<break>`, `<prosody>`, or `<emphasis>` elements for Dragon HD Omni. Natural sentence punctuation and Omni style direction are used instead.
- Keeps the legacy Prabhat and Neerja SSML paths for compatibility.
- Preserves Azure word-boundary event capture from the same synthesis request used to create the MP3.
- Adds tests for the default profile, style mapping, unsupported SSML elements, aliases, and parameter validation.

## Apply the patch

1. Commit or stash any local changes first. Keep your current branch `feature/speech-director-v2`.
2. Extract the ZIP into the repository root: `D:\personal projects\skillfuel daily`.
3. Allow the files in `speech_director_v1` to overwrite the corresponding local files.
4. Open PowerShell in `D:\personal projects\skillfuel daily\speech_director_v1` and run:

   ```powershell
   python -m pytest -q
   python -m py_compile .\speech_director\core.py .\speech_director\azure_synth.py .\speech_director_cli.py
   python .\speech_director_cli.py --help
   ```

The patch was tested in an isolated environment: **15 tests passed** and the Python files compiled. It has not yet been tested against the user's Azure resource; no Azure synthesis is performed by the test suite.

## Local SSML check (no Azure credits used)

From `D:\personal projects\skillfuel daily\speech_director_v1`:

```powershell
python .\speech_director_cli.py ssml --plan .\storage\speech\speech_plan.json --output .\storage\speech\speech_directed.ssml
```

The command uses the Balanced Dragon HD Omni voice by default and does not call Azure. Inspect the resulting SSML before synthesis.

## Azure synthesis

Only after the local SSML looks correct, run:

```powershell
python .\speech_director_cli.py synthesize --plan .\storage\speech\speech_plan.json --audio-output .\storage\speech\speech_directed.mp3 --ssml-output .\storage\speech\speech_directed.ssml --cues-output .\storage\speech\word_boundaries.json
```

Credentials continue to be read from the existing local `config.toml`. Do not commit that file or any secrets.

## Important limitations

Dragon HD Omni does not support SSML rate/pitch prosody, fixed-duration break tags, emphasis tags, or IPA phoneme tags. V1 plan fields such as `rate_delta_pct`, `pitch_delta_st`, `pause_before_ms`, and `focus_words` remain readable for backwards compatibility, but the Omni synthesis path does not translate those into unsupported SSML. The Speech Director prompt therefore asks for sentence-level intent rather than those unsupported controls.

A pronunciation alias must be listened to and manually confirmed. The canonical narration and captions continue to use the original spelling.
