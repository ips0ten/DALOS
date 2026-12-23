import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from dalos.cli import write_json

ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name) / "session.json"

    def run_cli(self, *args, expected=0):
        result = subprocess.run([sys.executable, "-m", "dalos", "--state", str(self.state), *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, expected, result.stderr)
        return result.stdout

    def init(self, language="ar"):
        self.run_cli("init", "examples/python-foundations.json", "--goal", "Learn Python", "--level", "beginner", "--language", language)

    def test_end_to_end(self):
        self.init()
        self.assertEqual(json.loads(self.run_cli("status"))["next"], "values")
        self.assertIn("بروتوكول", self.run_cli("prompt"))
        self.run_cli("prompt", "--concept", "functions", expected=2)
        self.run_cli("assess", "values", "--accuracy", "2", "--reasoning", "2", "--transfer", "1", "--evidence", "explained types")
        self.run_cli("pace", "fast")
        status = json.loads(self.run_cli("status"))
        self.assertEqual(status["next"], "control")
        self.assertEqual(status["pace"], "fast")
        self.assertIn('"mode": "review"', self.run_cli("prompt", "--mode", "review", "--concept", "values"))
        self.assertNotIn("explained types", self.run_cli("prompt"))

    def test_refuses_overwrite(self):
        self.init("en")
        old = self.state.read_bytes()
        self.run_cli("init", "examples/python-foundations.json", "--goal", "Other", "--level", "advanced", expected=2)
        self.assertEqual(self.state.read_bytes(), old)
        self.assertIn("tutoring protocol", self.run_cli("prompt"))

    def test_corrupt_state(self):
        self.state.write_text("not JSON", encoding="utf-8")
        self.run_cli("status", expected=2)


    def test_failed_encoding_preserves_existing_state_without_temp_file(self):
        self.init()
        state = json.loads(self.state.read_text(encoding="utf-8"))
        # An escaped lone surrogate is accepted by json.loads, but cannot
        # be encoded when the CLI writes a UTF-8 state file.
        state["goal"] = "synthetic\ud800"
        self.state.write_text(json.dumps(state), encoding="utf-8")
        old = self.state.read_bytes()
        self.run_cli("pace", "fast", expected=2)
        self.assertEqual(self.state.read_bytes(), old)
        self.assertEqual(list(self.state.parent.iterdir()), [self.state])

    def test_failed_serialization_does_not_leave_new_state_or_temp_file(self):
        with self.assertRaises(TypeError):
            write_json(self.state, {"goal": "synthetic", "invalid": object()})
        self.assertEqual(list(self.state.parent.iterdir()), [])

    def test_failed_replace_preserves_existing_state_without_temp_file(self):
        self.init()
        old = self.state.read_bytes()
        with patch.object(Path, "replace", side_effect=PermissionError("synthetic")):
            with self.assertRaises(PermissionError):
                write_json(self.state, {"goal": "synthetic"})
        self.assertEqual(self.state.read_bytes(), old)
        self.assertEqual(list(self.state.parent.iterdir()), [self.state])


if __name__ == "__main__":
    unittest.main()
