from app.utils.utils import split_string_by_punctuations


def test_clock_time_stays_in_one_subtitle_segment():
    text = "she reached Everest's summit at 10:55 am, becoming the first female amputee to climb the mountain."
    assert split_string_by_punctuations(text) == [
        "she reached Everest's summit at 10:55 am",
        "becoming the first female amputee to climb the mountain",
    ]


def test_thousands_separator_and_clock_time_are_preserved():
    text = "Island Peak was 6,150 metres high. She reached the summit at 10:55 am."
    assert split_string_by_punctuations(text) == [
        "Island Peak was 6,150 metres high",
        "She reached the summit at 10:55 am",
    ]


def test_normal_colon_still_splits_subtitle_text():
    text = "First point: preparation matters. Second point: persistence matters."
    assert split_string_by_punctuations(text) == [
        "First point",
        "preparation matters",
        "Second point",
        "persistence matters",
    ]
