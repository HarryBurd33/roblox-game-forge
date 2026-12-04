#!/usr/bin/env python3
"""Queue and exchange artifact reviews using files, without a server."""

import argparse
import base64
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import hashlib
import html
import json
import os
from pathlib import Path, PurePosixPath
import re
import sqlite3
import stat
from string import Template
import uuid


MIB = 1024 * 1024
ARTIFACT_TYPES = {
    ".png": ("image/png", 4 * MIB),
    ".jpg": ("image/jpeg", 4 * MIB),
    ".jpeg": ("image/jpeg", 4 * MIB),
    ".webp": ("image/webp", 4 * MIB),
    ".mp4": ("video/mp4", 12 * MIB),
    ".webm": ("video/webm", 12 * MIB),
    ".md": ("text/plain", 128 * 1024),
    ".txt": ("text/plain", 128 * 1024),
}
RESPONSE_FORMAT = "roblox-forge-review-response-v1"
RESPONSE_LIMIT = 32 * 1024
NOTE_LIMIT = 4000
RESPONSE_FIELDS = {
    "format", "project_id", "item_id", "revision", "artifact_sha256",
    "packet_sha256", "decision", "note",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS project (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reviews (
    id TEXT PRIMARY KEY,
    artifact TEXT NOT NULL,
    title TEXT NOT NULL,
    prompt TEXT NOT NULL,
    created_at TEXT NOT NULL,
    artifact_sha256 TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 0,
    packet_sha256 TEXT,
    issued_at TEXT,
    decision TEXT,
    note TEXT,
    decided_at TEXT
);
"""

BROWSER_SCRIPT = """
const manifest = JSON.parse(document.getElementById("manifest").dataset.json);
const form = document.getElementById("review");
const status = document.getElementById("status");
const responseText = document.getElementById("response-text");
const actions = document.getElementById("actions");
const download = document.getElementById("download");
let responseUrl;

form.addEventListener("input", () => {
  actions.hidden = true;
  if (responseUrl) {
    URL.revokeObjectURL(responseUrl);
    responseUrl = undefined;
  }
  status.textContent = "";
});

form.addEventListener("submit", event => {
  event.preventDefault();
  const decision = form.elements.decision.value;
  const note = form.elements.note.value.trim();
  if (decision === "request_changes" && !note) {
    status.textContent = "Describe what needs to change.";
    form.elements.note.focus();
    return;
  }
  if (responseUrl) URL.revokeObjectURL(responseUrl);
  responseText.value = JSON.stringify({...manifest, decision, note}, null, 2) + "\\n";
  responseUrl = URL.createObjectURL(new Blob([responseText.value], {type: "application/json"}));
  download.href = responseUrl;
  actions.hidden = false;
  status.textContent = "Your response is ready to save.";
});

document.getElementById("select").addEventListener("click", () => {
  responseText.focus();
  responseText.select();
  responseText.setSelectionRange(0, responseText.value.length);
  status.textContent = "Copy the selected text and save it as a plain .json file.";
});
"""

PACKET = Template("""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy"
 content="default-src 'none'; img-src data:; media-src data:; style-src 'unsafe-inline'; script-src 'sha256-$script_hash'; base-uri 'none'; object-src 'none'; form-action 'none'">
<title>$title · Roblox Forge Studio</title>
<style>
:root { color-scheme: light dark; font: 100%/1.55 system-ui,sans-serif; }
body { margin: 0; }
main { max-width: 48rem; margin: 0 auto; padding: clamp(1rem, 5vw, 3rem); }
header { border-bottom: 1px solid GrayText; padding-bottom: .8rem; }
header p { margin: 0; font-size: .9rem; }
h1 { margin: .4rem 0; line-height: 1.15; overflow-wrap: anywhere; }
h2 { font-size: 1.2rem; }
.prompt, pre { white-space: pre-wrap; overflow-wrap: anywhere; }
pre { border: 1px solid GrayText; border-radius: .5rem; padding: 1rem; }
img, video { display: block; width: auto; max-width: 100%; max-height: 70vh; }
form { margin-top: 1.8rem; }
fieldset { border-radius: .5rem; border: 1px solid GrayText; }
fieldset label { display: block; padding: .4rem 0; min-height: 1.75rem; }
textarea { display: block; box-sizing: border-box; width: 100%; font: inherit; padding: .55rem; }
button, .button { display: inline-block; font: inherit; cursor: pointer; border-radius: .35rem;
  margin: .65rem .45rem .65rem 0; padding: .55rem .8rem; }
.button { background: LinkText; color: Canvas; text-decoration: underline; }
small { overflow-wrap: anywhere; }
</style>
</head>
<body><main>
<header><p>Roblox Forge Studio · Artifact review</p><h1>$title</h1>
<small>$filename · Packet version $revision</small></header>
$prompt_html
<section aria-label="Artifact preview">$preview</section>
<form id="review">
<h2>Review decision</h2>
<fieldset><legend>Choose one</legend>
<label><input type="radio" name="decision" value="approve" required> Approve</label>
<label><input type="radio" name="decision" value="request_changes" required> Request changes</label>
</fieldset>
<p><label for="note">Review note (required for changes)</label></p>
<textarea id="note" name="note" rows="4" maxlength="$note_limit"></textarea>
<button type="submit">Prepare response</button>
</form>
<p id="status" role="status"></p>
<section id="actions" aria-label="Save response" hidden>
<p>Return the response JSON to the person who sent this packet.</p>
<a class="button" id="download" download="$response_filename">Download response JSON</a>
<button type="button" id="select">Select JSON to copy</button>
<label for="response-text">Response JSON</label>
<textarea id="response-text" rows="5" readonly></textarea>
</section>
<details>
<summary>Respond without JavaScript</summary>
<p>Copy this template to a text editor. Set <code>decision</code> to <code>approve</code>
or <code>request_changes</code> and fill in <code>note</code> if needed.
Return the .json file or its complete text.</p>
<pre>$response_template</pre>
</details>
<div id="manifest" hidden data-json="$manifest"></div>
</main><script>$script</script></body>
</html>
""")


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")


def relative_artifact(value):
    relative = PurePosixPath(value)
    # Reject Windows drives, alternate data streams, UNC paths, and ambiguous
    # spellings even when the current host would treat them as ordinary names.
    if ("\\" in value or ":" in value or relative.is_absolute() or not relative.parts
            or relative.as_posix() != value or any(part.startswith(".") for part in relative.parts)):
        raise ValueError("Use a project-relative artifact path with / and no hidden or parent segments.")
    return relative


def read_limited(path, limit, *, single_link=False):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError("Input must be a regular file.")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    flags |= getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        opened = os.fstat(stream.fileno())
        if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(before, opened):
            raise ValueError("Input changed while opening. Retry with a stable file.")
        if single_link and opened.st_nlink != 1:
            raise ValueError("Artifacts must have a single filesystem link.")
        if opened.st_size > limit:
            raise ValueError(f"Input exceeds the {limit:,}-byte size limit.")
        data = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    if len(data) > limit:
        raise ValueError(f"Input exceeds the {limit:,}-byte size limit.")
    if (after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (
            opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns):
        raise ValueError("Input changed while reading. Retry with a stable file.")
    return data


def read_artifact(root, value):
    relative = relative_artifact(value)
    artifact_type = ARTIFACT_TYPES.get(relative.suffix.lower())
    if artifact_type is None:
        raise ValueError("Supported artifacts are PNG, JPEG, WebP, MP4, WebM, Markdown, and text.")
    path = root.joinpath(*relative.parts)
    # An artifact cannot resolve through a symlink, junction, or another alias.
    if path.resolve(strict=True) != path:
        raise ValueError("Artifacts must be inside the project without symbolic links or aliases.")
    mime, limit = artifact_type
    data = read_limited(path, limit, single_link=True)
    if mime == "text/plain":
        data.decode("utf-8-sig")
        if b"\0" in data:
            raise ValueError("Notes must be plain UTF-8 text.")
    else:
        matches = {
            "image/png": data.startswith(b"\x89PNG\r\n\x1a\n"),
            "image/jpeg": data.startswith(b"\xff\xd8\xff"),
            "image/webp": data[:4] == b"RIFF" and data[8:12] == b"WEBP",
            "video/mp4": data[4:8] == b"ftyp",
            "video/webm": data.startswith(b"\x1a\x45\xdf\xa3"),
        }
        if not matches[mime]:
            raise ValueError("Artifact contents do not match the file extension.")
    return data, mime, relative.name


@contextmanager
def queue_at(root):
    folder = root / ".forge" / "review"
    database = folder / "queue.sqlite3"
    if database.resolve() != database:
        raise ValueError("The review queue must be stored inside the project without aliases.")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(database)) as queue:
        queue.row_factory = sqlite3.Row
        queue.executescript(SCHEMA)
        with queue:
            queue.execute("INSERT OR IGNORE INTO project VALUES (1, ?)", (uuid.uuid4().hex,))
        yield queue


def add(queue, root, args):
    data, _, filename = read_artifact(root, args.artifact)
    title = filename if args.title is None else args.title.strip()
    prompt = args.prompt.strip()
    if not title or len(title) > 160 or len(prompt) > 2000:
        raise ValueError("A title must have 1–160 characters and a review prompt at most 2,000.")
    item_id = uuid.uuid4().hex
    with queue:
        queue.execute(
            "INSERT INTO reviews (id, artifact, title, prompt, created_at, artifact_sha256)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (item_id, args.artifact, title, prompt, timestamp(), digest(data)),
        )
    return item_id


def preview_html(data, mime):
    if mime == "text/plain":
        return f"<pre>{html.escape(data.decode('utf-8-sig'))}</pre>"
    source = f'data:{mime};base64,{base64.b64encode(data).decode("ascii")}'
    if mime.startswith("image/"):
        return f'<img src="{source}" alt="Review artifact">'
    return f'<video controls playsinline preload="metadata" src="{source}">Video preview unavailable.</video>'


def render_packet(item, manifest, data, mime, filename):
    prompt = item["prompt"]
    return PACKET.substitute(
        script_hash=base64.b64encode(hashlib.sha256(BROWSER_SCRIPT.encode("utf-8")).digest()).decode("ascii"),
        title=html.escape(item["title"]),
        filename=html.escape(filename),
        revision=manifest["revision"],
        prompt_html=f'<p class="prompt">{html.escape(prompt)}</p>' if prompt else "",
        preview=preview_html(data, mime),
        note_limit=NOTE_LIMIT,
        response_filename=f"review-{manifest['item_id'][:8]}-v{manifest['revision']}.json",
        manifest=html.escape(canonical_json(manifest).decode("ascii"), quote=True),
        response_template=html.escape(json.dumps({**manifest, "decision": "", "note": ""}, indent=2)),
        script=BROWSER_SCRIPT,
    )


def export_packet(queue, root, args):
    output = args.output
    if output.suffix.lower() != ".html":
        raise ValueError("The output file must have an .html extension.")
    created = False
    try:
        with queue:
            queue.execute("BEGIN IMMEDIATE")
            item = queue.execute("SELECT * FROM reviews WHERE id = ?", (args.item_id,)).fetchone()
            if item is None:
                raise ValueError("Review item was not found.")
            if item["decision"]:
                raise ValueError("This review already has a decision. Queue a new item for another review.")
            data, mime, filename = read_artifact(root, item["artifact"])
            manifest = {
                "format": RESPONSE_FORMAT,
                "project_id": queue.execute("SELECT id FROM project").fetchone()["id"],
                "item_id": item["id"],
                "revision": item["revision"] + 1,
                "artifact_sha256": digest(data),
            }
            manifest["packet_sha256"] = digest(canonical_json({
                **manifest, "title": item["title"], "prompt": item["prompt"],
                "filename": filename, "export_id": uuid.uuid4().hex,
            }))
            content = render_packet(item, manifest, data, mime, filename)
            queue.execute(
                "UPDATE reviews SET revision = ?, artifact_sha256 = ?, packet_sha256 = ?,"
                " issued_at = ? WHERE id = ?",
                (manifest["revision"], manifest["artifact_sha256"], manifest["packet_sha256"],
                 timestamp(), item["id"]),
            )
            with output.open("x", encoding="utf-8", newline="\n") as stream:
                created = True
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
    except (OSError, ValueError, sqlite3.Error):
        if created:
            output.unlink(missing_ok=True)
        raise
    return str(output)


def distinct_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Response JSON has duplicate fields.")
        result[key] = value
    return result


def parse_response(path):
    try:
        response = json.loads(
            read_limited(path, RESPONSE_LIMIT).decode("utf-8-sig"),
            object_pairs_hook=distinct_keys,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Response must be valid UTF-8 JSON.") from exc
    if not isinstance(response, dict) or response.keys() != RESPONSE_FIELDS:
        raise ValueError("Response fields do not match the review format.")
    if response["format"] != RESPONSE_FORMAT:
        raise ValueError("Unsupported review response format.")
    for field, length in {"project_id": 32, "item_id": 32, "artifact_sha256": 64,
                          "packet_sha256": 64}.items():
        if not isinstance(response[field], str) or not re.fullmatch(f"[0-9a-f]{{{length}}}", response[field]):
            raise ValueError(f"Invalid {field} in response.")
    if type(response["revision"]) is not int or response["revision"] < 1:
        raise ValueError("Invalid packet version.")
    if response["decision"] not in ("approve", "request_changes"):
        raise ValueError("Invalid review decision.")
    note = response["note"]
    if not isinstance(note, str) or len(note) > NOTE_LIMIT or "\0" in note:
        raise ValueError("Invalid review note.")
    note.encode("utf-8")  # Reject isolated surrogate code points in JSON escape sequences.
    response["note"] = note.strip()
    if response["decision"] == "request_changes" and not response["note"]:
        raise ValueError("Describe what needs to change.")
    return response


def import_response(queue, root, args):
    response = parse_response(args.response)
    with queue:
        queue.execute("BEGIN IMMEDIATE")
        if response["project_id"] != queue.execute("SELECT id FROM project").fetchone()["id"]:
            raise ValueError("Response belongs to a different project.")
        item = queue.execute("SELECT * FROM reviews WHERE id = ?", (response["item_id"],)).fetchone()
        if item is None:
            raise ValueError("Response references an unknown review item.")
        if response["revision"] != item["revision"]:
            raise ValueError("Response is stale or refers to a packet version never issued.")
        if (response["artifact_sha256"] != item["artifact_sha256"]
                or response["packet_sha256"] != item["packet_sha256"]):
            raise ValueError("Response digests do not match the issued packet.")
        if item["decision"]:
            if (item["decision"], item["note"]) == (response["decision"], response["note"]):
                raise ValueError("Duplicate response. This decision is already recorded.")
            raise ValueError("This item already has a different decision.")
        try:
            data, _, _ = read_artifact(root, item["artifact"])
        except (OSError, ValueError) as exc:
            raise ValueError("Artifact is unavailable or changed after export. Issue a new packet.") from exc
        if digest(data) != item["artifact_sha256"]:
            raise ValueError("Artifact changed after export. Issue a new packet.")
        queue.execute(
            "UPDATE reviews SET decision = ?, note = ?, decided_at = ? WHERE id = ?",
            (response["decision"], response["note"], timestamp(), item["id"]),
        )
    return f"Recorded {response['decision']} for {item['id']}."


def list_items(queue, _root, _args):
    return json.dumps(
        [dict(item) for item in queue.execute(
            "SELECT id, artifact, title, prompt, created_at, revision, issued_at, artifact_sha256,"
            " COALESCE(decision, 'pending') AS status, note, decided_at"
            " FROM reviews ORDER BY created_at, rowid"
        )], indent=2,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path, help="Local game project directory")
    commands = parser.add_subparsers(dest="command", required=True)
    add_command = commands.add_parser("add", help="Queue a project-relative artifact")
    add_command.add_argument("artifact")
    add_command.add_argument("--title")
    add_command.add_argument("--prompt", default="")
    add_command.set_defaults(run=add)
    commands.add_parser("list", help="List review items and decisions").set_defaults(run=list_items)
    export_command = commands.add_parser("export", help="Write a portable offline HTML packet")
    export_command.add_argument("item_id")
    export_command.add_argument("output", type=Path)
    export_command.set_defaults(run=export_packet)
    import_command = commands.add_parser("import", help="Validate and record a returned decision")
    import_command.add_argument("response", type=Path)
    import_command.set_defaults(run=import_response)

    args = parser.parse_args()
    try:
        root = args.project.resolve(strict=True)
        if not root.is_dir():
            raise ValueError("The project path must refer to a directory.")
        with queue_at(root) as queue:
            print(args.run(queue, root, args))
    except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
        parser.exit(1, f"Review error: {exc}\n")


if __name__ == "__main__":
    main()
