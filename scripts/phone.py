#!/usr/bin/env python3
"""Pair a browser with a foreground Forge project review session."""
import argparse
import base64
from contextlib import closing
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
from pathlib import Path
import re
import secrets
import sqlite3
import ssl
import sys
import tempfile
import threading
from types import SimpleNamespace

if __package__:
    from . import pipeline, review
else:
    import pipeline
    import review


SCRIPT = """
const byId = id => document.getElementById(id);
let key = '', packet;
const say = text => { byId('message').textContent = text; };
async function api(path, body) {
  const options = {headers: {Authorization: 'Bearer ' + key}, cache: 'no-store'};
  if (body !== undefined) {
    options.method = 'POST';
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'Request failed.');
  return result;
}
function list(id, values, render) {
  const items = values.map(value => {
    const li = document.createElement('li');
    li.append(render(value));
    return li;
  });
  byId(id).replaceChildren(...items);
}
async function refresh() {
  const state = await api('/api/status');
  byId('project').textContent = state.project;
  list('stages', Object.entries(state.stages), ([name, status]) => name + ' · ' + status);
  list('queue', state.items, item => {
    if (item.decision) return item.title + ' · ' + item.decision.replace('_', ' ');
    const button = document.createElement('button');
    button.textContent = 'Review ' + item.title;
    button.onclick = () => openItem(item.id).catch(error => say(error.message));
    return button;
  });
  byId('work').hidden = false;
  byId('pairing').hidden = true;
}
async function openItem(id) {
  const selected = await api('/api/packet/' + id, {});
  packet = selected.manifest;
  byId('title').textContent = selected.title;
  byId('prompt').textContent = selected.prompt;
  let preview;
  if (selected.mime === 'text/plain') {
    preview = document.createElement('pre');
    preview.textContent = selected.text;
  } else {
    preview = document.createElement(selected.mime.startsWith('image/') ? 'img' : 'video');
    preview.alt = selected.title;
    preview.controls = true;
    preview.playsInline = true;
    preview.src = 'data:' + selected.mime + ';base64,' + selected.data;
  }
  byId('preview').replaceChildren(preview);
  byId('note').value = '';
  byId('decision').hidden = false;
  say('Packet version ' + packet.revision);
}
byId('pairing').onsubmit = async event => {
  event.preventDefault();
  key = byId('key').value.trim();
  byId('key').value = '';
  try { await refresh(); say('Paired'); }
  catch (error) { key = ''; say(error.message); }
};
byId('refresh').onclick = () => refresh().then(() => say('Updated')).catch(error => say(error.message));
byId('decision').onsubmit = async event => {
  event.preventDefault();
  const decision = event.submitter.value, note = byId('note').value.trim();
  if (decision === 'request_changes' && !note) return say('Describe what needs to change.');
  try {
    const receipt = await api('/api/decision', {...packet, decision, note});
    byId('decision').hidden = true;
    byId('preview').replaceChildren();
    await refresh();
    say(receipt.message);
  } catch (error) { say(error.message); }
};
"""
PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Forge project review</title>
<style>:root{font:17px/1.5 system-ui;color-scheme:light dark}body{max-width:42rem;margin:auto;padding:1rem}
button,input,textarea{font:inherit;padding:.55rem}textarea{width:90%}img,video{max-width:100%;max-height:65vh}
pre{white-space:pre-wrap;overflow-wrap:anywhere}li{margin:.3rem 0}</style>
<h1 id="project">Forge project review</h1><form id="pairing"><label>Pairing key <input id="key" type="password"
autocomplete="off" required></label> <button>Pair</button></form>
<p id="message" role="status"></p><main id="work" hidden><button type="button" id="refresh">Refresh status</button>
<h2>Build stages</h2><ul id="stages"></ul><h2>Reviews</h2><ul id="queue"></ul>
<form id="decision" hidden><h2 id="title"></h2><p id="prompt"></p><div id="preview"></div>
<p><label>Review note<br><textarea id="note" maxlength="4000" rows="3"></textarea></label></p>
<button value="approve">Approve</button> <button value="request_changes">Request changes</button></form></main>
<script>""" + SCRIPT + "</script></html>"
SCRIPT_HASH = base64.b64encode(hashlib.sha256(SCRIPT.encode()).digest()).decode("ascii")


def project_status(root):
    _, records, _ = pipeline.load_project(root)
    db = pipeline.load_events(records)
    if db is None:
        events = []
    else:
        with closing(db):
            events = pipeline.all_events(db)
    stages, _ = pipeline.current_view(root, events)
    with review.queue_at(root) as queue:
        items = [dict(row) for row in queue.execute(
            "SELECT id, title, decision FROM reviews ORDER BY created_at DESC, rowid DESC")]
    return {"project": root.name, "stages": {k: v["status"] for k, v in stages.items()}, "items": items}


def open_packet(root, item_id):
    with review.queue_at(root) as queue:
        def lookup():
            return queue.execute("SELECT * FROM reviews WHERE id=?", (item_id,)).fetchone()
        item = lookup()
        if item is None or item["decision"]:
            raise ValueError("Choose a pending review from the current project.")
        if not item["revision"]:
            with tempfile.TemporaryDirectory() as folder:
                review.export_packet(queue, root, SimpleNamespace(item_id=item_id, output=Path(folder) / "packet.html"))
            item = lookup()
        data, mime, _ = review.read_artifact(root, item["artifact"])
        if review.digest(data) != item["artifact_sha256"]:
            raise ValueError("The artifact changed. Export a new packet from the desktop and refresh.")
        manifest = {"format": review.RESPONSE_FORMAT, "project_id": queue.execute("SELECT id FROM project").fetchone()[0],
                    "item_id": item_id, "revision": item["revision"], "artifact_sha256": item["artifact_sha256"],
                    "packet_sha256": item["packet_sha256"]}
        payload = {"title": item["title"], "prompt": item["prompt"], "manifest": manifest, "mime": mime}
        if mime == "text/plain":
            payload["text"] = data.decode("utf-8-sig")
        else:
            payload["data"] = base64.b64encode(data).decode("ascii")
        return payload


def record_decision(root, body):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "decision.json"
        path.write_bytes(body)
        with review.queue_at(root) as queue:
            return {"message": review.import_response(queue, root, SimpleNamespace(response=path))}


class ReviewHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass  # Pairing and request contents stay out of access logs.

    def setup(self):
        self.request.settimeout(8)
        if self.server.tls_context:
            self.request = self.server.tls_context.wrap_socket(self.request, server_side=True)
        super().setup()

    def finish(self):
        try:
            super().finish()
        finally:
            if self.server.tls_context:
                self.request.close()

    def reply(self, status, value, page=False):
        body = (value if page else json.dumps(value)).encode("utf8")
        self.send_response(status)
        self.send_header("Content-Type", ("text/html" if page else "application/json") + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; connect-src 'self'; img-src data:; "
                         "media-src data:; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'; "
                         f"form-action 'none'; script-src 'sha256-{SCRIPT_HASH}'")
        self.end_headers()
        self.wfile.write(body)

    def allowed(self, require_key=True):
        hosts = self.headers.get_all("Host", [])
        if len(hosts) != 1 or hosts[0] not in self.server.accepted_hosts:
            self.reply(403, {"error": "Use the address printed on the desktop."})
            return False
        origin = self.headers.get_all("Origin")
        if origin and origin != [self.server.origin]:
            self.reply(403, {"error": "Origin refused."})
            return False
        if require_key:
            headers = self.headers.get_all("Authorization", [])
            if len(headers) != 1 or not secrets.compare_digest(headers[0].encode(), self.server.auth):
                self.reply(401, {"error": "Enter the pairing key from this desktop session."})
                return False
        return True

    def do_GET(self):
        if not self.allowed(require_key=self.path != "/"):
            return
        if self.path == "/":
            self.reply(200, PAGE, page=True)
        elif self.path == "/api/status":
            self.run_action(lambda: project_status(self.server.root))
        else:
            self.reply(404, {"error": "Unknown path."})

    def do_POST(self):
        if not self.allowed():
            return
        sizes = self.headers.get_all("Content-Length", [])
        if (len(sizes) != 1 or not re.fullmatch(r"[0-9]{1,6}", sizes[0])
                or int(sizes[0]) > review.RESPONSE_LIMIT or self.headers.get_all("Transfer-Encoding")):
            self.reply(413, {"error": "Supply one bounded review response."})
            return
        if self.headers.get_content_type() != "application/json":
            self.reply(415, {"error": "Use application/json."})
            return
        body = self.rfile.read(int(sizes[0]))
        if len(body) != int(sizes[0]):
            self.reply(400, {"error": "Incomplete review response."})
            return
        match = re.fullmatch(r"/api/packet/([0-9a-f]{32})", self.path)
        if match and body.strip() == b"{}":
            self.run_action(lambda: open_packet(self.server.root, match[1]))
        elif self.path == "/api/decision":
            self.run_action(lambda: record_decision(self.server.root, body))
        else:
            self.reply(404, {"error": "Unknown review operation."})

    def run_action(self, action):
        try:
            with self.server.operation_lock:
                result = action()
        except ValueError as exc:
            self.reply(409, {"error": str(exc)})
        except (OSError, sqlite3.Error, RuntimeError, pipeline.StudioError):
            self.reply(409, {"error": "Project data is unavailable. Check the desktop and refresh."})
        else:
            self.reply(200, result)


def address_authority(ip, port, tls):
    return str(ip) if port == (443 if tls else 80) else f"{ip}:{port}"


def serve_project(project, host="127.0.0.1", port=0, cert=None, key=None):
    root, _, _ = pipeline.load_project(project)
    ip = ipaddress.IPv4Address(host)
    if ip.is_unspecified or ip.is_multicast or (not ip.is_loopback and not ip.is_private):
        raise ValueError("Bind to a concrete loopback or private LAN IPv4 address.")
    if bool(cert) != bool(key) or (not ip.is_loopback and not cert):
        raise ValueError("LAN access requires both --cert and --key for a phone-trusted certificate.")
    context = None
    if cert:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(cert, key)
    server = ThreadingHTTPServer((str(ip), port), ReviewHandler)
    try:
        server.tls_context = context
        server.root = root
        server.authority = address_authority(ip, server.server_port, bool(context))
        server.accepted_hosts = {server.authority, f"{ip}:{server.server_port}"}
        server.origin = ("https://" if context else "http://") + server.authority
        server.operation_lock = threading.Lock()
        token = secrets.token_urlsafe(32)
        server.auth = ("Bearer " + token).encode()
        return server, token
    except BaseException:
        server.server_close()
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--host", default="127.0.0.1", help="Concrete local IPv4 address")
    parser.add_argument("--port", default=0, type=int, help="0 selects an available port")
    parser.add_argument("--cert", type=Path)
    parser.add_argument("--key", type=Path)
    args = parser.parse_args()
    try:
        server, token = serve_project(args.project, args.host, args.port, args.cert, args.key)
        with server:
            print(f"Open {server.origin}/\nPairing key: {token}\nPress Ctrl+C to stop.", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError, OverflowError, pipeline.StudioError) as exc:
        print(f"Phone review: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
