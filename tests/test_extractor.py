import tempfile
import unittest
from pathlib import Path

from scripts.extractor import normalize_text, read_source_text
from tests.test_utils import create_sample_pdf


class ExtractorTests(unittest.TestCase):
    def test_normalize_text_collapses_spacing(self):
        normalized = normalize_text("Hello   world\r\n\r\n\r\nTest")
        self.assertEqual(normalized, "Hello world\n\nTest")

    def test_read_source_text_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = create_sample_pdf(Path(tmp) / "sample.pdf", "Insurance supervision test PDF.")
            text = read_source_text(pdf_path)
            self.assertIn("Insurance supervision test PDF", text)


if __name__ == "__main__":
    unittest.main()
