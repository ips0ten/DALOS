"""Exercise the actual CLI's JSON input boundary with synthetic data."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class JsonMemberTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name) / "session.json"
        self.curriculum = Path(self.tmp.name) / "curriculum.json"
        self.valid = (
            '{"domain":"Practice","concepts":['
            '{"id":"a","title":"Alpha","objective":"Explain A"},'
            '{"id":"b","title":"Beta","objective":"Explain B","prerequisites":["a"]}]}'
        )
        self.curriculum.write_text(self.valid, encoding="utf-8")

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "dalos", "--state", str(self.state), *args],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8"
        )

    def initialize(self):
        return self.cli("init", str(self.curriculum), "--goal", "Learn", "--level",
                        "beginner", "--language", "en")

    def assert_duplicate_error(self, result):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn("Duplicate JSON object member", result.stderr)

    def test_curriculum_duplicate_members_never_create_state(self):
        cases = {
            "root": self.valid.replace('"domain":"Practice"', '"domain":"Other","domain":"Practice"'),
            "nested": self.valid.replace('"id":"a"', '"id":"ignored","id":"a"'),
            "same_value": self.valid.replace('"title":"Alpha"', '"title":"Alpha","title":"Alpha"'),
            "escaped_name": self.valid.replace('"id":"a"', r'"\u0069d":"ignored","id":"a"'),
        }
        for case, raw in cases.items():
            with self.subTest(case=case):
                self.curriculum.write_text(raw, encoding="utf-8")
                self.assert_duplicate_error(self.initialize())
                self.assertFalse(self.state.exists())
                self.assertEqual(self.curriculum.read_text(encoding="utf-8"), raw)

    def test_duplicate_session_members_never_mutate_state(self):
        self.assertEqual(self.initialize().returncode, 0)
        original = self.state.read_text(encoding="utf-8")
        cases = {
            "root": original.replace('"goal": "Learn"', '"goal": "Other", "goal": "Learn"'),
            "nested": original.replace('"progress": {}', '"progress": {"a":{"passed":false,"passed":true,"review_stage":0,"due":"2030-01-01"}}'),
            "same_value": original.replace('"version": 1', '"version": 1, "version": 1'),
            "escaped_name": original.replace('"pace": "normal"', r'"pa\u0063e":"slow","pace":"normal"'),
        }
        commands = [
            ("status",), ("prompt",), ("pace", "fast"),
            ("assess", "a", "--accuracy", "2", "--reasoning", "2",
             "--transfer", "1", "--evidence", "Synthetic"),
        ]
        for case, raw in cases.items():
            for command in commands:
                with self.subTest(case=case, command=command[0]):
                    self.state.write_text(raw, encoding="utf-8")
                    before = self.state.read_bytes()
                    self.assert_duplicate_error(self.cli(*command))
                    self.assertEqual(self.state.read_bytes(), before)

    def test_unique_json_valid_progression(self):
        self.assertEqual(self.initialize().returncode, 0)
        self.assertEqual(json.loads(self.cli("status").stdout)["next"], "a")
        self.assertEqual(self.cli("assess", "a", "--accuracy", "2", "--reasoning",
                                  "2", "--transfer", "1", "--evidence",
                                  "Synthetic").returncode, 0)
        self.assertEqual(self.cli("pace", "fast").returncode, 0)
        status = json.loads(self.cli("status").stdout)
        self.assertEqual((status["next"], status["pace"]), ("b", "fast"))
        self.assertEqual(self.cli("prompt", "--mode", "review", "--concept", "a").returncode, 0)


if __name__ == "__main__":
    unittest.main()
