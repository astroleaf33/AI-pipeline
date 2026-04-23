import tempfile
import unittest
from pathlib import Path

from scripts.presentation_generator import generate_topic_presentation


class PresentationGeneratorTests(unittest.TestCase):
    def test_generate_topic_presentation_creates_html(self):
        with tempfile.TemporaryDirectory() as tmp:
            topic_dir = Path(tmp) / "topic_test"
            topic_dir.mkdir(parents=True)
            record = {
                "topic_name": "topic_test",
                "topic_title": "Topic Test",
                "topic_type": "technical",
                "total_estimated_duration_minutes": 50,
                "sections": [
                    {
                        "section_name": "intro",
                        "scenes": [
                            {
                                "scene_id": "scene_1",
                                "scene_title": "Intro Slide",
                                "images": [],
                                "slides": [
                                    {
                                        "slide_id": "slide_1",
                                        "slide_title": "Opening Idea",
                                        "content_text": "Opening idea. Supporting detail.",
                                        "speech_text": "Opening idea. Supporting detail.",
                                        "duration_seconds": 30,
                                        "audio_path": "",
                                    }
                                ],
                            }
                        ],
                    }
                ],
            }
            html_path = generate_topic_presentation(record, topic_dir)
            self.assertTrue(html_path.exists())
            self.assertIn("Opening Idea", html_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
