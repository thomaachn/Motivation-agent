from datetime import timedelta
from types import SimpleNamespace

from app.services.caption_formatter import build_readable_caption_items


def cue(text, start, end):
    return SimpleNamespace(
        content=text,
        start=timedelta(seconds=start),
        end=timedelta(seconds=end),
    )


def body_items(items):
    return [item.splitlines()[2:] for item in items]


def test_phrase_boundaries_are_supported_and_keep_original_interval():
    script = "In 2011, Arunima Sinha reached Mount Everest at 10:55 am."
    cues = [
        cue("In 2011", 0.10, 1.67),
        cue("Arunima", 1.98, 2.58),
        cue("Sinha", 2.58, 3.05),
        cue("reached", 3.05, 3.55),
        cue("Mount", 3.60, 4.00),
        cue("Everest", 4.00, 4.60),
        cue("at", 4.70, 4.90),
        cue("10:55 am", 4.90, 6.20),
    ]

    result = build_readable_caption_items(cues, script)

    assert result is not None
    assert result[0].splitlines()[1].startswith("00:00:00,100 --> ")
    joined = " ".join(" ".join(lines) for lines in body_items(result))
    assert "In 2011," in joined
    assert "10:55 am." in joined
    assert all("00:00:00,000 --> 00:00:00,000" not in item for item in result)


def test_date_and_number_unit_phrase_cues_are_retained():
    script = "On 21 May 2013, she climbed Island Peak, 6,150 metres high."
    cues = [
        cue("On", 0.1, 0.3),
        cue("21 May 2013", 0.3, 1.7),
        cue("she", 1.8, 2.0),
        cue("climbed", 2.0, 2.4),
        cue("Island", 2.4, 2.8),
        cue("Peak", 2.8, 3.2),
        cue("6,150", 3.3, 4.0),
        cue("metres", 4.0, 4.4),
        cue("high", 4.4, 4.7),
    ]

    result = build_readable_caption_items(cues, script)
    assert result is not None
    joined = " ".join(" ".join(lines) for lines in body_items(result))
    assert "21 May 2013," in joined
    assert "6,150 metres" in joined


def test_all_caption_intervals_are_positive_and_monotonic():
    script = "In 2011, Arunima Sinha climbed Mount Everest."
    cues = [
        cue("In 2011", 0.1, 0.8),
        cue("Arunima", 0.9, 1.3),
        cue("Sinha", 1.3, 1.7),
        cue("climbed", 1.8, 2.2),
        cue("Mount", 2.2, 2.6),
        cue("Everest", 2.6, 3.1),
    ]
    result = build_readable_caption_items(cues, script)
    assert result
    previous_end = None
    for item in result:
        start_line = item.splitlines()[1]
        start_srt, end_srt = start_line.split(" --> ")
        assert start_srt != end_srt
        # SRT timestamps are zero-padded and lexicographically sortable.
        if previous_end is not None:
            assert start_srt >= previous_end
        previous_end = end_srt


def test_returns_none_for_missing_or_mismatched_cue_tokens():
    script = "In 2011, Arunima Sinha climbed Everest."
    cues = [cue("In 2011", 0.1, 0.8), cue("Arunima", 0.9, 1.3), cue("Sinha", 1.3, 1.7)]
    assert build_readable_caption_items(cues, script) is None


def test_returns_none_for_invalid_cue_interval():
    script = "Arunima Sinha climbed Everest."
    cues = [
        cue("Arunima", 0.1, 0.5),
        cue("Sinha", 0.6, 0.6),
        cue("climbed", 0.7, 1.0),
        cue("Everest", 1.0, 1.5),
    ]
    assert build_readable_caption_items(cues, script) is None


def test_full_prabhat_debug_cue_sequence_aligns_without_fallback():
    script = (
        "In 2011, Arunima Sinha was pushed from a train after refusing to hand over her gold chain. "
        "A second train on the adjoining track ran over her, and she lost her left leg. "
        "While recovering at AIIMS, she made a decision: she would climb Mount Everest. "
        "After leaving hospital, she completed the basic mountaineering course at the Nehru Institute "
        "of Mountaineering in Uttarkashi. She trained under Bachendri Pal at the Tata Steel Adventure "
        "Foundation and climbed Island Peak, 6,150 metres high, as preparation. On 21 May 2013, "
        "after a 52-day expedition, she reached Everest's summit at 10:55 am, becoming the first "
        "female amputee to climb the mountain."
    )
    cue_texts = [
        "In 2011", "Arunima", "Sinha", "was", "pushed", "from", "a", "train", "after", "refusing",
        "to", "hand", "over", "her", "gold", "chain", "A", "second", "train", "on", "the",
        "adjoining", "track", "ran", "over", "her", "and", "she", "lost", "her", "left", "leg",
        "While", "recovering", "at", "AIIMS", "she", "made", "a", "decision", "she", "would",
        "climb", "Mount", "Everest", "After", "leaving", "hospital", "she", "completed", "the",
        "basic", "mountaineering", "course", "at", "the", "Nehru", "Institute", "of",
        "Mountaineering", "in", "Uttarkashi", "She", "trained", "under", "Bachendri", "Pal", "at",
        "the", "Tata", "Steel", "Adventure", "Foundation", "and", "climbed", "Island", "Peak",
        "6,150", "metres", "high", "as", "preparation", "On", "21 May 2013", "after", "a",
        "52-day", "expedition", "she", "reached", "Everest's", "summit", "at", "10:55 am",
        "becoming", "the", "first", "female", "amputee", "to", "climb", "the", "mountain",
    ]
    cues = [cue(text, i * 0.55, i * 0.55 + 0.42) for i, text in enumerate(cue_texts)]

    result = build_readable_caption_items(cues, script)

    assert result is not None
    rendered = "\n".join(result)
    assert "10:55 am" in rendered
    assert "21 May 2013" in rendered
    assert "6,150 metres" in rendered
    assert "Nehru Institute of Mountaineering" in rendered
    assert "Bachendri Pal" in rendered
    assert all("00:00:00,000 --> 00:00:00,000" not in item for item in result)
