from copy import deepcopy
from datetime import date, datetime
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from dalos.engine import Curriculum, ProtocolError, assess, new_session, validate_session


ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 1, 1)


class AttemptLogTests(unittest.TestCase):
    def setUp(self):
        curriculum = Curriculum({
            "domain": "Example",
            "concepts": [
                {"id": "a", "title": "A", "objective": "Learn A"},
                {"id": "b", "title": "B", "objective": "Learn B", "prerequisites": ["a"]},
            ],
        })
        self.state = new_session(curriculum, "Learn", "beginner")
        self.passing = {"accuracy": 2, "reasoning": 2, "transfer": 1}
        self.failing = {"accuracy": 2, "reasoning": 2, "transfer": 0}
        assess(self.state, "a", self.passing, "Evidence", TODAY)

    def test_invalid_attempt_entries(self):
        valid = self.state["attempts"][0]
        cases = [
            ("not object", None),
            ("missing concept", {k: v for k, v in valid.items() if k != "concept"}),
            ("unknown concept", {**valid, "concept": "missing"}),
            ("invalid concept type", {**valid, "concept": []}),
            ("invalid scores type", {**valid, "scores": []}),
            ("boolean score", {**valid, "scores": {**self.passing, "accuracy": True}}),
            ("missing rubric criterion", {**valid, "scores": {"accuracy": 2}}),
            ("out of range", {**valid, "scores": {**self.passing, "accuracy": 3}}),
            ("empty evidence", {**valid, "evidence": "   "}),
            ("bad date", {**valid, "date": "2026-02-30"}),
            ("boolean review required", {**valid, "review": 0}),
            ("boolean passed required", {**valid, "passed": 1}),
            ("rubric mismatch", {**valid, "passed": False}),
        ]
        for label, entry in cases:
            with self.subTest(label=label):
                state = deepcopy(self.state)
                state["attempts"][0] = entry
                with self.assertRaises(ProtocolError):
                    validate_session(state)

    def test_valid_retained_history_after_failed_review(self):
        assess(self.state, "b", self.passing, "Evidence B", TODAY)
        assess(self.state, "a", self.failing, "Review evidence", TODAY, review=True)
        self.assertEqual(len(self.state["attempts"]), 3)
        self.assertTrue(self.state["attempts"][1]["passed"])
        self.assertFalse(self.state["progress"]["b"]["passed"])
        self.assertEqual(validate_session(self.state).order, ("a", "b"))
        # Read a version-1 state from its portable JSON representation.
        self.assertEqual(validate_session(json.loads(json.dumps(self.state))).order, ("a", "b"))

    def test_assessment_does_not_create_invalid_attempt(self):
        for when, review in [(datetime(2026, 1, 1, 12), False), (TODAY, 0)]:
            with self.subTest(when=when, review=review):
                before = deepcopy(self.state)
                with self.assertRaises(ProtocolError):
                    assess(self.state, "b", self.passing, "Evidence B", when, review=review)
                self.assertEqual(self.state, before)

    def test_corrupt_attempt_cli_refuses_to_rewrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "session.json"
            self.state["attempts"][0]["passed"] = False
            original = json.dumps(self.state).encode("utf-8")
            path.write_bytes(original)
            for args in [("status",), ("pace", "fast")]:
                with self.subTest(command=args[0]):
                    result = subprocess.run(
                        [sys.executable, "-m", "dalos", "--state", str(path), *args],
                        cwd=ROOT,
                        capture_output=True,
                    )
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, b"")
                    self.assertEqual(path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
