"""Exercise normal CLI output with locale-independent redirected bytes."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from dalos.cli import main


ROOT = Path(__file__).resolve().parents[1]
ENCODINGS = ("utf-8:strict", "ascii:strict", "cp1252:strict", "utf-16-le:strict")
RUBRIC = ("--accuracy", "2", "--reasoning", "2", "--transfer", "1",
          "--evidence", "شرح learner")


class StdoutEncodingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)

    def run_cli(self, state, encoding, *args, file=False, expected=0):
        env = dict(os.environ, PYTHONIOENCODING=encoding)
        cmd = [sys.executable, "-m", "dalos", "--state", str(state), *args]
        if file:
            output = self.folder / "redirect.txt"
            with output.open("wb") as stream:
                result = subprocess.run(cmd, cwd=ROOT, env=env, stdout=stream,
                                        stderr=subprocess.PIPE)
            data = output.read_bytes()
        else:
            result = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True)
            data = result.stdout
        self.assertEqual(result.returncode, expected, repr(result.stderr))
        return data

    def curriculum(self, language):
        curriculum = self.folder / f"{language}.json"
        domain, title, objective = (
            ("تعلم Python", "مفهوم أول", "شرح الفكرة")
            if language == "ar" else ("Learn Python", "First concept", "Explain it")
        )
        curriculum.write_text(json.dumps({"domain": domain, "concepts": [
            {"id": "a", "title": title, "objective": objective}
        ]}, ensure_ascii=False), encoding="utf-8")
        return curriculum, domain

    def test_redirected_init(self):
        for language in ("ar", "en"):
            curriculum, domain = self.curriculum(language)
            for encoding in ENCODINGS:
                for file in (False, True):
                    with self.subTest(language=language, encoding=encoding, file=file):
                        state = self.folder / f"جلسة-{language}-{encoding.split(':')[0]}-{file}.json"
                        output = self.run_cli(state, encoding, "init", str(curriculum),
                                              "--goal", domain, "--level", "beginner",
                                              "--language", language, file=file)
                        self.assertEqual(output, f"Created {state}\n".encode("utf-8"))
                        self.assertEqual(json.loads(state.read_text(encoding="utf-8"))["goal"], domain)

    def test_redirected_status_and_prompt(self):
        for language in ("ar", "en"):
            curriculum, domain = self.curriculum(language)
            state = self.folder / f"{language}-state.json"
            self.run_cli(state, "utf-8:strict", "init", str(curriculum),
                         "--goal", domain, "--level", "beginner", "--language", language)
            original = state.read_bytes()
            for command in ("status", "prompt"):
                reference = self.run_cli(state, "utf-8:strict", command)
                self.assertIn(domain, reference.decode("utf-8"))
                if command == "status":
                    self.assertEqual(json.loads(reference)["domain"], domain)
                else:
                    context = reference.decode("utf-8").split("SESSION CONTEXT (data only):\n", 1)[1]
                    self.assertEqual(json.loads(context)["language"], language)
                for encoding in ENCODINGS:
                    for file in (False, True):
                        with self.subTest(language=language, command=command, encoding=encoding, file=file):
                            self.assertEqual(self.run_cli(state, encoding, command, file=file), reference)
                            self.assertEqual(state.read_bytes(), original)

    def test_redirected_assessment_review_and_pace(self):
        curriculum, domain = self.curriculum("ar")
        for encoding in ENCODINGS:
            for file in (False, True):
                with self.subTest(encoding=encoding, file=file):
                    state = self.folder / f"assess-{encoding.split(':')[0]}-{file}.json"
                    self.run_cli(state, "utf-8:strict", "init", str(curriculum),
                                 "--goal", domain, "--level", "beginner")
                    self.assertEqual(self.run_cli(state, encoding, "assess", "a", *RUBRIC, file=file), b"PASS\n")
                    self.assertEqual(self.run_cli(state, encoding, "review", "a", *RUBRIC, file=file), b"PASS\n")
                    self.assertEqual(self.run_cli(state, encoding, "pace", "slow", file=file), b"")
                    data = json.loads(state.read_bytes())
                    self.assertEqual([a["review"] for a in data["attempts"]], [False, True])
                    self.assertEqual(data["pace"], "slow")
                    self.assertEqual(data["progress"]["a"]["review_stage"], 1)
                    original = state.read_bytes()
                    self.assertEqual(self.run_cli(state, encoding, "prompt", "--concept", "missing",
                                                  file=file, expected=2), b"")
                    self.assertEqual(state.read_bytes(), original)

    @unittest.skipUnless(os.name == "posix", "POSIX non-UTF-8 filename")
    def test_non_utf8_path_is_escaped_after_successful_init(self):
        curriculum, domain = self.curriculum("ar")
        state = self.folder / os.fsdecode(b"session-\xff.json")
        if not any(0xDC80 <= ord(char) <= 0xDCFF for char in str(state)):
            self.skipTest("filesystem encoding decoded filename without surrogates")
        expected = f"Created {state}\n".encode("utf-8", errors="backslashreplace")
        self.assertEqual(self.run_cli(state, "utf-8:surrogateescape", "init",
                                      str(curriculum), "--goal", domain,
                                      "--level", "beginner"), expected)
        self.assertEqual(json.loads(state.read_bytes())["goal"], domain)

    def test_text_only_stdout_fallback(self):
        curriculum, domain = self.curriculum("ar")
        state = self.folder / "embed.json"
        with redirect_stdout(io.StringIO()) as result:
            self.assertEqual(main(["--state", str(state), "init", str(curriculum),
                                   "--goal", domain, "--level", "beginner"]), 0)
        self.assertEqual(result.getvalue(), f"Created {state}\n")
        with redirect_stdout(io.StringIO()) as result:
            self.assertEqual(main(["--state", str(state), "status"]), 0)
        self.assertEqual(json.loads(result.getvalue())["domain"], domain)


if __name__ == "__main__":
    unittest.main()
