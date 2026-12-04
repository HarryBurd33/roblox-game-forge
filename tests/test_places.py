import io
import json
import os
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import places
import studio


class PlaceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name).resolve() / "Project with spaces"
        self.start = ["start", "--idea", "Fireflies & light", "--out", str(self.project), "--no-open"]

    def run_ok(self, argv):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(studio.main(argv), 0)
        return json.loads(out.getvalue())

    def test_retry_and_rebuild(self):
        first = self.run_ok(self.start)
        resumed = self.run_ok(self.start)
        self.assertEqual(resumed["state"], "resume")
        self.assertEqual(resumed["places"], [first["place"]])
        src = self.project / "src"
        (src / "server" / "Loop.server.luau").write_text('print("<light>")', encoding="utf-8")
        folder = src / "shared" / "Levels"
        folder.mkdir()
        (folder / "Settings.luau").write_text("return {}", encoding="utf-8")
        build = self.run_ok(["compose", "--project", str(self.project)])
        self.assertEqual(build["scripts"], 2)
        self.assertNotEqual(first["place"], build["place"])
        self.assertEqual(build["marker"], first["marker"])
        self.assertTrue(Path(first["place"]).is_file())
        root = ET.parse(build["place"])
        self.assertEqual(root.find(".//Item[@class='Workspace']/Item[@class='StringValue']/Properties/string[@name='Value']").text, build["revision"])
        self.assertEqual(root.find(".//Item[@class='Script']/Properties/ProtectedString").text, 'print("<light>")')
        self.assertIsNotNone(root.find(".//Item[@class='ReplicatedStorage']/Item[@class='Folder']/Item[@class='ModuleScript']"))

    def test_preserve_existing_edited_build_and_legacy_sources(self):
        build = self.run_ok(self.start)
        place = Path(build["place"])
        place.write_bytes(b"manual version")
        with self.assertRaisesRegex(ValueError, "another writer changed"):
            places.compose(self.project, self.project / "game-forge")
        self.assertEqual(place.read_bytes(), b"manual version")
        self.assertEqual(self.run_ok(self.start)["places"], [str(place)])
        legacy = self.project.parent / "legacy"
        studio.create_project(legacy, "A", [])
        with patch.object(studio, "request_open") as start, redirect_stdout(io.StringIO()):
            self.assertEqual(studio.main(["start", "--out", str(legacy), "--idea", "A"]), 0)
            start.assert_not_called()
        self.assertFalse((legacy / "builds").exists())

    def test_invalid_context_and_name_collision(self):
        self.run_ok(self.start)
        src = self.project / "src" / "client"
        wrong = src / "Loop.server.luau"
        wrong.touch()
        with self.assertRaisesRegex(ValueError, "belongs under"):
            places.compose(self.project, self.project / "game-forge")
        wrong.unlink()
        (src / "Loop.luau").touch()
        (src / "Loop.client.luau").touch()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            places.compose(self.project, self.project / "game-forge")

    def test_macos_passes_path_as_one_native_argument(self):
        path = "/tmp/place with spaces.rbxlx"
        with patch.object(places.sys, "platform", "darwin"), patch.object(places.subprocess, "run") as run:
            places.open_place(path)
        self.assertEqual(run.call_args.args[0][-4:], ["-localPlaceFile", path, "-task", "EditFile"])

    def test_repeated_launch_deduplicated_and_failures_can_retry(self):
        first = self.run_ok(self.start)
        records = self.project / "game-forge"
        with patch.object(places, "open_place", side_effect=OSError("test launch")):
            with self.assertRaises(OSError):
                places.request_open(records, first["place"])
        with patch.object(places, "open_place") as launch:
            self.assertTrue(places.request_open(records, first["place"]))
            self.assertFalse(places.request_open(records, first["place"]))
            self.assertTrue(places.request_open(records, first["place"], reopen=True))
            self.assertEqual(launch.call_count, 2)

    def test_staging_preserves_source_snapshot_and_subsequent_edits(self):
        build = self.run_ok(self.start)
        source = Path(build["place"])
        original = source.read_bytes()
        cmd = ["stage", "--project", str(self.project), "--from", str(source)]
        result = self.run_ok(cmd)
        stage = Path(result["place"])
        self.assertEqual(stage.read_bytes(), original)
        stage.write_bytes(b"local edit")
        self.assertEqual(self.run_ok(cmd), result)
        self.assertEqual(stage.read_bytes(), b"local edit")
        self.assertEqual(source.read_bytes(), original)
        self.assertEqual(Path(result["original_snapshot"]).read_bytes(), original)

    def test_existing_stage_cannot_alias_the_original(self):
        build = self.run_ok(self.start)
        source = Path(build["place"])
        result = places.stage_place(self.project, source)
        staged = Path(result["place"])
        staged.unlink()
        os.link(source, staged)
        with self.assertRaisesRegex(ValueError, "separate regular file"):
            places.stage_place(self.project, source)

    def test_hidden_sources_excluded_like_the_pipeline_artifact_hash(self):
        original = self.run_ok(self.start)
        hidden = self.project / "src/server/.history"
        hidden.mkdir()
        (hidden / "Old.server.luau").write_text("print(42)", encoding="utf-8")
        self.assertEqual(self.run_ok(["compose", "--project", str(self.project)])["revision"], original["revision"])
