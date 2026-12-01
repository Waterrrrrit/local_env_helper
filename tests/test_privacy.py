import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import env_helper
import env_noticer

ROOT = Path(__file__).resolve().parents[1]
DUMMY_SECRET = "dummy_do_not_disclose_123456"
DUMMY_VAR = "TEST_ONLY_FAKE_TOKEN"


class PrivacyTests(unittest.TestCase):
    def run_cli(self, script, *args, cwd=None):
        # Pass only a synthetic secret, not the runner's inherited credentials.
        env = {DUMMY_VAR: DUMMY_SECRET, "PYTHONIOENCODING": "utf-8"}
        if os.name == "nt":
            env["SystemRoot"] = os.environ["SystemRoot"]
        return subprocess.run(
            [sys.executable, "-I", "-c",
             "import runpy, sys; from pathlib import Path; "
             "script = sys.argv.pop(1); sys.path.insert(0, str(Path(script).parent)); "
             "sys.argv[0] = script; runpy.run_path(script, run_name='__main__')",
             str(ROOT / script), *map(str, args)],
            capture_output=True, encoding="utf-8", timeout=20, cwd=cwd, env=env,
        )

    def test_console_report_only_contains_allowed_fields(self):
        with TemporaryDirectory(prefix="fake-private-account-") as directory:
            result = self.run_cli("env_noticer.py", cwd=directory)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(set(json.loads(result.stdout)), {
                "os_family", "python_version", "python_implementation",
            })
            for value in (DUMMY_VAR, DUMMY_SECRET, directory):
                self.assertNotIn(value, result.stdout + result.stderr)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_saved_report_is_minimal_and_never_overwrites(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / "report.json"
            first = self.run_cli("env_noticer.py", "--output", target)
            self.assertEqual(first.returncode, 0, first.stderr)
            saved = target.read_text(encoding="utf-8")
            self.assertEqual(json.loads(saved), env_noticer.build_report())
            self.assertNotIn(DUMMY_VAR, saved)
            self.assertNotIn(DUMMY_SECRET, saved)
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
            target.write_text("keep original", encoding="utf-8")
            again = self.run_cli("env_noticer.py", "--output", target)
            self.assertEqual(again.returncode, 1)
            self.assertEqual(target.read_text(encoding="utf-8"), "keep original")
            self.assertNotIn(str(target), again.stdout + again.stderr)

    def test_source_is_not_executed_and_import_names_require_opt_in(self):
        with TemporaryDirectory(prefix="fake-private-project-") as directory:
            source = Path(directory) / "private.py"
            module = "fake_private_module_987654"
            source.write_text(
                f"import json\nimport {module}\n"
                f"raise AssertionError({DUMMY_SECRET!r})\n", encoding="utf-8",
            )
            default = self.run_cli("env_helper.py", source)
            self.assertEqual(default.returncode, 0, default.stderr)
            self.assertIn("2 top-level import(s); 1 not detected", default.stdout)
            for value in (module, DUMMY_SECRET, str(source)):
                self.assertNotIn(value, default.stdout + default.stderr)
            opt_in = self.run_cli("env_helper.py", source, "--show-imports")
            self.assertEqual(opt_in.returncode, 0, opt_in.stderr)
            self.assertIn(module, opt_in.stdout)
            self.assertNotIn(DUMMY_SECRET, opt_in.stdout + opt_in.stderr)

    def test_legacy_report_and_syntax_errors_do_not_disclose_content(self):
        with TemporaryDirectory() as directory:
            for filename, source in (("old-report.json", DUMMY_SECRET),
                                     ("broken.py", f"def {DUMMY_SECRET}(")):
                with self.subTest(filename=filename):
                    path = Path(directory) / filename
                    path.write_text(source, encoding="utf-8")
                    result = self.run_cli("env_helper.py", path)
                    self.assertEqual(result.returncode, 1)
                    self.assertNotIn(DUMMY_SECRET, result.stdout + result.stderr)
                    self.assertNotIn(str(path), result.stdout + result.stderr)

    def test_both_checkers_run_with_network_calls_blocked(self):
        with TemporaryDirectory() as directory:
            source = Path(directory) / "example.py"
            source.write_text("import json\n", encoding="utf-8")
            with patch("socket.socket", side_effect=AssertionError("network attempt")), \
                 patch("socket.getaddrinfo", side_effect=AssertionError("DNS attempt")), \
                 patch("builtins.print"):
                self.assertEqual(env_noticer.main([]), 0)
                self.assertEqual(env_helper.main([str(source)]), 0)

    def test_direct_unc_paths_are_rejected(self):
        for path in ("//host/share/private.py", r"\\host\share\private.py", r"\\?\C:\private.py"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                env_noticer.require_local_path(path)

    def test_oversize_source_is_rejected(self):
        with TemporaryDirectory() as directory:
            source = Path(directory) / "large.py"
            source.write_bytes(b" " * (env_helper.MAX_SOURCE_BYTES + 1))
            result = self.run_cli("env_helper.py", source)
            self.assertEqual(result.returncode, 1)
            self.assertNotIn(str(source), result.stdout + result.stderr)

    def test_source_symlink_is_not_followed(self):
        with TemporaryDirectory() as directory:
            private = Path(directory) / "target.txt"
            private.write_text(DUMMY_SECRET, encoding="utf-8")
            link = Path(directory) / "link.py"
            try:
                link.symlink_to(private)
            except (NotImplementedError, OSError):
                self.skipTest("Symlinks are unavailable.")
            result = self.run_cli("env_helper.py", link)
            self.assertEqual(result.returncode, 1)
            self.assertNotIn(str(private), result.stdout + result.stderr)
            self.assertNotIn(DUMMY_SECRET, result.stdout + result.stderr)

    def test_local_and_installed_imports_are_recognized(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "local_demo.py").touch()
            names = {"sys", "local_demo", "installed_demo", "missing_demo"}
            self.assertEqual(
                env_helper.detect_unresolved(names, root, {"installed_demo"}),
                ["missing_demo"],
            )
