from pathlib import Path
from unittest.mock import patch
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
        count = 0
        services = {"client": ".//Item[@class='StarterPlayerScripts']", "server": "./Item[@class='ServerScriptService']",
                    "shared": "./Item[@class='ReplicatedStorage']"}
        for side, folder, _ in kits.CATALOG.values():
            for path in (kits.KITS / folder).rglob("*.luau"):
                context = path.parent.name if side == "kits" else side
                group = next(item for item in xml.findall(services[context] + "/Item")
                             if item.findtext("Properties/string") == folder)
                kind = ("Script" if path.name.endswith(".server.luau") else
                        "LocalScript" if path.name.endswith(".client.luau") else "ModuleScript")
                script = next(item for item in group.findall(f"Item[@class='{kind}']")
                              if item.findtext("Properties/string") == places.instance_name(path))
                self.assertEqual(script.findtext("Properties/ProtectedString"), path.read_text(encoding="utf8"))
                count += 1
        self.assertEqual(result["scripts"], count)

    def test_independent_selection_and_fit(self):
        self.assertEqual(kits.suggestions("Build a quiet walking trail"), [])
        self.assertEqual([x["kit"] for x in kits.suggestions("Add VIP pads, a prize wheel, and event codes")],
                         ["pass-pads", "spin-wheel", "codes"])
        self.assertEqual([x["kit"] for x in kits.suggestions("No prize wheel, add redeemable codes")], ["codes"])
        self.assertEqual(kits.suggestions("VIP pads", [{"criterion": "No microtransactions"}]), [])
        self.assertEqual(kits.suggestions("A community code station", [{"criterion": "No codes"}]), [])
        self.assertEqual(kits.suggestions("A carnival prize wheel", [{"criterion": "No random rewards"}]), [])

    def test_negated_list_and_fresh_request(self):
        for idea, expected in (
            ("No combat and a prize wheel with flowers", ["spin-wheel"]),
            ("No combat and add gift codes", ["codes"]),
            ("No codes and spin wheels", []),
            ("A free prize wheel but no paid random rewards", ["spin-wheel"]),
        ):
            with self.subTest(idea=idea):
                self.assertEqual([item["kit"] for item in kits.suggestions(idea)], expected)

    def test_cross_service_conflicts_are_detected_before_install_or_build(self):
        src = self.root / "src"
        (src / "client").mkdir()
        authored = src / "client" / "ForgeSpinWheel.client.luau"
        authored.write_text("-- preserve", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "already uses"):
            kits.add(self.root, "spin-wheel")
        self.assertFalse((src / "kits" / "ForgeSpinWheel").exists())
        authored.unlink()
        dest = kits.add(self.root, "spin-wheel")
        authored.write_text("-- restored", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "already uses"):
            places.compose(self.root, self.root / studio.RECORDS)
        self.assertTrue(dest.is_dir())
        self.assertEqual(authored.read_text(encoding="utf-8"), "-- restored")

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

    def test_free_reward_kits_each_compose_without_a_shop(self):
        for name in ("codes", "spin-wheel"):
            with self.subTest(kit=name):
                root = studio.create_project(Path(self.temp.name) / name,
                                             "Build a free garden", ["No microtransactions"])
                kits.add(root, name)
                result = places.compose(root, root / studio.RECORDS)
                xml = ET.parse(result["place"])
                namespace = kits.CATALOG[name][1]
                self.assertEqual(result["shop_scripts"], 0)
                for service in ["ServerScriptService", "StarterPlayerScripts"]:
                    groups = xml.findall(f".//Item[@class='{service}']/Item[@class='Folder']")
                    self.assertEqual([item.findtext("Properties/string[@name='Name']") for item in groups],
                                     [namespace])

    def test_partial_cross_service_reinstall_preserves_user_config_and_existing_build(self):
        dest = kits.add(self.root, "codes")
        initial = places.compose(self.root, self.root / studio.RECORDS)
        saved = Path(initial["place"]).read_bytes()
        config = dest / "server" / "Codebook.luau"
        client = dest / "client" / "CodeEntry.client.luau"
        custom = config.read_bytes().replace(b"FIRSTLIGHT", b"GARDENFEST")
        config.write_bytes(custom)
        client.unlink()
        with self.assertRaisesRegex(ValueError, "preserved"):
            kits.add(self.root, "codes")
        self.assertEqual(config.read_bytes(), custom)
        self.assertFalse(client.exists())
        self.assertEqual(Path(initial["place"]).read_bytes(), saved)

    def test_legacy_kit_respects_case_variant_cross_service_folder(self):
        src = self.root / "src"
        shared = src / "kits" / "forgemodels" / "shared"
        shared.mkdir(parents=True)
        authored = shared / "Custom.luau"
        authored.write_text("return true", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "already uses"):
            kits.add(self.root, "models")
        self.assertFalse((src / "shared" / "ForgeModels").exists())
        self.assertEqual(authored.read_text(encoding="utf-8"), "return true")

    def test_unembedded_service_note_can_share_cross_kit_name(self):
        source = self.root / "src" / "client"
        source.mkdir()
        note = source / "ForgeCodes"
        note.write_text("local design notes", encoding="utf-8")
        kits.add(self.root, "codes")
        places.compose(self.root, self.root / studio.RECORDS)
        self.assertEqual(note.read_text(encoding="utf-8"), "local design notes")

    def test_packaged_link_is_rejected_before_install(self):
        fake = Path(self.temp.name) / "fake-kits"
        server = fake / "ForgeCodes" / "server"
        server.mkdir(parents=True)
        other = fake / "another-document.txt"
        other.write_text("ordinary local text", encoding="utf-8")
        try:
            (server / "Codebook.luau").symlink_to(other)
        except OSError as error:
            self.skipTest(f"Cannot make a test symlink: {error}")
        with patch.object(kits, "KITS", fake.resolve()), self.assertRaisesRegex(ValueError, "packaged"):
            kits.add(self.root, "codes")
        self.assertFalse((self.root / "src" / "kits" / "ForgeCodes").exists())
