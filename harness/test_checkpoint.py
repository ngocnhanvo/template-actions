"""Read-only contract and fresh-process rehearsal."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from checkpoint import ROOT, main, read

FIXTURE_ID = "cold-resume-test"


class TestCheckpoint(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fixture = {
            "version": 1, "id": FIXTURE_ID, "status": "active",
            "goal": "Verify the chatbox", "scope": "Template only",
            "repositories": {
                "ngocnhanvo/template-astro": {"branch": "master", "sha": "a" * 40},
                "ngocnhanvo/template-php": {"branch": "master", "sha": "b" * 40},
            },
            "decisions": [{"decision": "Keep CI separate", "reason": "No deploy needed"}],
            "checks": {stage: {"status": "not_tested"} for stage in ("source", "staging", "deployment", "live")},
            "blockers": [], "next_step": "Observe the first SSE event on staging.",
        }
        self.checkpoint = self.root / (FIXTURE_ID + ".json")

    def put(self):
        self.checkpoint.write_text(json.dumps(self.fixture), encoding="utf8")

    def call(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            result = main(args, self.root)
        return result, stdout.getvalue() + stderr.getvalue()

    def test_fresh_process_exact_heads(self):
        self.put()
        shutil.copy(ROOT.parent / "checkpoint.py", self.root)
        (self.root / "checkpoints").mkdir()
        self.checkpoint.rename(self.root / "checkpoints" / self.checkpoint.name)
        observed = {k: v["sha"] for k, v in self.fixture["repositories"].items()}
        cmd = [sys.executable, "-I", "checkpoint.py", "resume", FIXTURE_ID]
        for repo, sha in observed.items():
            cmd += ["--head", f"{repo}={sha}"]
        proc = subprocess.run(cmd, cwd=self.root, env={"PATH": os.defpath}, capture_output=True,
                              text=True, timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("MATCH ngocnhanvo/template-astro@master", proc.stdout)
        self.assertIn("MATCH ngocnhanvo/template-php@master", proc.stdout)
        self.assertIn("staging: not_tested", proc.stdout)
        self.assertIn("Next: " + self.fixture["next_step"], proc.stdout)

    def test_missing_and_drift_do_not_print_next_step(self):
        self.put()
        for heads in ([], ["--head", "ngocnhanvo/template-astro=" + "e" * 40]):
            code, msg = self.call("resume", self.fixture["id"], *heads)
            self.assertEqual(code, 2)
            self.assertIn("STOP", msg)
            self.assertNotIn("Next:", msg)
        self.assertIn("DRIFT", msg)

    def test_wrong_repository_and_missing_field(self):
        original = copy.deepcopy(self.fixture)
        self.fixture["repositories"]["ngocnhanvo/escvn-astro"] = next(iter(original["repositories"].values()))
        self.put()
        self.assertIn("repository scope", self.call("check")[1])
        self.fixture = original
        del self.fixture["next_step"]
        self.put()
        self.assertEqual(self.call("check")[0], 1)

    def test_pass_requires_evidence_for_the_exact_shas(self):
        self.fixture["checks"]["source"] = {"status": "pass"}
        self.put()
        self.assertIn("wrong fields", self.call("check")[1])
        shas = {r: ref["sha"] for r, ref in self.fixture["repositories"].items()}
        self.fixture["checks"]["source"].update(url="https://example.com/runs/1", summary="Source regression",
                                               shas={**shas, next(iter(shas)): "f" * 40})
        self.put()
        self.assertIn("evidence must match", self.call("check")[1])
        self.fixture["checks"]["source"]["shas"] = shas
        self.put()
        self.assertEqual(read(self.checkpoint)["checks"]["staging"]["status"], "not_tested")

    def test_done_cannot_hide_unresolved_qa(self):
        self.fixture.update(status="done", next_step=None)
        self.put()
        self.assertIn("unresolved result", self.call("check")[1])

    def test_cannot_traverse(self):
        self.assertEqual(self.call("resume", "../chatbox-runtime-qa")[0], 1)

    def test_duplicate_fields_fail(self):
        self.checkpoint.write_text('{"version":1,"version":2}', encoding="utf8")
        self.assertIn("duplicate JSON field", self.call("check")[1])


if __name__ == "__main__":
    unittest.main()
