import tempfile
import unittest
from pathlib import Path

from scripts.quiz_generator import build_question_bank, build_runtime_quiz


class QuizGeneratorTests(unittest.TestCase):
    def test_question_distribution(self):
        record = {
            "topic_title": "Insurance Supervision",
            "semantic_map": {
                "concepts": [{"concept": "Insurance"}, {"concept": "Supervision"}, {"concept": "Capital"}],
                "relationships": [{"from": "insurance", "to": "supervision", "type": "interaction"}],
            },
        }
        bank = build_question_bank(record)
        self.assertEqual(len(bank), 100)
        runtime = build_runtime_quiz(bank)
        self.assertEqual(len(runtime), 15)


if __name__ == "__main__":
    unittest.main()
