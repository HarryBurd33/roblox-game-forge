import contextlib
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock
from urllib.error import HTTPError


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import library


def catalog_item(asset_id, title, kind):
    return {"id": asset_id, "title": title, "type": kind, "triangles": 102,
            "kit": "test-kit", "page": f"{library.SITE}/asset/{asset_id}",
            "glb": f"{library.SITE}/cdn/{asset_id}.glb"}


class LibraryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()
        self.cache = self.directory / ".forge" / "library" / "polyfork-catalog.json"
        self.project = self.directory / "camp game"
        self.records = self.project / "game-forge"
        self.records.mkdir(parents=True)
        cache_patch = mock.patch.object(library, "cache_path", return_value=self.cache)
        self.addCleanup(cache_patch.stop)
        cache_patch.start()
        self.asset_id = library.BUNDLED.id
        self.glb = library.BUNDLED_GLB.read_bytes()
        self.catalog = {
            "site": library.SITE,
            "licence": library.TERMS_URL,
            "models": 3,
            "kits": [{"id": "test-kit", "title": "Campground & Lake"}],
            "assets": [
                catalog_item(self.asset_id, "Camp Water Jug", "prop"),
                catalog_item("garden-watering-jug-a123", "Garden Water Jug", "prop"),
                catalog_item("water-jug-house-b456", "Water Jug House", "building"),
            ],
        }

    def raw_catalog(self):
        return json.dumps(self.catalog).encode()

    def refresh(self):
        with mock.patch.object(library, "fetch", return_value=self.raw_catalog()) as fetch:
            self.assertEqual(library.refresh_catalog(), 3)
        fetch.assert_called_once_with(library.CATALOG_URL, library.CATALOG_LIMIT)

    def test_search_uses_cache_without_network_and_orders_by_relevance(self):
        self.refresh()
        with mock.patch.object(library, "fetch", side_effect=AssertionError("Search accessed network")):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(library.main(["search", "--query", "Campground WATER jug", "--json"]), 0)
            result = json.loads(out.getvalue())
            self.assertEqual(result["source"], "local catalog cache")
            self.assertEqual(result["catalog_count"], 3)
            self.assertFalse(result["license_verified"])
            self.assertEqual([asset["id"] for asset in result["results"]], [
                self.asset_id, "garden-watering-jug-a123", "water-jug-house-b456",
            ])
            matches, found = library.search(library.load_catalog(), "water jug", "prop", 1)
            self.assertEqual(found, 2)
            self.assertEqual(len(matches), 1)
            self.assertEqual(library.search(library.load_catalog(), "nozzle", None, 10), ([], 0))

    def test_bad_refresh_preserves_previous_cache(self):
        self.refresh()
        original = self.cache.read_bytes()
        for url in ("http://169.254.169.254/latest/meta-data", "https://polyfork.dev/cdn/other.glb",
                    f"https://polyfork.dev@somewhere.invalid/cdn/{self.asset_id}.glb"):
            with self.subTest(url=url):
                self.catalog["assets"][0]["glb"] = url
                with mock.patch.object(library, "fetch", return_value=self.raw_catalog()):
                    with self.assertRaisesRegex(library.LibraryError, "unexpected GLB"):
                        library.refresh_catalog()
                self.assertEqual(self.cache.read_bytes(), original)

    def test_rejects_invalid_catalog_shapes(self):
        self.catalog["assets"][0]["kit"] = []
        with self.assertRaisesRegex(library.LibraryError, "invalid fields"):
            library.parse_catalog(self.raw_catalog())
        self.catalog["assets"][0]["kit"] = "test-kit"
        self.catalog["assets"][1] = self.catalog["assets"][0]
        with self.assertRaisesRegex(library.LibraryError, "invalid fields"):
            library.parse_catalog(self.raw_catalog())
        with self.assertRaisesRegex(library.LibraryError, "invalid JSON"):
            library.parse_catalog(b'{"site":')

    def test_selected_asset_acquisition_records_and_reuses_verified_local_file(self):
        self.refresh()
        with mock.patch.object(library, "fetch", return_value=self.glb) as fetch:
            directory, receipt, status = library.acquire(self.project, self.asset_id)
        fetch.assert_called_once_with(library.BUNDLED.download, library.GLB_LIMIT)
        self.assertEqual(status, "acquired")
        self.assertEqual(directory, self.records / "library" / "polyfork" / self.asset_id)
        self.assertEqual((directory / receipt["filename"]).read_bytes(), self.glb)
        saved = (directory / "receipt.json").read_bytes()
        self.assertEqual(json.loads(saved), receipt)
        self.assertEqual(receipt["creator"], "Polyfork")
        self.assertEqual(receipt["license"], "CC-BY-4.0")
        self.assertEqual(receipt["acquisition_source"], "publisher CDN")
        self.assertEqual(receipt["sha256"], hashlib.sha256(self.glb).hexdigest())
        self.assertIn(self.asset_id, receipt["attribution"])
        self.assertFalse(receipt["modified"])
        with mock.patch.object(library, "fetch", side_effect=AssertionError("Repeat accessed network")):
            self.assertEqual(library.acquire(self.project, self.asset_id), (directory, receipt, "already_acquired"))
        self.assertEqual((directory / "receipt.json").read_bytes(), saved)
        changed_receipt = {**receipt, "sha256": "0" * 64}
        (directory / "receipt.json").write_text(json.dumps(changed_receipt), encoding="utf-8")
        with self.assertRaisesRegex(library.LibraryError, "receipt check"):
            library.acquire(self.project, self.asset_id)
        self.assertEqual(json.loads((directory / "receipt.json").read_bytes()), changed_receipt)

    def test_shipped_asset_works_without_refresh_or_internet(self):
        with mock.patch.object(library, "fetch", side_effect=AssertionError("Bundled asset accessed network")):
            catalog = library.load_catalog()
            self.assertEqual(catalog.source, "bundled example")
            self.assertEqual(list(catalog.assets), [self.asset_id])
            _, receipt, status = library.acquire(self.project, self.asset_id)
            self.assertEqual(status, "acquired")
            self.assertEqual(receipt["acquisition_source"], "bundled example")
            self.assertEqual(receipt["sha256"], library.BUNDLED_SHA256)

    def test_failed_asset_validation_leaves_project_unchanged(self):
        self.refresh()
        size = struct.unpack_from("<I", self.glb, 12)[0]
        data = json.loads(self.glb[20:20 + size])
        data["images"] = [{"uri": "https://somewhere.invalid/resource.png"}]
        metadata = json.dumps(data).encode()
        metadata += b" " * (-len(metadata) % 4)
        chunks = struct.pack("<I4s", len(metadata), b"JSON") + metadata + self.glb[20 + size:]
        external = struct.pack("<4sII", b"glTF", 2, len(chunks) + 12) + chunks
        for candidate, expected in ((b"<html>error</html>", "complete GLB"), (external, "external resource"),
                                    (self.glb.replace(b"CC-BY-4.0", b"LicenseXX"), "per-file CC BY")):
            with self.subTest(expected=expected):
                with mock.patch.object(library, "fetch", return_value=candidate):
                    with self.assertRaisesRegex(library.LibraryError, expected):
                        library.acquire(self.project, self.asset_id)
                self.assertEqual(list(self.records.iterdir()), [])
        with mock.patch.object(library, "fetch", return_value=self.glb):
            with self.assertRaisesRegex(library.LibraryError, "per-file CC BY"):
                library.acquire(self.project, "water-jug-house-b456")
        self.assertEqual(list(self.records.iterdir()), [])

    def test_refuses_project_library_and_cache_symlinks(self):
        elsewhere = self.directory / "elsewhere"
        elsewhere.mkdir()
        try:
            (self.records / "library").symlink_to(elsewhere, target_is_directory=True)
            (self.directory / ".forge").symlink_to(elsewhere, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"Cannot create symlinks on this test host: {error}")
        with self.assertRaisesRegex(library.LibraryError, "aliases"):
            library.acquire(self.project, self.asset_id)
        with mock.patch.object(library, "fetch", side_effect=AssertionError("Refresh accessed network")):
            with self.assertRaisesRegex(library.LibraryError, "aliases"):
                library.refresh_catalog()
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_rejects_path_traversal_and_unknown_selection_without_network(self):
        with mock.patch.object(library, "fetch", side_effect=AssertionError("Invalid selection accessed network")):
            with self.assertRaisesRegex(library.LibraryError, "asset ID"):
                library.acquire(self.project, "../../elsewhere")
            with self.assertRaisesRegex(library.LibraryError, "No matching Polyfork"):
                library.acquire(self.project, "unlisted-asset")
        self.assertEqual(list(self.records.iterdir()), [])

    def test_network_reads_are_bounded_and_rate_limits_stop_without_retry(self):
        class Response(io.BytesIO):
            headers = {}

            def geturl(self):
                return library.CATALOG_URL

        oversized = Response(b"0123456789abcdef")
        with mock.patch.object(library, "build_opener") as build:
            build.return_value.open.return_value = oversized
            with self.assertRaisesRegex(library.LibraryError, "8-byte limit"):
                library.fetch(library.CATALOG_URL, 8)
            build.return_value.open.assert_called_once()
            request = build.return_value.open.call_args.args[0]
            self.assertEqual(request.get_header("User-agent"), library.USER_AGENT)
            self.assertIsInstance(build.call_args.args[1], library.NoRedirects)
            build.return_value.open.reset_mock()
            build.return_value.open.side_effect = HTTPError(library.CATALOG_URL, 429, "too many", {}, None)
            with self.assertRaisesRegex(library.LibraryError, "rate-limited"):
                library.fetch(library.CATALOG_URL, 8)
            build.return_value.open.assert_called_once()
        with self.assertRaisesRegex(library.LibraryError, "outside"):
            library.fetch("https://somewhere.invalid/redirect", 8)


if __name__ == "__main__":
    unittest.main()
