import argparse
import contextlib
import csv
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import studio


class StudioRunnerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()
        self.project = self.directory / "Camp & Delivery"

    def run_cli(self, *arguments, ok=True):
        result = subprocess.run([sys.executable, str(SCRIPTS / "studio.py"), *map(str, arguments)],
                                cwd=self.directory, capture_output=True, encoding="utf-8",
                                env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(result.returncode, 0 if ok else 2, result.stdout + result.stderr)
        return result.stdout if ok else result.stderr

    def make_project(self, idea="Carry deliveries by lantern light.", *extra):
        self.run_cli("new", "--out", self.project, "--idea", idea, *extra)
        return self.project / "game-forge"

    def test_new_keeps_literal_input_and_frozen_criteria(self):
        idea = "../../other-project\n# Title\n```\n$(echo unsafe)\n雪"
        records = self.make_project(idea, "--require", "Deliver exactly once | by walking", "--require", "Restart")
        intake = json.loads((records / "requirements.json").read_text(encoding="utf-8"))
        self.assertEqual(intake["idea"], idea)
        self.assertEqual(intake["requirements"], [
            {"id": "R-001", "criterion": "Deliver exactly once | by walking"},
            {"id": "R-002", "criterion": "Restart"},
        ])
        self.assertIn("    # Title\n    ```", (records / "brief.md").read_text(encoding="utf-8"))
        self.assertEqual({path.name for path in self.project.iterdir()}, {"AGENTS.md", "game-forge", "src"})
        self.assertIn("Explicit intake criteria: 2", self.run_cli("status", "--project", self.project))
        self.assertIn("verify the intended place", (self.project / "AGENTS.md").read_text(encoding="utf-8"))

    def test_new_never_merges_or_replaces_existing_output(self):
        self.project.mkdir()
        self.assertIn("already exists", self.run_cli("new", "--out", self.project, "--idea", "A", ok=False))
        self.assertEqual(list(self.project.iterdir()), [])
        marker = self.project / "AGENTS.md"
        marker.write_bytes(b"preexisting")
        self.run_cli("new", "--out", self.project, "--idea", "B", ok=False)
        self.assertEqual(marker.read_bytes(), b"preexisting")

    def test_new_rejects_invalid_input_without_creating_a_project(self):
        for arguments in (("--idea", "   "), ("--idea", "A\x1b[31m"),
                          ("--idea", "A", "--require", "Same", "--require", "Same ")):
            with self.subTest(arguments=arguments):
                self.run_cli("new", "--out", self.project, *arguments, ok=False)
                self.assertFalse(self.project.exists())
        self.run_cli("new", "--out", self.directory / "missing" / "child", "--idea", "A", ok=False)
        self.assertFalse((self.directory / "missing").exists())
        self.run_cli("new", "--out", self.directory / "AUX.md", "--idea", "A", ok=False)

    def test_failed_creation_rolls_back_only_owned_records(self):
        real_open = Path.open

        def fail_final_write(path, *args, **kwargs):
            if path.name == studio.INTAKE_FILE:
                (self.project / "foreign").write_bytes(b"keep")
                raise OSError("simulated write failure")
            return real_open(path, *args, **kwargs)

        with mock.patch.object(Path, "open", fail_final_write):
            with self.assertRaisesRegex(OSError, "simulated write failure"):
                studio.create_project(self.project, "A", [])
        self.assertEqual({file.name for file in self.project.iterdir()}, {"foreign"})
        self.assertEqual((self.project / "foreign").read_bytes(), b"keep")

    def test_status_detects_changes_to_the_intake(self):
        records = self.make_project()
        path = records / "requirements.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["idea"] = "Changed without a decision entry"
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assertIn("Invalid or changed frozen intake", self.run_cli("status", "--project", self.project, ok=False))
        self.assertIn("existing directory", self.run_cli("status", "--project", self.directory / "absent", ok=False))

    def test_asset_discovery_requires_no_write_and_encodes_query(self):
        records = self.make_project()
        before = (records / "assets.csv").read_bytes()
        output = self.run_cli("assets", "--project", self.project, "--query", "wood crate & role=/snow #雪")
        self.assertIn("polyhaven-wooden-crate", output)
        self.assertIn("%26+role%3D%2Fsnow+%23%E9%9B%AA", output)
        self.assertIn("https://create.roblox.com/store", output)
        self.assertEqual((records / "assets.csv").read_bytes(), before)
        output = self.run_cli("assets", "--project", self.project, "--query", "zzznomatch")
        self.assertIn("No bundled candidate matched", output)

    def test_asset_selection_is_idempotent_and_does_not_imply_verification(self):
        path = self.make_project() / "assets.csv"
        command = ["assets", "--project", self.project, "--query", "crate", "--select", "polyhaven-wooden-crate"]
        self.run_cli(*command, "--select", "polyhaven-wooden-crate")
        before = path.read_bytes()
        with path.open(encoding="utf-8", newline="") as stream:
            [row] = list(csv.DictReader(stream))
        self.assertEqual(row["status"], "selected candidate")
        self.assertEqual(row["rights_checked_at"], "")
        self.assertEqual(row["upload_authorized"], "")
        self.assertEqual(row["roblox_asset_id"], "")
        self.assertEqual(row["import_status"], "not imported")
        self.assertIn("https://polyhaven.com/license", row["rights_basis"])
        self.assertIn("preserved", self.run_cli(*command))
        self.assertEqual(path.read_bytes(), before)

    def test_asset_selection_preserves_existing_rows_on_error(self):
        path = self.make_project() / "assets.csv"
        command = ["assets", "--project", self.project, "--query", "crate", "--select", "polyhaven-wooden-crate"]
        before = path.read_bytes()
        self.assertIn("Unknown catalog key", self.run_cli(*command, "--select", "../foreign", ok=False))
        self.assertEqual(path.read_bytes(), before)
        lock = path.parent / ".assets-write.lock"
        lock.mkdir()
        self.assertIn("locked", self.run_cli(*command, ok=False))
        self.assertTrue(lock.is_dir())
        lock.rmdir()
        path.write_bytes(b"wrong,header\n")
        self.assertIn("do not match", self.run_cli(*command, ok=False))
        self.assertEqual(path.read_bytes(), b"wrong,header\n")
        self.assertFalse(lock.exists())

    def test_polyfork_selection_preserves_distinct_mesh_terms(self):
        path = self.make_project() / "assets.csv"
        output = self.run_cli("assets", "--project", self.project, "--query", "camp water jug",
                              "--select", "polyfork-camp-water-jug")
        with path.open(encoding="utf-8", newline="") as stream:
            [row] = list(csv.DictReader(stream))
        self.assertIn("https://polyfork.dev/asset/camp-water-jug-1aba54", output)
        self.assertIn("CC BY 4.0 for the free mesh", row["rights_basis"])
        self.assertIn("credit Polyfork", row["notes"])
        self.assertIn("HD edition have separate terms", row["notes"])
        self.assertEqual(row["rights_checked_at"], "")

    def test_asset_write_failure_preserves_previous_bytes(self):
        path = self.make_project() / "assets.csv"
        before = path.read_bytes()
        with mock.patch.object(Path, "replace", side_effect=OSError("write failure")):
            with self.assertRaisesRegex(OSError, "write failure"):
                studio.save_selections(path, [studio.CATALOG[0]])
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(list(path.parent.glob(".assets*")), [])

    def test_commands_reject_symlinked_sensitive_paths(self):
        records = self.make_project()
        victim = self.directory / "unrelated.csv"
        victim.write_text("preserve", encoding="utf-8")
        asset = records / "assets.csv"
        asset.unlink()
        try:
            asset.symlink_to(victim)
        except OSError as error:
            self.skipTest(f"Symlinks unavailable: {type(error).__name__}")
        self.assertIn("regular project file", self.run_cli(
            "assets", "--project", self.project, "--query", "crate", "--select", "polyhaven-wooden-crate", ok=False,
        ))
        self.assertEqual(victim.read_text(encoding="utf-8"), "preserve")
        alias = self.directory / "alias"
        alias.symlink_to(self.project, target_is_directory=True)
        self.run_cli("status", "--project", alias, ok=False)
        self.run_cli("new", "--out", alias, "--idea", "A", ok=False)

    def test_dry_run_shows_safe_cwd_and_never_executes_a_process(self):
        self.make_project()
        args = argparse.Namespace(project=self.project, dry_run=True, build=False)
        output = io.StringIO()
        with mock.patch.object(studio, "codex_executable", return_value=None), \
                mock.patch.object(studio.subprocess, "run") as run, contextlib.redirect_stdout(output):
            self.assertEqual(studio.launch_command(args), 0)
        run.assert_not_called()
        plan = json.loads(output.getvalue())
        self.assertEqual(plan["cwd"], str(self.project))
        self.assertFalse(plan["executable_found"])
        self.assertEqual(plan["argv"][:6], ["codex", "--no-daemon", "--sandbox", "workspace-write",
                                              "--ask-for-approval", "on-request"])
        self.assertIn("forced_login_method=chatgpt", plan["argv"])
        self.assertNotIn(str(self.project), plan["argv"])
        self.assertIn("OPENAI_API_KEY", plan["omit_from_environment"])

    def test_build_option_starts_with_the_saved_game_project(self):
        self.make_project()
        plan = json.loads(self.run_cli("launch", "--project", self.project, "--build", "--dry-run"))
        self.assertIn("playtest", plan["argv"][-1])
        self.assertEqual(plan["cwd"], str(self.project))

    def test_launch_uses_signed_in_chatgpt_and_child_terminal(self):
        self.make_project()
        args = argparse.Namespace(project=self.project, dry_run=False, build=False)
        child_bin = str(self.directory / "trusted" / "codex")
        login = subprocess.CompletedProcess([], 0, "Logged in using ChatGPT\n", "")
        child = subprocess.CompletedProcess([], 7)
        with mock.patch.object(studio, "codex_executable", return_value=child_bin), \
                mock.patch.object(studio.sys.stdin, "isatty", return_value=True), \
                mock.patch.object(studio.sys.stdout, "isatty", return_value=True), \
                mock.patch.dict(studio.os.environ, {"OPENAI_API_KEY": "fake"}), \
                mock.patch.object(studio.subprocess, "run", side_effect=[login, child]) as run:
            self.assertEqual(studio.launch_command(args), 7)
        preflight, interactive = run.call_args_list
        self.assertEqual(preflight.args[0], [child_bin, "--no-daemon", "login", "status"])
        self.assertEqual(interactive.args[0], [child_bin, *studio.CODEX_OPTIONS])
        self.assertEqual(interactive.kwargs["cwd"], self.project)
        self.assertNotIn("OPENAI_API_KEY", interactive.kwargs["env"])
        self.assertNotIn("capture_output", interactive.kwargs)

    def test_launch_stops_before_starting_codex_when_api_login_detected(self):
        self.make_project()
        args = argparse.Namespace(project=self.project, dry_run=False, build=False)
        result = subprocess.CompletedProcess([], 0, "Logged in using an API key\n", "")
        with mock.patch.object(studio, "codex_executable", return_value="trusted-codex"), \
                mock.patch.object(studio.sys.stdin, "isatty", return_value=True), \
                mock.patch.object(studio.sys.stdout, "isatty", return_value=True), \
                mock.patch.object(studio.subprocess, "run", return_value=result) as run:
            with self.assertRaisesRegex(studio.StudioError, "did not confirm a ChatGPT sign-in"):
                studio.launch_command(args)
        self.assertEqual(run.call_count, 1)


if __name__ == "__main__":
    unittest.main()
