from speech_director.azure_synth import (
    _plan_sentence_pause_insertions,
    _shift_cue_times,
)


def _sample_cues():
    return [
        {"text": "First", "start_seconds": 0.0, "duration_seconds": 0.5},
        {"text": ".", "start_seconds": 0.5, "duration_seconds": 0.0},
        {"text": "Second", "start_seconds": 1.0, "duration_seconds": 0.4},
        {"text": ".", "start_seconds": 1.4, "duration_seconds": 0.0},
    ]


def test_pause_insertion_only_adds_missing_silence():
    segments = [
        {"text": "First.", "target_gap_after_ms": 1200},
        {"text": "Second."},
    ]
    insertions, warnings = _plan_sentence_pause_insertions(segments, _sample_cues())

    assert not warnings
    assert len(insertions) == 1
    assert insertions[0]["natural_gap_ms"] == 500
    assert insertions[0]["target_gap_ms"] == 1200
    assert insertions[0]["insert_ms"] == 700


def test_no_silence_is_added_when_natural_gap_meets_target():
    segments = [
        {"text": "First.", "target_gap_after_ms": 400},
        {"text": "Second."},
    ]
    insertions, warnings = _plan_sentence_pause_insertions(segments, _sample_cues())

    assert not warnings
    assert len(insertions) == 1
    assert insertions[0]["insert_ms"] == 0


def test_shift_cues_moves_only_events_after_sentence_boundary():
    cues = _sample_cues()
    insertions = [{"cue_index": 1, "insert_ms": 700}]

    shifted = _shift_cue_times(cues, insertions)

    assert shifted[0]["start_seconds"] == 0.0
    assert shifted[1]["start_seconds"] == 0.5
    assert shifted[2]["start_seconds"] == 1.7
    assert shifted[3]["start_seconds"] == 2.1
    assert cues[2]["start_seconds"] == 1.0  # input cues are not mutated


def test_pause_processing_fails_closed_when_sentence_cues_do_not_match():
    segments = [
        {"text": "First.", "target_gap_after_ms": 1200},
        {"text": "Second."},
    ]
    cues = _sample_cues()[:2]

    insertions, warnings = _plan_sentence_pause_insertions(segments, cues)

    assert insertions == []
    assert warnings
    assert "were left unmodified" in warnings[0]
