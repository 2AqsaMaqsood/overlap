import unittest

from ci.diagnose import key_lines, redact
from ci.perf import HARD_LIMIT, ceiling
from ci.risk import combine, level_of, parse_ai_level, rule_score


class PipelineTests(unittest.TestCase):
    def test_readme_edit_is_low_risk(self):
        self.assertEqual(level_of(rule_score([("M", "README.md", 3)])[0]), "low")

    def test_engine_edit_and_deleted_test(self):
        self.assertEqual(level_of(rule_score([("M", "detector/engine.py", 3)])[0]), "medium")
        self.assertEqual(level_of(rule_score([("D", "tests/test_engine.py", 90)])[0]), "high")

    def test_ai_can_raise_but_never_lower(self):
        self.assertEqual(combine("medium", parse_ai_level("RISK: high\n- x")), "high")
        self.assertEqual(combine("high", parse_ai_level("RISK: low")), "high")
        self.assertEqual(combine("medium", parse_ai_level("no rating")), "medium")

    def test_performance_limit(self):
        self.assertEqual(ceiling([0.5] * 4), HARD_LIMIT)
        self.assertAlmostEqual(ceiling([0.5] * 5), 0.625)

    def test_credentials_are_removed(self):
        text = redact("api_key=abc123 Authorization: Bearer xyz.987")
        self.assertNotIn("abc123", text)
        self.assertNotIn("xyz.987", text)

    def test_fallback_keeps_error_lines(self):
        self.assertEqual(key_lines("ok\nAssertionError: 1 != 2\nok"), "AssertionError: 1 != 2")
