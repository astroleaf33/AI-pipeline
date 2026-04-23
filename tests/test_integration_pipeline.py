import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.observability import PipelineObserver
from scripts.run_pipeline import process_document
from tests.test_utils import create_sample_pdf


def fake_audio(text: str, output_path: Path):
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(b"ID3demo-audio")
    return output_path


class PipelineIntegrationTests(unittest.TestCase):
    def test_process_document_generates_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_pdf = create_sample_pdf(
                root / "sample.pdf",
                "Insurance supervision protects policyholders. Governance and capital are reviewed carefully. "
                "Risk management, reporting, and controls support financial stability."
            )
            output_dir = root / "output"
            observer = PipelineObserver(enabled=False)
            with patch("scripts.run_pipeline.generate_scene_audio", side_effect=fake_audio), \
                 patch("scripts.run_pipeline.generate_training_video", return_value=None):
                manifest = process_document(input_pdf, output_dir, observer, max_topics=1)
            self.assertEqual(len(manifest["topics"]), 1)
            topic = manifest["topics"][0]
            topic_dir = output_dir / f"topic_{topic['topic_name']}"
            self.assertTrue((topic_dir / "presentation" / f"topic_{topic['topic_name']}.html").exists())
            self.assertTrue((topic_dir / "quiz" / "question_bank.json").exists())
            self.assertGreater(topic["slide_count"], 0)


if __name__ == "__main__":
    unittest.main()
