"""Offline review CLI and packet tests."""

import base64
import hashlib
from html.parser import HTMLParser
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "review.py"
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jVZkAAAAASUVORK5CYII="
)


class ReviewHTML(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.tags = []
        self.script = ""
        self.in_script = False
        self.feed(source)

    def handle_starttag(self, tag, attributes):
        self.tags.append((tag, dict(attributes)))
        self.in_script = tag == "script"

    def handle_data(self, data):
        if self.in_script:
            self.script += data

    def handle_endtag(self, _tag):
        self.in_script = False

    @property
    def manifest(self):
        return json.loads(self.attribute("div", "data-json"))

    def attribute(self, tag_name, attribute_name):
        return next(attributes[attribute_name] for tag, attributes in self.tags
                    if tag == tag_name and attribute_name in attributes)


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.workspace = Path(temporary.name)
        self.root = self.workspace / "First project"
        self.root.mkdir()
        self.artifact = self.root / "build notes.md"
        self.artifact.write_text("First build ready for feedback.", encoding="utf-8")
        self.response = self.workspace / "response.json"

    def command(self, *args, project=None, error=None):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--project", str(project or self.root), *map(str, args)],
            capture_output=True, text=True, check=False,
        )
        if error:
            self.assertEqual(1, result.returncode, result.stderr)
            self.assertIn(error, result.stderr)
        else:
            self.assertEqual(0, result.returncode, result.stderr)
        return result.stdout.strip()

    def export(self, item=None, filename="packet.html"):
        item = item or self.command("add", self.artifact.name)
        packet = self.workspace / filename
        self.command("export", item, packet)
        return item, ReviewHTML(packet.read_text(encoding="utf-8"))

    def write_response(self, packet, **overrides):
        self.response.write_text(json.dumps({
            **packet.manifest, "decision": "approve", "note": "", **overrides,
        }), encoding="utf-8")

    def test_approval_stores_note_and_rejects_duplicate_or_conflicting_response(self):
        item, packet = self.export()
        self.assertEqual(1, packet.manifest["revision"])
        self.assertEqual(hashlib.sha256(self.artifact.read_bytes()).hexdigest(),
                         packet.manifest["artifact_sha256"])
        self.write_response(packet, note="  Clear and ready 🌟  ")
        self.assertIn(item, self.command("import", self.response))
        stored = json.loads(self.command("list"))[0]
        self.assertEqual("approve", stored["status"])
        self.assertEqual("Clear and ready 🌟", stored["note"])
        self.assertTrue(stored["decided_at"])
        self.write_response(packet, note="Clear and ready 🌟")
        self.command("import", self.response, error="Duplicate response")
        self.write_response(packet, decision="request_changes", note="Switch to wider jump pads.")
        self.command("import", self.response, error="already has a different decision")
        self.command("export", item, self.workspace / "latest.html", error="already has a decision")

    def test_requires_changes_note_then_records_decision(self):
        _, packet = self.export()
        self.write_response(packet, decision="request_changes", note="  ")
        self.command("import", self.response, error="Describe what needs to change")
        self.assertEqual("pending", json.loads(self.command("list"))[0]["status"])
        self.write_response(packet, decision="request_changes", note="Increase the text size.")
        self.command("import", self.response)
        self.assertEqual("request_changes", json.loads(self.command("list"))[0]["status"])

    def test_changed_artifact_and_superseded_packet_cannot_receive_approval(self):
        item, packet = self.export()
        self.artifact.write_text("Second build, updated after export.", encoding="utf-8")
        self.write_response(packet)
        self.command("import", self.response, error="Artifact changed")
        _, new_packet = self.export(item, "second.html")
        self.command("import", self.response, error="stale")
        self.write_response(new_packet)
        self.command("import", self.response)
        self.assertEqual(2, json.loads(self.command("list"))[0]["revision"])

    def test_rejects_malformed_foreign_and_mismatched_responses(self):
        item, packet = self.export()
        foreign = self.workspace / "Second project"
        foreign.mkdir()
        self.write_response(packet)
        self.command("import", self.response, project=foreign, error="different project")
        self.write_response(packet, item_id="a" * 32)
        self.command("import", self.response, error="unknown review item")
        self.write_response(packet, packet_sha256="f" * 64)
        self.command("import", self.response, error="digests do not match")
        self.write_response(packet, artifact_sha256="f" * 64)
        self.command("import", self.response, error="digests do not match")
        self.write_response(packet, revision=True)
        self.command("import", self.response, error="Invalid packet version")
        self.response.write_text('{"revision": 1, "revision": 2}', encoding="utf-8")
        self.command("import", self.response, error="duplicate fields")
        self.response.write_bytes(b" " * (32 * 1024 + 1))
        self.command("import", self.response, error="size limit")
        self.assertEqual(item, json.loads(self.command("list"))[0]["id"])
        self.assertEqual("pending", json.loads(self.command("list"))[0]["status"])

    def test_failed_export_does_not_supersede_active_packet(self):
        item, packet = self.export()
        self.command("export", item, self.workspace / "packet.html", error="File exists")
        self.write_response(packet)
        self.command("import", self.response)

    def test_refuses_unsafe_and_unsupported_artifacts(self):
        outside = self.workspace / "secret.txt"
        outside.write_text("local file", encoding="utf-8")
        self.command("add", str(outside), error="project-relative")
        self.command("add", "../secret.txt", error="project-relative")
        self.command("add", ".forge/hidden.txt", error="project-relative")
        self.command("add", "index.html", error="Supported artifacts")
        binary = self.root / "wrong.png"
        binary.write_text("this is not an image", encoding="utf-8")
        self.command("add", binary.name, error="do not match")
        self.artifact.write_bytes(b"x" * (128 * 1024 + 1))
        self.command("add", self.artifact.name, error="size limit")

    @unittest.skipIf(sys.platform == "win32", "Symlink creation can require Windows Developer Mode")
    def test_refuses_links_outside_the_project(self):
        outside = self.workspace / "secret.txt"
        outside.write_text("local file", encoding="utf-8")
        (self.root / "shortcut.txt").symlink_to(outside)
        (self.root / "shortcut-dir").symlink_to(self.workspace, target_is_directory=True)
        self.command("add", "shortcut.txt", error="without symbolic links")
        self.command("add", "shortcut-dir/secret.txt", error="without symbolic links")
        os.link(outside, self.root / "hardlink.txt")
        self.command("add", "hardlink.txt", error="single filesystem link")

    def test_note_artifact_and_metadata_render_as_text_with_no_external_resources(self):
        self.artifact.write_text('<script src="file:///outside.js"></script>', encoding="utf-8")
        item = self.command("add", self.artifact.name, "--title", "<iframe>Title</iframe>",
                            "--prompt", "<img>Look at the layout.")
        _, parsed = self.export(item)
        source = (self.workspace / "packet.html").read_text(encoding="utf-8")
        script_hash = base64.b64encode(hashlib.sha256(parsed.script.encode("utf-8")).digest()).decode("ascii")
        policy = next(attributes["content"] for tag, attributes in parsed.tags
                      if tag == "meta" and attributes.get("http-equiv") == "Content-Security-Policy")
        self.assertIn(f"'sha256-{script_hash}'", policy)
        self.assertIn("default-src 'none'", policy)
        self.assertIn("&lt;script src=", source)
        self.assertIn("&lt;iframe&gt;Title", source)
        self.assertIn("&lt;img&gt;Look", source)
        self.assertNotIn(str(self.root), source)
        self.assertFalse(any("src" in attributes for _, attributes in parsed.tags))

    @unittest.skipUnless(shutil.which("node"), "Optional JavaScript runtime is unavailable")
    def test_browser_generated_response_imports(self):
        item, packet = self.export()
        javascript = """
const fs = require("node:fs");
const vm = require("node:vm");
const {script, manifest} = JSON.parse(fs.readFileSync(0, "utf8"));
const elements = {};
for (const id of ["manifest", "review", "status", "response-text", "actions", "download", "select"]) {
  elements[id] = {addEventListener(event, callback) { this[event] = callback; }};
}
elements.manifest.dataset = {json: JSON.stringify(manifest)};
elements.review.elements = {
  decision: {value: "request_changes"},
  note: {value: "  Make the start marker larger. ", focus() {}},
};
class Blob {
  constructor(parts) { this.text = parts.join(""); }
}
let downloaded;
const URL = {
  createObjectURL(blob) { downloaded = blob.text; return "blob:local"; },
  revokeObjectURL() {},
};
vm.runInNewContext(script, {document: {getElementById: id => elements[id]}, Blob, URL});
elements.review.submit({preventDefault() {}});
if (elements.actions.hidden || elements.download.href !== "blob:local") process.exit(1);
process.stdout.write(downloaded);
"""
        result = subprocess.run(
            ["node", "-e", javascript], input=json.dumps({"script": packet.script, "manifest": packet.manifest}),
            capture_output=True, text=True, check=True,
        )
        self.response.write_text(result.stdout, encoding="utf-8")
        self.assertIn(item, self.command("import", self.response))
        record = json.loads(self.command("list"))[0]
        self.assertEqual("request_changes", record["status"])
        self.assertEqual("Make the start marker larger.", record["note"])

    def test_thumbnail_stays_in_packet_and_uses_fixed_mime_type(self):
        photo = self.root / "thumbnail.png"
        photo.write_bytes(PNG)
        item = self.command("add", photo.name)
        _, packet = self.export(item)
        self.assertEqual("data:image/png;base64," + base64.b64encode(PNG).decode("ascii"),
                         packet.attribute("img", "src"))


if __name__ == "__main__":
    unittest.main()
