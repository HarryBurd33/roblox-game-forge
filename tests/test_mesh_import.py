import importlib.util
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import library
import mesh_import
import places


class MeshImportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name).resolve()
        self.records = self.project / "game-forge"
        self.records.mkdir()
        (self.project / "src").mkdir()
        self.asset_id = library.BUNDLED.id
        self.glb = library.BUNDLED_GLB.read_bytes()
        with mock.patch.object(library, "cache_path", return_value=self.project / "absent-cache"):
            self.acquisition, self.receipt, _ = library.acquire(self.project, self.asset_id)

    def altered_glb(self, edit):
        length = struct.unpack_from("<I", self.glb, 12)[0]
        document = json.loads(self.glb[20:20 + length])
        edit(document)
        metadata = json.dumps(document).encode()
        metadata += b" " * (-len(metadata) % 4)
        chunks = struct.pack("<I4s", len(metadata), b"JSON") + metadata + self.glb[20 + length:]
        return struct.pack("<4sII", b"glTF", 2, len(chunks) + 12) + chunks

    def test_partial_prepare_keeps_a_concurrent_source_edit(self):
        publish = mesh_import.new_file
        created = []
        def interrupt(path, data):
            if created:
                created[0].write_text("-- edited independently", encoding="utf-8")
                raise OSError("second write failed")
            created.append(path)
            return publish(path, data)
        with mock.patch.object(mesh_import, "new_file", side_effect=interrupt):
            with self.assertRaisesRegex(OSError, "second write"):
                mesh_import.prepare(self.project, self.asset_id, "ForgeCampJug", 3.7)
        self.assertEqual(created[0].read_text(encoding="utf-8"), "-- edited independently")

    def test_bakes_jug_with_same_positions_normals_colors_and_corners_as_baseline(self):
        spec = importlib.util.spec_from_file_location("mesh_data_baseline",
                                                      library.BUNDLED_GLB.with_name("mesh_data.py"))
        baseline = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(baseline)
        expected = baseline.read_mesh()
        actual = mesh_import.decode_geometry(self.glb)
        self.assertEqual((actual.positions, actual.normals, actual.colors, actual.corners), expected)
        self.assertEqual(len(actual.corners), 694 * 3)
        self.assertGreater(actual.center[1], 0.2)
        self.assertAlmostEqual(min(point[1] + actual.center[1] for point in actual.positions), 0)

    def test_unsupported_geometry_fails_explicitly(self):
        edits = [
            (lambda doc: doc["nodes"][0].update(rotation=[0, 0, 0, 1]), "node transform"),
            (lambda doc: doc["nodes"][2]["matrix"].__setitem__(0, 2), "node matrix"),
            (lambda doc: doc.update(extensionsUsed=["KHR_texture_transform"]), "extensions"),
            (lambda doc: doc["materials"][0].update(alphaMode="BLEND"), "material"),
            (lambda doc: doc["meshes"][0]["primitives"][0]["attributes"].update(TEXCOORD_0=0), "vertex attributes"),
            (lambda doc: doc["accessors"][0].update(count=15_001), "accessor count"),
            (lambda doc: doc["bufferViews"][0].update(byteLength=12), "buffer view"),
            (lambda doc: doc["nodes"][0]["children"].append(0), "repeats a node"),
        ]
        for edit, error in edits:
            with self.subTest(error=error):
                with self.assertRaisesRegex(library.LibraryError, error):
                    mesh_import.decode_geometry(self.altered_glb(edit))

    def test_prepare_composes_both_script_types_and_preserves_existing_source(self):
        result = mesh_import.prepare(self.project, self.asset_id, "ForgeCampJug", 3.7)
        self.assertEqual(result["triangles"], 694)
        module, client = Path(result["module"]), Path(result["client"])
        self.assertIn(self.receipt["attribution"], module.read_text(encoding="utf-8"))
        renderer = client.read_text(encoding="utf-8")
        for text in ("ForgeCampJug", "CreateEditableMesh", "Content.fromObject", "[ForgeMesh] Ready",
                     "[ForgeMesh] Fallback", "ForgeMeshSHA256"):
            self.assertIn(text, renderer)
        self.assertNotIn("CreateAsset", renderer)
        self.assertEqual(mesh_import.prepare(self.project, self.asset_id, "ForgeCampJug", 3.7), result)

        composition = places.compose(self.project, self.records)
        self.assertEqual(composition["scripts"], 2)
        tree = ET.parse(composition["place"])
        self.assertEqual(len(tree.findall(".//Item[@class='ModuleScript']")), 1)
        self.assertEqual(len(tree.findall(".//Item[@class='LocalScript']")), 1)

        client.write_text("-- user edit\n", encoding="utf-8")
        module.unlink()
        with self.assertRaisesRegex(library.LibraryError, "Preserving existing source"):
            mesh_import.prepare(self.project, self.asset_id, "ForgeCampJug", 3.7)
        self.assertEqual(client.read_text(encoding="utf-8"), "-- user edit\n")
        self.assertFalse(module.exists())

    def test_changed_download_cannot_generate_source(self):
        path = self.acquisition / self.receipt["filename"]
        path.write_bytes(self.altered_glb(lambda doc: doc["nodes"][0].update(name="changed")))
        with self.assertRaisesRegex(library.LibraryError, "receipt check"):
            mesh_import.prepare(self.project, self.asset_id, "ForgeCampJug", 3.7)
        self.assertEqual(list((self.project / "src").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
