import unittest

from scripts.content_generator import generate_slide_units, normalize_speech_text


class ContentGeneratorTests(unittest.TestCase):
    def test_normalize_speech_text_removes_markdown_symbols(self):
        cleaned = normalize_speech_text("## Intro\n- Bullet one\n- Bullet two")
        self.assertNotIn("##", cleaned)
        self.assertNotIn("\n- ", cleaned)

    def test_generate_slide_units_creates_multiple_slides(self):
        display = " ".join([f"Sentence {i} explains a concept clearly." for i in range(1, 18)])
        speech = display
        slides = generate_slide_units("Test Scene", display, speech)
        self.assertGreaterEqual(len(slides), 2)
        self.assertTrue(all("slide_id" in slide for slide in slides))


if __name__ == "__main__":
    unittest.main()
