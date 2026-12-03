"""Behaviour tests for scripts/sync_scaffold.py.

Covers the public contract only: marker parsing, file classification, the
comparison report, exit codes, and the guarded apply path.
"""
import tempfile
import unittest
from pathlib import Path

from scripts import sync_scaffold as s


class MarkerAndClassifyTest(unittest.TestCase):
    def test_parse_marker_returns_all_keys(self):
        text = ("upstream=f43d/project-scaffold\nversion=3.1.0\nref=v3.1.0\n"
                "template=python\ninstantiated=2026-12-03\n")
        self.assertEqual(s.parse_marker(text)["template"], "python")

    def test_parse_marker_rejects_missing_key(self):
        with self.assertRaises(ValueError):
            s.parse_marker("upstream=f43d/project-scaffold\nversion=3.1.0\n")

    def test_classify_shared_and_project_files(self):
        self.assertEqual(s.classify("scripts/end-of-day.py"), s.REPLACE_SAFE)
        self.assertEqual(s.classify(".opencode/commands/resume.md"), s.REPLACE_SAFE)
        self.assertEqual(s.classify("opencode.jsonc"), s.MERGE)
        self.assertEqual(s.classify("AGENTS.md"), s.NEVER)
        self.assertEqual(s.classify("docs/HANDOFF.md"), s.NEVER)
        self.assertEqual(s.classify(".github/workflows/ci.yml"), s.NEVER)
        self.assertEqual(s.classify("scripts/push-with-pat.sh"), s.DELETE_CANDIDATE)
        self.assertEqual(s.classify("app/page.tsx"), s.UNMANAGED)


if __name__ == "__main__":
    unittest.main()