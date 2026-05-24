import unittest

from yt_tape_ripper.rapidapi import extract_video_id, select_audio_url


class RapidApiClientHelpersTest(unittest.TestCase):
    def test_extract_video_id_from_watch_url(self) -> None:
        self.assertEqual(extract_video_id("https://www.youtube.com/watch?v=cyzx45mupcQ"), "cyzx45mupcQ")

    def test_extract_video_id_from_short_url(self) -> None:
        self.assertEqual(extract_video_id("https://youtu.be/cyzx45mupcQ"), "cyzx45mupcQ")

    def test_select_audio_prefers_mp3_audio_over_video(self) -> None:
        url, filename = select_audio_url(
            {
                "videos": {
                    "items": [
                        {"url": "https://example.com/video.mp4", "extension": "mp4", "quality": "720p"},
                    ],
                },
                "audios": {
                    "items": [
                        {"url": "https://example.com/audio.m4a", "extension": "m4a", "bitrate": 128},
                        {"url": "https://example.com/audio.mp3", "extension": "mp3", "bitrate": 96},
                    ],
                },
            },
        )

        self.assertEqual(url, "https://example.com/audio.mp3")
        self.assertEqual(filename, "source-96.mp3")

    def test_select_audio_uses_audios_items_before_video_webm(self) -> None:
        url, filename = select_audio_url(
            {
                "videos": {
                    "items": [
                        {"url": "https://example.com/video.webm", "extension": "webm", "quality": "720p"},
                    ],
                },
                "audios": {
                    "items": [
                        {"url": "https://example.com/audio.m4a", "extension": "m4a", "size": 58263890},
                    ],
                },
            },
        )

        self.assertEqual(url, "https://example.com/audio.m4a")
        self.assertEqual(filename, "source-audio.m4a")


if __name__ == "__main__":
    unittest.main()
