import contextlib
import hashlib
import io
import http.client
import json
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import tempfile
import threading
from types import SimpleNamespace
import unittest

from scripts import phone, review


class PhoneTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / "Local game"
        records = self.root / "game-forge"
        records.mkdir(parents=True)
        (records / "brief.md").write_text("Deliver a jug of water.", encoding="utf8")
        self.artifact = self.root / "scene.txt"
        self.artifact.write_text("Scene 1\n<script>text only</script>", encoding="utf8")
        with review.queue_at(self.root) as queue:
            self.item = review.add(queue, self.root, SimpleNamespace(
                artifact="scene.txt", title="Scene", prompt="Is the goal visible?"))

    def start(self, **kwargs):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", 0))
            except PermissionError as exc:
                self.skipTest(f"Temporary loopback listener unavailable: {exc}")
        self.server, self.token = phone.serve_project(self.root, **kwargs)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self, path, body=None, auth=True, extra=None, context=None):
        cls = http.client.HTTPSConnection if context else http.client.HTTPConnection
        options = {"timeout": 3}
        if context:
            options["context"] = context
        conn = cls("127.0.0.1", self.server.server_port, **options)
        headers = {"Content-Type": "application/json"}
        if auth:
            headers["Authorization"] = "Bearer " + self.token
        headers.update(extra or {})
        try:
            conn.request("GET" if body is None else "POST", path, body=body, headers=headers)
            response = conn.getresponse()
            data = response.read()
            return response.status, dict(response.headers), (data if path == "/" else json.loads(data))
        finally:
            conn.close()

    def test_phone_round_trip_reuses_packet_and_changes_stage_view(self):
        self.start()
        path = "/api/packet/" + self.item
        status, headers, pair = self.call("/", auth=False)
        self.assertEqual(status, 200)
        self.assertNotIn(self.token.encode(), pair)
        self.assertNotIn(self.artifact.read_bytes(), pair)
        self.assertEqual(headers["Referrer-Policy"], "no-referrer")
        state = self.call("/api/status")[2]
        self.assertEqual(state["stages"]["brief"], "ready")
        self.assertEqual(state["items"][0]["id"], self.item)
        evidence = self.root / "brief-check.json"
        evidence.write_text(json.dumps({"result": "inconclusive", "summary": "Need one design decision."}))
        with contextlib.redirect_stdout(io.StringIO()):
            rc = phone.pipeline.main(["--project", str(self.root), "record", "brief", "--evidence", evidence.name])
        self.assertEqual(rc, 0)
        self.assertEqual(self.call("/api/status")[2]["stages"]["brief"], "inconclusive")
        status, _, packet = self.call(path, b"{}")
        self.assertEqual(status, 200)
        self.assertEqual(packet["text"], self.artifact.read_bytes().decode("utf8"))
        manifest = packet["manifest"]
        self.assertEqual(manifest, self.call(path, b"{}")[2]["manifest"])
        self.assertEqual(manifest["artifact_sha256"], hashlib.sha256(self.artifact.read_bytes()).hexdigest())
        action = json.dumps(dict(manifest, decision="request_changes", note="Move the sign closer."))
        self.assertEqual(self.call("/api/decision", action)[0], 200)
        self.assertEqual(self.call("/api/decision", action)[0], 409)
        with review.queue_at(self.root) as queue:
            item = queue.execute("SELECT decision,note FROM reviews").fetchone()
        self.assertEqual(tuple(item), ("request_changes", "Move the sign closer."))
        self.assertEqual(self.call("/api/status")[2]["items"][0]["decision"], "request_changes")

    def test_stale_packet_and_changed_artifact_fail(self):
        self.start()
        path = "/api/packet/" + self.item
        old = self.call(path, b"{}")[2]["manifest"]
        with review.queue_at(self.root) as queue:
            review.export_packet(queue, self.root, SimpleNamespace(item_id=self.item, output=self.root / "later.html"))
        old_decision = json.dumps(dict(old, decision="approve", note=""))
        self.assertEqual(self.call("/api/decision", old_decision)[0], 409)
        latest = self.call(path, b"{}")[2]["manifest"]
        self.assertEqual(latest["revision"], 2)
        self.artifact.write_text("A different scene", encoding="utf8")
        self.assertEqual(self.call(path, b"{}")[0], 409)
        self.assertEqual(self.call("/api/decision", json.dumps(dict(latest, decision="approve", note="")))[0], 409)

    def test_authentication_scope_and_length(self):
        self.start()
        self.assertGreaterEqual(len(self.token), 42)
        for path, body in [("/api/status", None), ("/api/decision", "{}"), ("/api/packet/" + self.item, "{}")]:
            with self.subTest(path=path):
                self.assertEqual(self.call(path, body, auth=False)[0], 401)
                self.assertEqual(self.call(path, body, extra={"Authorization": "Bearer wrong"})[0], 401)
        self.assertEqual(self.call("/api/status", extra={"Host": "wrong.test"})[0], 403)
        self.assertEqual(self.call("/api/status", extra={"Origin": "https://unrelated.test"})[0], 403)
        self.assertEqual(self.call("/api/decision", b"x" * (review.RESPONSE_LIMIT + 1))[0], 413)
        self.assertEqual(self.call("/api/decision", b"{}", extra={"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.call("/api/control", b"{}")[0], 404)
        with review.queue_at(self.root) as queue:
            self.assertEqual(queue.execute("SELECT revision FROM reviews").fetchone()[0], 0)

    def test_default_ports_match_canonical_browser_authority(self):
        self.assertEqual(phone.address_authority("192.168.1.20", 443, True), "192.168.1.20")
        self.assertEqual(phone.address_authority("127.0.0.1", 80, False), "127.0.0.1")
        self.assertEqual(phone.address_authority("127.0.0.1", 443, False), "127.0.0.1:443")
        self.assertEqual(phone.address_authority("127.0.0.1", 8443, True), "127.0.0.1:8443")

    def test_lan_requires_tls_and_explicit_address(self):
        for host in ("192.168.1.18", "0.0.0.0", "8.8.8.8"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                phone.serve_project(self.root, host=host)

    @unittest.skipUnless(shutil.which("openssl"), "TLS test uses optional OpenSSL command")
    def test_verified_tls_loopback(self):
        folder = Path(self.temp.name)
        cert, key = folder / "sample.crt", folder / "sample.key"
        config = folder / "openssl.cnf"
        config.write_text("[req]\ndistinguished_name=dn\nprompt=no\nx509_extensions=ext\n"
                          "[dn]\nCN=127.0.0.1\n[ext]\nsubjectAltName=IP:127.0.0.1\n"
                          "basicConstraints=critical,CA:TRUE\n", encoding="ascii")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                        "-config", str(config), "-keyout", str(key), "-out", str(cert)],
                       check=True, capture_output=True, timeout=15)
        self.start(cert=cert, key=key)
        context = ssl.create_default_context(cafile=str(cert))
        self.assertEqual(self.call("/api/status", context=context)[0], 200)
        self.assertEqual(self.call("/api/status", auth=False, context=context)[0], 401)
