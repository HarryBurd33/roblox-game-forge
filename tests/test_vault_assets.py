import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import vault_assets as vault


class VaultAssetsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.container = Path(self.temp.name).resolve()
        self.root = self.container / "Adam Does Roblox Vault"
        self.pack = self.root / "13 Assets" / "Kenney" / "Interface Sounds"
        self.pack.mkdir(parents=True)
        self.license = self.pack / "License.txt"
        self.license.write_text("Kenney. CC0 https://creativecommons.org/publicdomain/zero/1.0/")
        self.sound = self.pack / "click.ogg"
        self.sound.write_bytes(b"test audio bytes")

    def test_local_search_rights_and_current_fingerprint(self):
        self.assertEqual(vault.vault_root(self.container), self.root)
        result = vault.search(self.root, "interface click", "audio", 1)
        self.assertEqual(len(result), 1)
        record = vault.describe(self.root, result[0]["path"])
        self.assertEqual(record["sha256"][result[0]["path"]], hashlib.sha256(self.sound.read_bytes()).hexdigest())
        self.assertEqual(record["creator"], "Kenney")
        self.assertEqual(record["license"], "CC0-1.0")
        self.assertEqual(list(record["evidence"]), [self.license.relative_to(self.root).as_posix()])
        self.license.write_text("Unverified")
        self.assertEqual(vault.search(self.root, "click", None, 1), [])

    def test_scoped_model_manifest_and_companions(self):
        provider = self.root / "13 Assets" / "Poly Haven"
        pack = provider / "Models" / "Lantern_01"
        pack.mkdir(parents=True)
        license_file = self.root / "LICENSE.md"
        license_file.write_text("| 13 Assets/Poly Haven | Poly Haven | CC0 |")
        manifest = provider / "polyhaven_manifest.json"
        manifest.write_text(json.dumps([{"slug": "Lantern_01", "type": "models", "authors": ["Example author"],
                                         "url": "https://polyhaven.com/a/Lantern_01"}]))
        model = pack / "lamp.gltf"
        buffer = pack / "lamp.bin"
        buffer.write_bytes(b"buffer")
        model.write_text(json.dumps({"buffers": [{"uri": "lamp.bin"}]}))
        rel = model.relative_to(self.root).as_posix()
        data = vault.describe(self.root, rel)
        self.assertEqual(data["creator"], "Example author")
        self.assertEqual(data["dependencies"], [buffer.relative_to(self.root).as_posix()])
        self.assertEqual(len(data["sha256"]), 4)
        model.write_text(json.dumps({"buffers": [{"uri": "https://example.org/data"}]}))
        with self.assertRaisesRegex(ValueError, "inside the asset pack"):
            vault.describe(self.root, rel)
        model.write_text(json.dumps({"images": [{"uri": "missing.png"}]}))
        with self.assertRaisesRegex(ValueError, "missing"):
            vault.describe(self.root, rel)
        license_file.write_text("An unrelated pack is CC0.")
        self.assertEqual(vault.search(self.root, "lamp", "model", 1), [])

    def test_link_is_local_and_preserves_existing_selection(self):
        target = self.container / ".forge" / "vault-source.json"
        with patch.object(vault, "LOCATOR", target):
            vault.link_vault(self.root)
            snapshot = target.read_bytes()
            self.assertEqual(Path(vault.linked_vault()), self.root)
            vault.link_vault(self.root)
            with self.assertRaisesRegex(ValueError, "different vault"):
                vault.link_vault(self.container)
            self.assertEqual(target.read_bytes(), snapshot)

    def test_excludes_opaque_links_and_scripts(self):
        (self.pack / "click.py").write_text("test")
        (self.pack / "Preview.png").write_bytes(b"thumbnail")
        outside = self.container / "outside"
        outside.mkdir()
        (outside / "click_copy.ogg").write_bytes(b"external")
        try:
            (self.pack / "linked").symlink_to(outside, target_is_directory=True)
            (self.pack / "shortcut.ogg").symlink_to(outside / "click_copy.ogg")
        except OSError:
            pass  # Some Windows environments do not grant symbolic-link creation.
        self.assertEqual([x["path"] for x in vault.candidates(self.root)],
                         [self.sound.relative_to(self.root).as_posix()])
