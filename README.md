# Motivation Studio

An English-first (with optional Malayalam) motivational Shorts/Reels workflow built
on the supplied VideoForge rendering engine.

**Start here:** [README_MOTIVATION_STUDIO.md](README_MOTIVATION_STUDIO.md)

The MVP accepts an evidence pack for a real-life story, generates a short narration,
requires human review, and then uses VideoForge to create a vertical 9:16 video with
stock footage, voiceover and captions. It does not publish automatically.

The original VideoForge documentation is preserved at
[`docs/VIDEOFORGE_UPSTREAM_README.md`](docs/VIDEOFORGE_UPSTREAM_README.md).

## Important

- Use Python 3.11 or 3.12; the supplied project metadata excludes Python 3.13.
- Add your own licensed caption fonts to `resource/fonts/`.
- Music is disabled by default. Add only music you own or have licensed.
- Research is currently supplied as source-linked fact notes; automated web research
  and independent claim verification are future work.
- Do not commit `config.toml`, API keys, downloaded footage or generated videos.
