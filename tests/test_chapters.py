import unittest

from yt_tape_ripper.chapters import parse_chapters, parse_timecode


class ChapterParsingTest(unittest.TestCase):
    def test_parse_timecode_minutes_seconds(self) -> None:
        self.assertEqual(parse_timecode("01:23"), 83)

    def test_parse_timecode_hours_minutes_seconds(self) -> None:
        self.assertEqual(parse_timecode("1:02:10"), 3730)

    def test_parse_chapters_accepts_common_separators(self) -> None:
        chapters = parse_chapters(
            """
            00:00 Intro
            01:23 - First topic
            02:34 — Second topic
            03:45 | Third topic
            """
        )

        self.assertEqual(
            [(chapter.start, chapter.title) for chapter in chapters],
            [
                (0, "Intro"),
                (83, "First topic"),
                (154, "Second topic"),
                (225, "Third topic"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
