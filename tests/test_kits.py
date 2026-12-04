from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET

from scripts import kits, places, studio


class KitTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = studio.create_project(Path(self.temp.name) / "kit-demo", "Build a test camp", [])

    def test_all_kits_compose_as_their_expected_script_types_with_original_source(self):
        for name, (side, folder, _) in kits.CATALOG.items():
            dest = kits.add(self.root, name)
            self.assertEqual(dest, self.root / "src" / side / folder)
            self.assertEqual(kits.add(self.root, name), dest)
        result = places.compose(self.root, self.root / studio.RECORDS)
        xml = ET.parse(result["place"])
        self.assertEqual(result["scripts"], 6)
        for side, folder, _ in kits.CATALOG.values():
            service = "ReplicatedStorage" if side == "shared" else "ServerScriptService"
            group = next(item for item in xml.findall(f"Item[@class='{service}']/Item")
                         if item.findtext("Properties/string") == folder)
            for path in (kits.KITS / folder).glob("*.luau"):
                kind = "Script" if path.name.endswith(".server.luau") else "ModuleScript"
                script = next(item for item in group.findall(f"Item[@class='{kind}']")
                              if item.findtext("Properties/string") == path.name.split(".")[0])
                self.assertEqual(script.findtext("Properties/ProtectedString"), path.read_text(encoding="utf8"))

    def test_conflicting_studio_instance_name_is_preserved(self):
        folder = self.root / "src" / "shared"
        folder.mkdir()
        authored = folder / "ForgeModels.luau"
        authored.write_text("return {}", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "already uses"):
            kits.add(self.root, "models")
        self.assertEqual(list(folder.iterdir()), [authored])

    def test_preserves_authored_changes(self):
        folder = kits.add(self.root, "shop")
        edited = folder / "Shop.luau"
        edited.write_text("return { price = 5 }", encoding="utf8")
        before = edited.read_bytes()
        with self.assertRaisesRegex(ValueError, "preserved"):
            kits.add(self.root, "shop")
        self.assertEqual(edited.read_bytes(), before)

    def test_other_files_alongside_installed_kit_stay_in_place(self):
        folder = kits.add(self.root, "models")
        custom = folder / "CampSign.luau"
        custom.write_text("return {}", encoding="utf8")
        kits.add(self.root, "models")
        self.assertEqual(custom.read_text(), "return {}")
