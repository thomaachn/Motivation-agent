import re
import unittest
from datetime import timedelta
from types import SimpleNamespace

from app.services.caption_formatter import build_readable_caption_items


def make_word_cues(text, word_duration=0.24, gap=0.10, start=0.0):
    cues = []
    current = start
    for token in text.split():
        cues.append(
            SimpleNamespace(
                content=" " + token,
                start=timedelta(seconds=current),
                end=timedelta(seconds=current + word_duration),
            )
        )
        current += word_duration + gap
    return cues


def parse_srt_items(items):
    parsed = []
    for item in items:
        lines = item.strip().splitlines()
        parsed.append((lines[1], "\n".join(lines[2:])))
    return parsed


class TestCaptionFormatter(unittest.TestCase):
    def test_groups_word_cues_into_readable_two_line_max_captions(self):
        script = (
            "Arunima Sinha trained under Bachendri Pal at the Nehru Institute "
            "of Mountaineering in Uttarkashi. She climbed Island Peak, 6,150 metres, "
            "before Everest at 10:55 am."
        )
        items = build_readable_caption_items(make_word_cues(script), script)

        self.assertIsNotNone(items)
        parsed = parse_srt_items(items)
        self.assertGreater(len(parsed), 3)
        for _, caption in parsed:
            self.assertLessEqual(len(caption.splitlines()), 2)
            self.assertTrue(all(len(line) <= 34 for line in caption.splitlines()))
            self.assertLessEqual(len(caption.replace("\n", " ").split()), 7)
            self.assertTrue(caption.strip())

    def test_protected_names_dates_times_and_measurements_stay_in_same_caption(self):
        script = (
            "Arunima Sinha trained under Bachendri Pal at the Nehru Institute "
            "of Mountaineering in Uttarkashi on 21 May 2013. She climbed Island "
            "Peak, 6,150 metres, before Everest at 10:55 am."
        )
        items = build_readable_caption_items(make_word_cues(script), script)
        captions = [caption for _, caption in parse_srt_items(items)]

        def same_caption(phrase):
            return any(phrase in caption.replace("\n", " ") for caption in captions)

        for phrase in (
            "Arunima Sinha",
            "Bachendri Pal",
            "Nehru Institute of Mountaineering",
            "Island Peak",
            "21 May 2013",
            "6,150 metres",
            "10:55 am",
        ):
            with self.subTest(phrase=phrase):
                self.assertTrue(same_caption(phrase), phrase)

    def test_line_wrap_prefers_not_to_split_a_proper_name(self):
        script = "In 2011, Arunima Sinha was pushed from a train after a chain-snatching attempt."
        items = build_readable_caption_items(make_word_cues(script), script)
        captions = [caption for _, caption in parse_srt_items(items)]
        for caption in captions:
            if "Arunima" in caption:
                self.assertIn("Arunima Sinha", caption.replace("\n", " "))
                self.assertNotIn("Arunima\nSinha", caption)

    def test_preserves_word_cue_timestamps_and_never_creates_zero_duration(self):
        script = "Arunima Sinha climbed Island Peak before reaching Everest."
        cues = make_word_cues(script, word_duration=0.31, gap=0.08, start=2.4)
        items = build_readable_caption_items(cues, script)
        parsed = parse_srt_items(items)

        self.assertTrue(parsed)
        first_start = parsed[0][0].split(" --> ")[0]
        self.assertEqual(first_start, "00:00:02,400")
        for timing, _ in parsed:
            start, end = timing.split(" --> ")
            self.assertNotEqual(start, end)

    def test_returns_none_for_sentence_level_cues_without_fabricating_word_timings(self):
        script = "Arunima Sinha climbed Island Peak before reaching Everest."
        cues = [
            SimpleNamespace(
                content="Arunima Sinha climbed Island Peak before reaching Everest.",
                start=timedelta(seconds=1),
                end=timedelta(seconds=4),
            )
        ]
        self.assertIsNone(build_readable_caption_items(cues, script))

    def test_returns_none_when_word_cues_do_not_match_script(self):
        script = "Arunima Sinha climbed Island Peak before reaching Everest."
        cues = make_word_cues("Arunima Sinha climbed a mountain before reaching Everest.")
        self.assertIsNone(build_readable_caption_items(cues, script))

    def test_returns_none_for_invalid_or_backwards_timestamps(self):
        script = "Arunima Sinha climbed Island Peak before reaching Everest."
        cues = make_word_cues(script)
        cues[3] = SimpleNamespace(
            content=" Island",
            start=timedelta(seconds=0.1),
            end=timedelta(seconds=0.2),
        )
        self.assertIsNone(build_readable_caption_items(cues, script))

    def test_output_has_sequential_srt_indices(self):
        script = "Arunima Sinha trained hard and climbed Island Peak before Everest."
        items = build_readable_caption_items(make_word_cues(script), script)
        indices = [int(item.splitlines()[0]) for item in items]
        self.assertEqual(indices, list(range(1, len(indices) + 1)))


if __name__ == "__main__":
    unittest.main()
