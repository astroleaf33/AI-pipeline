import tempfile
import unittest
from pathlib import Path

from scripts.validators import validate_audio_files, validate_quiz_assets


class ValidatorTests(unittest.TestCase):
    def test_validate_quiz_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            topic_dir = Path(tmp)
            quiz_dir = topic_dir / "quiz"
            quiz_dir.mkdir()
            questions = (
                [{"difficulty": "easy"}] * 40
                + [{"difficulty": "medium"}] * 40
                + [{"difficulty": "hard"}] * 20
            )
            (quiz_dir / "question_bank.json").write_text(__import__("json").dumps({"questions": questions}), encoding="utf-8")
            (quiz_dir / "quiz_runtime.json").write_text(__import__("json").dumps({"questions": [{}] * 15}), encoding="utf-8")
            self.assertEqual(validate_quiz_assets(topic_dir), [])

    def test_validate_audio_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            topic_dir = Path(tmp)
            audio_path = topic_dir / "intro" / "scene_1" / "audio.mp3"
            audio_path.parent.mkdir(parents=True)
            audio_path.write_bytes(b"ID3")
            record = {"sections": [{"scenes": [{"audio_path": "intro/scene_1/audio.mp3", "slides": []}]}]}
            self.assertEqual(validate_audio_files(topic_dir, record), [])


if __name__ == "__main__":
    unittest.main()
