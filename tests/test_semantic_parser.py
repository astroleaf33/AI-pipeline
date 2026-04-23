import unittest

from scripts.semantic_parser import build_semantic_map


class SemanticParserTests(unittest.TestCase):
    def test_build_semantic_map_contains_teaching_flow(self):
        text = (
            "Insurance supervision protects policyholders. "
            "Supervisors review governance, capital, and risk management. "
            "This helps financial stability and stronger decision making."
        )
        semantic_map = build_semantic_map("Insurance Supervision", text)
        self.assertTrue(semantic_map["concepts"])
        self.assertTrue(semantic_map["teaching_flow"])
        self.assertIn("source_summary", semantic_map)


if __name__ == "__main__":
    unittest.main()
