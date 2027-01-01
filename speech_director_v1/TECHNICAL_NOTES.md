# Technical notes

- The Speech Director returns sentence-indexed direction metadata, not rewritten prose.
- The SSML renderer uses W3C/Azure-supported `break`, `prosody`, and `emphasis` plus optional Azure `mstts:express-as` for only documented voice/style combinations.
- Pronunciation aliases and IPA are optional human-maintained overrides. No IPA is guessed by the model.
- Azure SDK word-boundary callbacks are saved in JSON alongside the output MP3 so the later caption stage can align to the same synthesis.
- Current standard en-IN voice capabilities are documented in Microsoft's Language and Voice Support table. For en-IN-PrabhatNeural, no named speaking style is listed; for en-IN-NeerjaNeural, the listed styles include `cheerful`, `empathetic`, and `newscast`.
