from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from app.services import voice


def test_create_subtitle_uses_phrase_captions_from_word_level_cues():
    script = (
        "Arunima Sinha trained under Bachendri Pal at the Nehru Institute "
        "of Mountaineering in Uttarkashi. She climbed Island Peak before Everest."
    )
    cues = []
    current = 0.0
    for token in script.split():
        cues.append(
            SimpleNamespace(
                content=" " + token,
                start=timedelta(seconds=current),
                end=timedelta(seconds=current + 0.28),
            )
        )
        current += 0.36

    with TemporaryDirectory() as temp_dir:
        subtitle_file = Path(temp_dir) / "captions.srt"
        voice.create_subtitle(
            sub_maker=SimpleNamespace(cues=cues),
            text=script,
            subtitle_file=str(subtitle_file),
        )
        content = subtitle_file.read_text(encoding="utf-8")

    assert "Arunima Sinha" in content
    assert "Bachendri Pal" in content
    assert "Nehru Institute" in content
    assert "Island Peak" in content
    assert content.count(" --> ") > 2
    assert "00:00:00,000 --> 00:00:00,000" not in content

    for block in (part for part in content.strip().split("\n\n") if part.strip()):
        assert len(block.splitlines()[2:]) <= 2
