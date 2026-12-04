import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class PipelineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()
        self.project = self.folder / "Game project"
        result = subprocess.run([sys.executable, str(SCRIPTS / "studio.py"), "new", "--out", str(self.project),
                                 "--idea", "Bring lantern oil to a trail shelter.", "--require", "Refuel the shelter"],
                                capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.records = self.project / "game-forge"
        self.evidence = self.records / "evidence"
        self.evidence.mkdir()
        self.state = self.records / "pipeline.sqlite3"

    def command(self, *args):
        return [sys.executable, str(SCRIPTS / "pipeline.py"), "--project", str(self.project), *map(str, args)]

    def cli(self, *args, expected=0):
        result = subprocess.run(self.command(*args), capture_output=True, encoding="utf-8", cwd=self.folder)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result.stdout if expected == 0 else result.stderr

    def evidence_path(self, name, **data):
        file = self.evidence / f"{name}.json"
        file.write_text(json.dumps(data), encoding="utf-8")
        return file.relative_to(self.project).as_posix()

    def record(self, stage, *, name=None, expected=0, result="pass", artifact=None, build=None, **data):
        evidence = self.evidence_path(name or stage, result=result, summary=f"Synthetic {stage} record", **data)
        args = ["record", stage, "--evidence", evidence]
        if artifact is not None:
            args.extend(["--artifact", artifact])
        if build is not None:
            args.extend(["--for-build", build])
        return self.cli(*args, expected=expected)

    def status(self):
        return json.loads(self.cli("status", "--json"))

    def history(self):
        return json.loads(self.cli("history", "--json"))

    def brief(self, **extra):
        self.record("brief", loop="Take and deliver fuel", acceptance={"R-001": "First delivery lights the lamp"},
                    targets={"keyboard": "studio", "touch": "emulated"}, **extra)

    def build(self):
        (self.project / "src" / "Game.luau").write_text("return 1\n", encoding="utf-8")
        (self.project / "src" / "optional-empty.lua").touch()
        self.record("build", artifact="src", builder="Builder A", edit_location="src/Game.luau",
                    recovery_point="Original backup recorded", asset_basis="Local placeholders")
        return self.status()["stages"]["build"]["revision"]

    def playtest(self, build, **overrides):
        details = {"evidence_type": "live-studio", "observer": "Tester A", "place": "Local fictional place",
                   "run_id": "P-01", "onboarding": "HUD pointed to the oil store", "core_loop": "Lamp lit",
                   "failure_or_invalid_input": "Empty delivery rejected", "restart_and_repeat": "Reset and replayed",
                   "client_output": "Inspected client output", "server_output": "Inspected server output",
                   "acceptance": {"R-001": "Saw lamp turn on"},
                   "controls": {"keyboard": {"mode": "studio", "input": "E", "observed": "Refueled"},
                                "touch": {"mode": "emulated", "input": "Tap use", "observed": "Refueled"}}}
        return self.record("playtest", build=build, **{**details, **overrides})

    def first_player(self, build, **overrides):
        details = {"evidence_type": "live-studio", "observer": "Tester A", "place": "Local fictional place",
                   "tester": "Tester B", "tester_kind": "human", "run_id": "P-02", "input_profile": "keyboard",
                   "built_game": False, "previously_played": False, "received_hints": False,
                   "first_action": "Reads HUD, walks to oil", "confusion": "Pauses at sign", "outcome": "Lights lamp",
                   "input_sequence": "Walked with W and activated with E"}
        return self.record("first-player", build=build, **{**details, **overrides})

    def reopen(self, build):
        (self.project / "Game.rbxlx").write_text("<roblox version='4'></roblox>\n", encoding="utf-8")
        self.record("reopen", build=build, artifact="Game.rbxlx", evidence_type="live-studio", observer="Tester A",
                    place="Local fictional place", run_id="P-03", mode="reopen", procedure="Opened Game.rbxlx",
                    observed="The restored place accepted the normal input and the lamp lit")

    def test_read_only_next_and_legacy_project(self):
        self.assertIn("Next: brief.", self.cli())
        self.assertFalse(self.state.exists())
        (self.records / "requirements.json").unlink()
        self.brief()
        self.assertEqual(self.status()["next"], "build")

    def test_brief_preserves_intake_and_corrupt_intake_does_not_fall_back(self):
        error = self.record("brief", expected=2, loop="Take fuel", acceptance={"P-001": "Can take fuel"},
                            targets={"keyboard": "studio"})
        self.assertIn("missing R-001", error)
        self.assertEqual(self.history(), [])
        (self.records / "requirements.json").write_text("{}", encoding="utf-8")
        self.assertIn("Invalid or changed frozen intake", self.cli("status", expected=2))

    def test_artifact_evidence_required_and_cannot_leave_project(self):
        self.brief()
        error = self.record("build", expected=2, builder="Builder A", edit_location="Source", recovery_point="Backup",
                            asset_basis="Local")
        self.assertIn("needs an editable", error)
        outside = self.folder / "outside.luau"
        outside.write_text("return 0\n", encoding="utf-8")
        link = self.project / "src" / "Outside.luau"
        try:
            link.symlink_to(outside)
        except OSError as error:
            self.skipTest(f"Symbolic links unavailable: {error}")
        error = self.record("build", expected=2, artifact="src", edit_location="Source", recovery_point="Backup",
                            asset_basis="Local")
        self.assertIn("no symbolic links", error)
        self.assertEqual(len(self.history()), 1)

    def test_end_to_end_and_revision_invalidation(self):
        self.brief()
        self.cli("skip", "production", "--reason", "Media is outside the playable slice")
        build = self.build()
        self.playtest(build)
        self.first_player(build)
        self.record("retest", build=build, repairs={})
        self.reopen(build)
        self.record("review", build=build, reviewer="Reviewer", scope_match="Matches accepted prototype scope",
                    limitations="Touch was emulated", handoff="See game-forge/handoff.md")
        status = self.status()
        self.assertIsNone(status["next"])
        self.assertEqual(status["stages"]["production"]["status"], "skipped")
        self.assertIn("Reviewed playable stage recorded", self.cli())
        (self.project / "src" / "NewDependency.luau").write_text("return 2", encoding="utf-8")
        status = self.status()
        self.assertEqual(status["next"], "build")
        self.assertEqual(status["stages"]["review"]["status"], "stale")
        error = self.record("playtest", expected=2, result="unavailable", build=build)
        self.assertIn("needs current evidence for build", error)
        self.record("build", artifact="src", builder="Builder A", edit_location="src", recovery_point="Backup",
                    asset_basis="Local")
        error = self.record("playtest", expected=2, result="unavailable", build=build)
        self.assertIn("requires --for-build", error)
        self.assertEqual(self.history()[-2]["stage"], "review")

    def test_live_controls_and_first_player_gates_leave_parallel_work(self):
        self.brief()
        build = self.build()
        self.assertIn("needs live-studio", self.playtest(build, expected=2, evidence_type="static"))
        self.assertIn("missing observations for 'touch'", self.playtest(build, expected=2, controls={
            "keyboard": {"mode": "studio", "input": "E", "observed": "Refueled"}}))
        self.playtest(build)
        self.assertIn("requires a new tester", self.first_player(build, expected=2, received_hints=True))
        self.record("first-player", build=build, result="unavailable")
        status = self.status()
        self.assertEqual(status["next"], "first-player")
        self.assertIn("reopen", status["other_available"])
        self.assertNotIn("Reviewed playable stage recorded", self.cli())
        self.reopen(build)
        self.assertEqual(self.status()["stages"]["reopen"]["status"], "accepted")

    def test_finding_survives_build_change_and_artifact_history_survives_rework(self):
        self.brief()
        build = self.build()
        self.record("playtest", build=build, result="fail", name="playtest-failed",
                    findings={"D-001": "Lamp does not light"})
        self.cli("rework", "build", "--reason", "Repair the lamp handler")
        repaired = self.build()
        self.assertNotEqual(repaired, build)
        self.playtest(repaired)
        self.first_player(repaired)
        self.assertIn("missing D-001", self.record("retest", build=repaired, expected=2, repairs={}))
        self.record("retest", build=repaired, evidence_type="live-studio",
                    repairs={"D-001": {"change": "Use authoritative delivery", "run_id": "P-04",
                                       "observed": "Lamp lights after actual delivery and reset"}})
        self.assertEqual(self.status()["stages"]["retest"]["status"], "accepted")
        self.cli("rework", "playtest", "--reason", "Need to add touch restart observations")
        self.assertEqual(self.status()["stages"]["first-player"]["status"], "accepted")
        self.assertEqual(self.status()["stages"]["retest"]["status"], "stale")
        self.assertEqual(self.history()[2]["result"], "fail")

    def test_concurrent_identical_records_are_retry_safe(self):
        path = self.evidence_path("brief", result="pass", summary="Synthetic scope", loop="Carry oil",
                                  acceptance={"R-001": "Refuel the lamp"}, targets={"keyboard": "studio"})
        command = self.command("record", "brief", "--evidence", path)
        first = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
        second = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
        outputs = [process.communicate(timeout=10) for process in (first, second)]
        self.assertEqual((first.returncode, second.returncode), (0, 0), outputs)
        self.assertEqual(len(self.history()), 1)
        (self.project / path).write_text("{}", encoding="utf-8")
        self.assertEqual(self.status()["stages"]["brief"]["status"], "stale")

    def test_independent_agent_first_player_and_repeat_guard(self):
        self.brief()
        build = self.build()
        mode = {"tester_kind": "independent-agent", "prior_game_context": False}
        self.assertIn("identities must differ", self.first_player(build, expected=2, tester=" builder a ", **mode))
        self.assertIn("separate context", self.first_player(build, expected=2, tester_kind="independent-agent",
                                                          prior_game_context=True))
        self.assertIn("input_sequence", self.first_player(build, expected=2, input_sequence=" ", **mode))
        self.first_player(build, **mode)
        self.assertIn("Already recorded", self.first_player(build, **mode))
        self.assertEqual(self.status()["stages"]["first-player"]["tester_kind"], "independent-agent")
        self.assertIn("already played", self.first_player(build, expected=2, name="reused-agent", run_id="P-99", **mode))
        self.cli("rework", "build", "--reason", "Use a new visual cue")
        new_build = self.build()
        self.assertIn("already played", self.first_player(new_build, expected=2, name="previous-agent", **mode))

    def test_brief_can_require_human_tester(self):
        self.brief(first_player_kind="human")
        build = self.build()
        self.assertIn("requires a human", self.first_player(build, expected=2, tester_kind="independent-agent",
                                                           prior_game_context=False))
        self.first_player(build)


if __name__ == "__main__":
    unittest.main()
