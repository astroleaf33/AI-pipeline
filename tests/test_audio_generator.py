import tempfile
import unittest
from pathlib import Path

from scripts.audio_generator import audio_duration_seconds, split_speech_chunks


class AudioGeneratorTests(unittest.TestCase):
    def test_split_speech_chunks(self):
        chunks = split_speech_chunks("One. Two. Three. Four.", sentences_per_chunk=2)
        self.assertEqual(len(chunks), 2)

    def test_audio_duration_fallback(self):
        duration = audio_duration_seconds(None, "This is a fallback text for duration estimation.")
        self.assertGreater(duration, 0)


if __name__ == "__main__":
    unittest.main()
