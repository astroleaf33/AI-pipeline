import tempfile
import unittest
from pathlib import Path

from scripts.video_generator import _build_video_manifest


class VideoGeneratorTests(unittest.TestCase):
    def test_build_video_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            topic_dir = Path(tmp)
            topic_record = {
                "sections": [
                    {
                        "scenes": [
                            {
                                "slides": [
                                    {
                                        "presentation_index": 3,
                                        "slide_title": "One",
                                        "audio_path": "intro/scene_1/slide_1/audio.mp3",
                                        "audio_duration_seconds": 12,
                                    }
                                ]
                            }
                        ]
                    }
                ]
            }
            manifest = _build_video_manifest(topic_record, topic_dir, topic_dir / "presentation" / "topic.html")
            self.assertEqual(len(manifest), 1)
            self.assertEqual(manifest[0]["index"], 3)


if __name__ == "__main__":
    unittest.main()
