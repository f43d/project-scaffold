"""Unit tests for scripts/end-of-day.py.

These tests exercise the *actual* behavior of the script without touching the
real filesystem or git repository:

- ``end_of_day.ROOT`` / ``end_of_day.SESSIONS`` are re-pointed into a
  ``tempfile.TemporaryDirectory()``.
- ``end_of_day.sh`` is replaced with a canned ``git`` shim so no real
  ``git`` invocation happens.
- stdout is captured with ``contextlib.redirect_stdout`` and ``sys.argv`` is
  set per invocation (and restored).

Written with the standard-library ``unittest`` module only (pytest runs it
fine as a drop-in because it uses ``unittest.TestCase``).
"""

import contextlib
import datetime
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

# Make ``scripts/`` importable. The target file is hyphenated (``end-of-day.py``)
# so a plain ``import end_of_day`` cannot resolve it via sys.path; load it by
# explicit file path under the module name ``end_of_day`` instead.
_SCRIPTS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"
)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "end_of_day", os.path.join(_SCRIPTS_DIR, "end-of-day.py")
)
end_of_day = importlib.util.module_from_spec(_spec)  # noqa: E402
_spec.loader.exec_module(end_of_day)


def _canned_git():
    """Return a fake ``sh`` implementation returning canned git output.

    The real ``end_of_day.sh`` dispatches on ``git`` subcommands; here we
    reproduce that contract deterministically so the script's heuristics can
    be asserted against known inputs.
    """
    since = "1" * 40
    head = "2" * 40
    commits = "abc1234\tAlice\tAdd feature\ncafebee\tBob\tFix bug"
    # ``M  src/...`` / ``A  src/components/...`` trips ``is_user_visible`` and
    # ``has_new_decision`` so the suggestion flags are non-trivial.
    files = "A\tsrc/components/Button.tsx\nM\tpackage.json\nM\tsrc/pages/index.tsx"
    shortstat = " 5 files changed, 120 insertions(+), 8 deletions(-)"

    def fake_sh(args):
        if args[0] == "log" and args[1] == "-1":
            return since
        if args[0] == "rev-list":
            return ""  # never used when ``since`` is already non-empty
        if args[0] == "rev-parse":
            return head
        if args[0] == "log":
            return commits
        if args[0] == "diff":
            return shortstat if "--shortstat" in args else files
        return ""

    return fake_sh


class EndOfDayTest(unittest.TestCase):
    """Base case providing an isolated ROOT/SESSIONS and stdout capture."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.sessions = os.path.join(self.root, "docs", "sessions")
        os.makedirs(self.sessions, exist_ok=True)

        self._orig_argv = sys.argv[:]
        self._patchers = [
            mock.patch.object(end_of_day, "ROOT", self.root),
            mock.patch.object(end_of_day, "SESSIONS", self.sessions),
        ]
        for patcher in self._patchers:
            patcher.start()

    def tearDown(self):
        for patcher in reversed(self._patchers):
            patcher.stop()
        sys.argv[:] = self._orig_argv
        self._tmp.cleanup()

    # -- helpers ---------------------------------------------------------

    def _write_session(self, name):
        with open(os.path.join(self.sessions, name), "w", encoding="utf-8") as fh:
            fh.write("# session\n")

    def _run(self, argv=None):
        sys.argv[:] = ["end-of-day.py"] + list(argv or [])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            end_of_day.main()
        return buf.getvalue()

    def _run_json(self, argv=None):
        with mock.patch.object(end_of_day, "sh", side_effect=_canned_git()):
            return json.loads(self._run(argv))

    # -- tests -----------------------------------------------------------

    def test_json_output_has_expected_keys(self):
        today = datetime.date.today().isoformat()
        self._write_session("2020-01-01.md")

        data = self._run_json()

        top_level = {
            "today",
            "new_session_path",
            "last_session_file",
            "session_count",
            "since_sha",
            "head_sha",
            "shortstat",
            "commits",
            "files_changed",
            "suggestions",
        }
        self.assertTrue(top_level.issubset(data), f"missing keys: {top_level - set(data)}")

        suggestion_keys = {
            "append_or_create_session",
            "append_decisions",
            "update_changelog",
        }
        self.assertTrue(
            suggestion_keys.issubset(data["suggestions"]),
            f"missing suggestion keys: {suggestion_keys - set(data['suggestions'])}",
        )

        self.assertEqual(data["today"], today)
        self.assertEqual(data["session_count"], 1)
        self.assertEqual(data["last_session_file"], "2020-01-01.md")
        self.assertEqual(data["since_sha"], "1" * 12)
        self.assertEqual(data["head_sha"], "2" * 12)

    def test_markdown_output_contains_heading_and_new_session_path(self):
        today = datetime.date.today().isoformat()
        self._write_session("2020-01-03.md")

        with mock.patch.object(end_of_day, "sh", side_effect=_canned_git()):
            out = self._run(["--markdown"])

        self.assertIn("# End-of-day snapshot", out)
        # No same-day session exists, so a fresh YYYY-MM-DD.md path is produced.
        self.assertIn(f"docs/sessions/{today}.md", out)

    def test_same_day_reports_append_to_existing(self):
        today = datetime.date.today().isoformat()
        newest = f"{today}-wip.md"
        self._write_session("2020-01-01.md")
        self._write_session(newest)

        data = self._run_json()

        self.assertEqual(
            data["new_session_path"],
            f"docs/sessions/{newest} (append to existing)",
        )

    def test_slug_collision_produces_dash_2(self):
        today = datetime.date.today().isoformat()
        self._write_session(f"{today}.md")
        # Sorts after ``today`` and does not start with today, so the same-day
        # branch is *not* taken even though a file for today already exists.
        self._write_session("9999-12-31.md")

        data = self._run_json()

        self.assertEqual(data["new_session_path"], f"docs/sessions/{today}-2.md")


if __name__ == "__main__":
    unittest.main()