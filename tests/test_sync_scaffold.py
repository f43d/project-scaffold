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


class CompareTest(unittest.TestCase):
    def _tree(self, files: dict[str, str]) -> Path:
        d = Path(tempfile.mkdtemp())
        for rel, body in files.items():
            p = d / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body)
        return d

    def test_compare_flags_drift_missing_and_extra(self):
        local = self._tree({"scripts/end-of-day.py": "old\n",
                            ".opencode/skills/mine/SKILL.md": "local only\n"})
        newest = self._tree({"scripts/end-of-day.py": "new\n",
                             "scripts/sync_scaffold.py": "new\n"})
        got = {f.rel: f.status for f in s.compare(local, newest, pin_root=None)}
        self.assertEqual(got["scripts/end-of-day.py"], s.DRIFT)
        self.assertEqual(got[".opencode/skills/mine/SKILL.md"], s.EXTRA)
        # Upstream ships the script and the local repo lacks it -> MISSING.
        self.assertEqual(got["scripts/sync_scaffold.py"], s.MISSING)

    def test_compare_reports_missing_when_absent_locally(self):
        local = self._tree({})
        newest = self._tree({"scripts/sync_scaffold.py": "new\n"})
        got = {f.rel: f.status for f in s.compare(local, newest, pin_root=None)}
        self.assertEqual(got["scripts/sync_scaffold.py"], s.MISSING)

    def test_compare_reports_customized_when_it_differs_from_pin(self):
        local = self._tree({"scripts/end-of-day.py": "mine\n"})
        newest = self._tree({"scripts/end-of-day.py": "v3.1\n"})
        pin = self._tree({"scripts/end-of-day.py": "v3.0\n"})
        got = {f.rel: f.status for f in s.compare(local, newest, pin)}
        self.assertEqual(got["scripts/end-of-day.py"], s.CUSTOMIZED)

    def test_version_key_orders_numerically(self):
        self.assertLess(s.version_key("3.1.0"), s.version_key("3.10.0"))

    def test_check_exits_three_when_behind(self):
        local = self._tree({"SCAFFOLD-VERSION": "upstream=f43d/project-scaffold\n"
                            "version=3.0.0\nref=v3.0.0\ntemplate=generic\ninstantiated=2026-12-02\n",
                            "scripts/end-of-day.py": "x\n"})
        newest = self._tree({"SCAFFOLD-VERSION": "upstream=f43d/project-scaffold\n"
                             "version=3.1.0\nref=v3.1.0\ntemplate=generic\ninstantiated=2026-12-03\n",
                             "scripts/end-of-day.py": "x\n"})
        self.assertEqual(s.main(["--check", "--root", str(local), "--from", str(newest)]), 3)

    def test_check_exits_zero_when_current_and_clean(self):
        marker = ("upstream=f43d/project-scaffold\nversion=3.1.0\nref=v3.1.0\n"
                  "template=generic\ninstantiated=2026-12-03\n")
        local = self._tree({"SCAFFOLD-VERSION": marker, "scripts/end-of-day.py": "x\n"})
        newest = self._tree({"SCAFFOLD-VERSION": marker, "scripts/end-of-day.py": "x\n"})
        self.assertEqual(s.main(["--check", "--root", str(local), "--from", str(newest)]), 0)

    def test_check_reports_behind_for_vendored_pin(self):
        # A pre-tag repo cannot know how far behind it is, but it is behind.
        local = self._tree({"SCAFFOLD-VERSION": "upstream=f43d/project-scaffold\n"
                            "version=2.x-unknown\nref=vendored\ntemplate=python\n"
                            "instantiated=2026-11-14\n",
                            "scripts/end-of-day.py": "x\n"})
        newest = self._tree({"SCAFFOLD-VERSION": "upstream=f43d/project-scaffold\n"
                             "version=3.1.0\nref=v3.1.0\ntemplate=generic\ninstantiated=2026-12-03\n",
                             "scripts/end-of-day.py": "x\n"})
        self.assertEqual(s.main(["--check", "--root", str(local), "--from", str(newest)]), 3)

    def test_check_exits_two_on_malformed_marker(self):
        marker = "upstream=f43d/project-scaffold\nversion=3.1.0\n"  # ref/template/instantiated missing
        local = self._tree({"SCAFFOLD-VERSION": marker, "scripts/end-of-day.py": "x\n"})
        newest = self._tree({"scripts/end-of-day.py": "x\n"})
        self.assertEqual(s.main(["--check", "--root", str(local), "--from", str(newest)]), 2)

    def test_check_exits_two_when_from_dir_is_unreadable(self):
        marker = ("upstream=f43d/project-scaffold\nversion=3.1.0\nref=v3.1.0\n"
                  "template=generic\ninstantiated=2026-12-03\n")
        local = self._tree({"SCAFFOLD-VERSION": marker})
        self.assertEqual(s.main(["--check", "--root", str(local),
                                 "--from", str(local / "does-not-exist")]), 2)


class ApplyTest(unittest.TestCase):
    MARKER = ("upstream=f43d/project-scaffold\nversion=3.1.0\nref=v3.1.0\n"
              "template=python\ninstantiated=2026-12-03\n")

    def _tree(self, files):
        d = Path(tempfile.mkdtemp())
        for rel, body in files.items():
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            (d / rel).write_text(body)
        return d

    def test_apply_refuses_without_yes(self):
        local = self._tree({"SCAFFOLD-VERSION": self.MARKER})
        newest = self._tree({"scripts/sync_scaffold.py": "new\n"})
        self.assertEqual(s.main(["--apply", "--root", str(local), "--from", str(newest)]), 2)
        self.assertFalse((local / "scripts/sync_scaffold.py").exists())

    def test_apply_skips_customized_and_never_files(self):
        local = self._tree({"SCAFFOLD-VERSION": self.MARKER,
                            "scripts/end-of-day.py": "mine\n",
                            "AGENTS.md": "project rules\n",
                            "docs/HANDOFF.md": "project handoff\n"})
        newest = self._tree({"scripts/end-of-day.py": "new\n", "AGENTS.md": "upstream\n",
                             "docs/HANDOFF.md": "upstream\n", "scripts/check_rules_sync.py": "new\n"})
        pin = self._tree({"scripts/end-of-day.py": "old\n"})
        self.assertEqual(s.main(["--apply", "--yes", "--root", str(local),
                                 "--from", str(newest), "--from-pin", str(pin)]), 1)
        self.assertEqual((local / "scripts/end-of-day.py").read_text(), "mine\n")
        self.assertEqual((local / "AGENTS.md").read_text(), "project rules\n")
        self.assertTrue((local / "scripts/check_rules_sync.py").exists())

    def test_apply_never_deletes_extra_files(self):
        local = self._tree({"SCAFFOLD-VERSION": self.MARKER,
                            ".opencode/skills/mine/SKILL.md": "mine\n"})
        newest = self._tree({"scripts/sync_scaffold.py": "new\n"})
        s.main(["--apply", "--yes", "--root", str(local), "--from", str(newest)])
        self.assertTrue((local / ".opencode/skills/mine/SKILL.md").exists())

    def test_apply_bumps_marker_and_preserves_template(self):
        local = self._tree({"SCAFFOLD-VERSION": "upstream=f43d/project-scaffold\n"
                            "version=3.0.0\nref=v3.0.0\ntemplate=python\ninstantiated=2026-12-02\n"})
        newest = self._tree({"SCAFFOLD-VERSION": "upstream=f43d/project-scaffold\n"
                             "version=3.1.0\nref=v3.1.0\ntemplate=generic\ninstantiated=2026-12-03\n"})
        s.main(["--apply", "--yes", "--root", str(local), "--from", str(newest)])
        got = s.read_marker(local)
        self.assertEqual(got["version"], "3.1.0")
        self.assertEqual(got["ref"], "v3.1.0")
        self.assertEqual(got["template"], "python")
        self.assertEqual(got["instantiated"], "2026-12-02")

    def test_apply_does_not_bump_marker_when_anything_is_skipped(self):
        # A skipped file means the repo is NOT at the new version; claiming it
        # is would turn the skipped file into a false CUSTOMIZED on the next run.
        local = self._tree({"SCAFFOLD-VERSION": "upstream=f43d/project-scaffold\n"
                            "version=3.0.0\nref=v3.0.0\ntemplate=python\ninstantiated=2026-12-02\n",
                            "scripts/end-of-day.py": "mine\n"})
        newest = self._tree({"SCAFFOLD-VERSION": "upstream=f43d/project-scaffold\n"
                             "version=3.1.0\nref=v3.1.0\ntemplate=generic\ninstantiated=2026-12-03\n",
                             "scripts/end-of-day.py": "new\n"})
        pin = self._tree({"scripts/end-of-day.py": "old\n"})
        rc = s.main(["--apply", "--yes", "--root", str(local),
                     "--from", str(newest), "--from-pin", str(pin)])
        self.assertEqual(rc, 1)
        got = s.read_marker(local)
        self.assertEqual(got["version"], "3.0.0")
        self.assertEqual(got["ref"], "v3.0.0")


class ExitSemanticsTest(unittest.TestCase):
    def _tree(self, files: dict[str, str]) -> Path:
        d = Path(tempfile.mkdtemp())
        for rel, body in files.items():
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            (d / rel).write_text(body)
        return d

    def test_check_ignores_project_owned_drift_for_exit_code(self):
        # AGENTS.md / docs / README differ in every real repo by design; they
        # must be reported but must not keep the exit code at 1 forever.
        marker = ("upstream=f43d/project-scaffold\nversion=3.1.0\nref=v3.1.0\n"
                  "template=generic\ninstantiated=2026-12-03\n")
        local = self._tree({"SCAFFOLD-VERSION": marker, "scripts/end-of-day.py": "x\n",
                            "AGENTS.md": "project rules\n"})
        newest = self._tree({"SCAFFOLD-VERSION": marker, "scripts/end-of-day.py": "x\n",
                             "AGENTS.md": "upstream rules\n"})
        self.assertEqual(s.main(["--check", "--root", str(local), "--from", str(newest)]), 0)

    def test_print_diff_exits_like_check_when_behind(self):
        local = self._tree({"SCAFFOLD-VERSION": "upstream=f43d/project-scaffold\n"
                            "version=3.0.0\nref=v3.0.0\ntemplate=generic\ninstantiated=2026-12-02\n",
                            "scripts/end-of-day.py": "x\n"})
        newest = self._tree({"SCAFFOLD-VERSION": "upstream=f43d/project-scaffold\n"
                             "version=3.1.0\nref=v3.1.0\ntemplate=generic\ninstantiated=2026-12-03\n",
                             "scripts/end-of-day.py": "x\n"})
        self.assertEqual(s.main(["--print-diff", "--root", str(local), "--from", str(newest)]), 3)

    def test_compare_flags_a_release_that_predates_the_script(self):
        # A tag cut before this feature ships must never read as "current".
        local = self._tree({"scripts/sync_scaffold.py": "x\n"})
        newest = self._tree({"scripts/end-of-day.py": "x\n"})
        got = {f.rel: f.status for f in s.compare(local, newest, strict_release=True)}
        self.assertEqual(got["scripts/sync_scaffold.py"], s.MISSING)


if __name__ == "__main__":
    unittest.main()