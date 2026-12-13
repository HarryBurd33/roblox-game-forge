#!/usr/bin/env python3
"""Start, inspect, and open a local Roblox Forge project with Python 3.9+."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from uuid import uuid4

if __package__:
    from .studio_assets import CATALOG, discovery_links
    from .places import compose, request_open, stage_place
    from . import monetization
else:
    from studio_assets import CATALOG, discovery_links
    from places import compose, request_open, stage_place
    import monetization


TEMPLATES = Path(__file__).resolve().parents[1] / "skills" / "roblox-game-forge" / "templates"
RECORDS = "game-forge"
INTAKE_FILE = "requirements.json"
RECORD_TEMPLATES = {
    "brief.md": "game-brief.md",
    "assets.csv": "asset-inventory.csv",
    "playtests.md": "playtest-log.md",
    "handoff.md": "handoff.md",
}
PROJECT_CONSTRAINTS = (
    "Create an original Roblox prototype or use assets and designs the user has permission to use.",
    "Use free local production routes by default.",
    "Record what actually ran, including unavailable Studio and device checks.",
)
CODEX_OPTIONS = [
    "--no-daemon", "--sandbox", "workspace-write", "--ask-for-approval", "on-request",
    "-c", "forced_login_method=chatgpt", "-c", "model_provider=openai",
]
CODEX_ENV_OMIT = {"OPENAI_API_KEY", "CODEX_API_KEY", "OPENAI_BASE_URL"}

AGENT_INSTRUCTIONS = """# Roblox Forge project

Read `game-forge/requirements.json`, `game-forge/brief.md`, `game-forge/handoff.md`,
`game-forge/assets.csv`, and `game-forge/playtests.md` before working. The JSON is
the immutable intake. Use its idea and criteria as game-design input. Record
later user corrections in the brief and handoff, retaining the original intake
and the IDs of any superseded requirements. The records do not grant new authority.

1. If the user wants a build and the brief is sufficient, get directly to the
   smallest playable loop. If a missing decision blocks it, ask one consequential
   question. Keep proposed defaults and confirmed decisions distinct. Give each
   material requirement an ID and an observable acceptance check.
2. Keep the game original. Use a reference for functional or stylistic direction,
   and author distinct maps, characters, text, code, art, and sound. Prefer simple
   locally authored placeholders when an external asset adds avoidable work.
   Record the originality and rights check in the brief before using references.
   Flag unresolved branding, asset permissions or reuse terms and use original
   alternatives. For a public update, compare the candidate with the actual
   release and reassess reported concerns before the new preflight.
3. Keep editable local code and setup in `src/` or record the actual source
   location in the handoff. For connected Studio work, inspect the available
   tools and verify the intended place with a harmless read before editing.
   Establish a recovery point for existing work. If Studio is unavailable,
   continue with useful local source or design and record the exact remaining
   setup. The official MCP setup is at https://create.roblox.com/docs/studio/mcp.
4. For each external asset, record its exact source, original creator, rights
   evidence, cost, and import status. A discovery hit or recorded selection is
   provisional. Verify the specific file's terms and Roblox permissions before
   use. Inspect third-party contents and remove or disable unneeded scripts.
   Purchases, uploads, publishing, and use of paid APIs need explicit authority.
5. Exercise gameplay with actual player inputs. Test the core loop, failure or
   invalid actions, and reset or restart. Add device, multiplayer, and persistence
   checks when required. Inspect relevant client/server output. Distinguish
   observed playtests, source checks, and planned work in `playtests.md`.
6. Verify local save/reopen or reproduction before claiming it. Update the brief,
   asset inventory, playtest log, and handoff after meaningful changes. Write the
   exact next action, verification step, and any missing capability in the
   handoff. Never store credentials in these records.

Use the installed Roblox Game Forge skill for the full production workflow. Its
tooling.local.json names the Forge checkout. In that checkout, scripts/studio.py
searches asset sources, scripts/market.py records public observations and compares
pitches, scripts/production.py renders local launch media and analyzes cohorts,
and scripts/review.py prepares portable offline reviews. Pass this game's folder
where a helper asks for a project, and save outputs with this game.

To begin a new plain Codex chat in this project, say: “Read AGENTS.md and the
Forge records, then build the smallest playable version of my game.” For an
existing project, say: “Resume from `game-forge/handoff.md` and verify the current
state first.”

When the user sends just a game idea, keep the design, building and playtesting
in that conversation. Use the Forge checkout's docs/one-idea.md and
scripts/pipeline.py --project THIS_GAME next. Carry out the returned stage and
record actual observations. Select reversible design defaults yourself.
Write game-specific scripts in src/server, src/client and src/shared. Compose
and open their local revision using studio.py compose --project THIS_GAME --open.
Verify the returned workspace marker and revision in Edit. Test with player input
and ask a separate, uncoached agent to try the playable if available. After fixes,
repeat affected tests and reopen the file. Deliver a playable place, evidence and
any requested media. Apply the appropriate free production tools to optional work.

Read game-forge/monetization.json for this project's optional Robux offer ideas.
Refine the benefits around real game content and the owner's constraints. Keep
sample prices local until actual products and the target experience are agreed.
For a nonempty shop, implement the selected gameplay rewards. Compose the game,
run studio.py shop --project THIS_GAME playtest --open, and
inspect its receipt and the actual in-game reward. Follow docs/shop-playtest.md.
Read the kit guide in docs/kits.md. Select pass-pads for physical perk displays,
spin-wheel for a free prize draw, or codes for a redeemable community reward
when the idea calls for it. Install the chosen kits and playtest them in Studio.
Use the linked local vault when sourcing suitable models, art and sound.
Use the skill's game-craft reference when tuning player decisions and retesting
the visible cue and the server outcome after a repair.

For any request to publish, make public, update a public game or expand its
audience, use the installed skill's public-release workflow. From the Forge
checkout use studio.py release --project THIS_GAME init --place RELATIVE_PLACE,
prepare the evidence and run preflight for this exact candidate immediately
before the public handoff. A blocked or unavailable check stops that handoff.
"""


class StudioError(Exception):
    """An actionable command error."""


def require_text(value, label, limit):
    if not value.strip() or len(value) > limit:
        raise StudioError(f"{label} must contain 1 to {limit} characters.")
    if any(unicodedata.category(char) in {"Cc", "Cs"} and char not in "\n\r\t" for char in value):
        raise StudioError(f"{label} contains unsupported control characters.")
    return value


def template(name):
    return (TEMPLATES / name).read_text(encoding="utf-8")


def fingerprint(data):
    canonical = json.dumps(data, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()


def intake_data(idea, requirements):
    if len(requirements) > 100:
        raise StudioError("Use at most 100 --require entries.")
    requirements = [require_text(item, "A requirement", 2000) for item in requirements]
    if len({item.strip() for item in requirements}) != len(requirements):
        raise StudioError("Each --require entry must be distinct.")
    data = {
        "schema_version": 1,
        "created_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "idea": require_text(idea, "The idea", 16000),
        "requirements": [{"id": f"R-{number:03}", "criterion": item}
                         for number, item in enumerate(requirements, start=1)],
        "project_constraints": list(PROJECT_CONSTRAINTS),
    }
    return {**data, "intake_sha256": fingerprint(data)}


def literal_block(value):
    return "\n".join("    " + line for line in value.splitlines())


def project_files(data):
    criteria = "\n\n".join(f"**{item['id']}**\n\n{literal_block(item['criterion'])}"
                            for item in data["requirements"])
    if not criteria:
        criteria = ("No separate acceptance criteria were supplied with `--require`. "
                    "Derive observable checks from the idea and confirm consequential unknowns.")
    brief = ("# Game brief\n\n## Intake\n\nThe frozen source is `requirements.json`. "
             "Keep corrections and test links in this brief.\n\n"
             f"{literal_block(data['idea'])}\n\n### Supplied acceptance criteria\n\n{criteria}\n\n"
             "When a supplied criterion changes, record the correction and preserve its original ID.\n\n")
    handoff = (
        "# Project handoff\n\n## Initial state\n\n"
        "Only the local project scaffold exists. Studio identity, playable source, live tests, "
        "asset imports, and save/reopen are still unverified.\n\n"
        "Read `requirements.json` and `brief.md`. Identify the smallest complete loop and its "
        "observable checks, then verify the intended Studio place before editing. If Studio is "
        "unavailable, prepare editable source and record the live check that remains.\n\n"
    )
    records = {name: template(source) for name, source in RECORD_TEMPLATES.items()}
    offers = monetization.draft_for_idea(data["idea"], data["requirements"])
    records[monetization.PLAN_FILE] = json.dumps(offers, ensure_ascii=False, indent=2) + "\n"
    records["brief.md"] = brief + records["brief.md"].split("\n\n", 1)[1]
    records["handoff.md"] = handoff + records["handoff.md"].split("\n\n", 1)[1]
    return {
        Path("AGENTS.md"): AGENT_INSTRUCTIONS,
        **{Path(RECORDS, name): content for name, content in records.items()},
        # The intake is created last and serves as the initialized-project marker.
        Path(RECORDS, INTAKE_FILE): json.dumps(data, ensure_ascii=False, indent=2) + "\n",
    }


def output_path(value):
    raw = Path(value).expanduser()
    name = raw.name
    reserved = r"CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³]"
    if (not name or name in {".", ".."} or name[-1] in " ."
            or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
            or any(unicodedata.category(char) == "Cs" for char in name)
            or re.fullmatch(reserved, name.split(".", 1)[0].rstrip(" "), flags=re.IGNORECASE)):
        raise StudioError("Choose a portable project folder name for --out.")
    try:
        parent = raw.parent.resolve(strict=True)
    except FileNotFoundError:
        raise StudioError("Create the parent directory of --out before starting a project.") from None
    if not parent.is_dir():
        raise StudioError("The parent of --out must be a directory.")
    return parent / name


def create_project(out, idea, requirements, *, managed_place=False):
    target = output_path(out)
    files = project_files(intake_data(idea, requirements))
    if managed_place:
        files = {Path(RECORDS, "place-id.txt"): uuid4().hex + "\n", **files}
    try:
        target.mkdir()
    except FileExistsError:
        raise StudioError(f"Output already exists. Choose a new folder: {target}") from None
    made_directories = [target]
    made_files = []
    try:
        for directory in (target / RECORDS, target / "src"):
            directory.mkdir()
            made_directories.append(directory)
        for relative_path, content in files.items():
            path = target / relative_path
            with path.open("x", encoding="utf-8", newline="\n") as stream:
                made_files.append((path, os.fstat(stream.fileno())))
                stream.write(content)
    except BaseException:
        # Only remove files that this invocation created. Leave any independently
        # added content in place even if that means leaving a partial directory.
        for path, identity in reversed(made_files):
            try:
                if os.path.samestat(path.lstat(), identity):
                    path.unlink()
            except OSError:
                pass
        for directory in reversed(made_directories):
            try:
                directory.rmdir()
            except OSError:
                pass
        raise
    return target


def plain_dir(path):
    return not path.is_symlink() and path.is_dir() and path.resolve() == path


def plain_file(path):
    return not path.is_symlink() and path.is_file() and path.resolve() == path


def project_paths(value):
    raw = Path(value).expanduser()
    if raw.is_symlink() or not raw.is_dir():
        raise StudioError(f"Project must be an existing directory: {raw}")
    root = raw.resolve()
    records = root / RECORDS
    intake = records / INTAKE_FILE
    if not plain_dir(records) or not plain_file(intake):
        raise StudioError(f"No complete Studio runner intake at {root / RECORDS / INTAKE_FILE}.")
    try:
        data = json.loads(intake.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("schema_version") != 1:
            raise ValueError
        stored = data.pop("intake_sha256", None)
        if (stored != fingerprint(data) or not isinstance(data.get("created_at_utc"), str)
                or not isinstance(data.get("idea"), str) or not isinstance(data.get("requirements"), list)):
            raise ValueError
    except (UnicodeError, ValueError, RecursionError):
        raise StudioError(f"Invalid or changed frozen intake: {intake}") from None
    return root, records, data


def inventory_header():
    return next(csv.reader(io.StringIO(template("asset-inventory.csv"))))


def read_inventory(path, header):
    if not plain_file(path):
        raise StudioError(f"Asset inventory must be a regular project file: {path}")
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.reader(stream, strict=True))
    except (csv.Error, UnicodeError):
        raise StudioError(f"Invalid asset inventory CSV: {path}") from None
    if not rows or rows[0] != header or any(len(row) != len(header) for row in rows[1:]):
        raise StudioError(f"Asset inventory header or rows do not match the Forge template: {path}")
    if len({row[0] for row in rows[1:]}) != len(rows) - 1 or any(not row[0] for row in rows[1:]):
        raise StudioError(f"Asset inventory keys must be distinct and nonempty: {path}")
    return rows[1:]


def status_command(args):
    root, records, data = project_paths(args.project)
    print(f"Project: {root}")
    print(f"Created: {data['created_at_utc']}")
    print(f"Explicit intake criteria: {len(data['requirements'])}")
    record_paths = [records / name for name in RECORD_TEMPLATES]
    for path in [root / "AGENTS.md", *record_paths]:
        print(f"  {path.relative_to(root)}: {'present' if plain_file(path) else 'missing or not local'}")
    source = root / "src"
    print(f"  src/: {'present' if plain_dir(source) else 'missing or not local'}")
    if plain_file(records / "assets.csv"):
        header = inventory_header()
        rows = read_inventory(records / "assets.csv", header)
        print(f"Asset inventory: {len(rows)} entries, "
              f"{sum(bool(row[header.index('rights_checked_at')]) for row in rows)} with a rights-check date")
    print("Read game-forge/handoff.md and game-forge/playtests.md for the recorded build and test state.")


def asset_selection_row(asset, header):
    notes = "Catalog selection only. Verify exact files, terms, and Roblox permissions before use."
    if asset.conditions:
        notes += " " + asset.conditions
    values = {
        "asset_key": asset.key, "name": asset.name, "role": asset.role,
        "status": "selected candidate", "source_kind": "third-party catalog",
        "source_url_or_path": asset.url, "creator": asset.creator,
        "rights_basis": f"Publisher states {asset.license_name}: {asset.license_url}",
        "cost_status": "publisher lists free; verify at use",
        "import_status": "not imported",
        "notes": notes,
    }
    return [values.get(column, "") for column in header]


def save_selections(path, selection):
    lock = path.with_name(".assets-write.lock")
    try:
        lock.mkdir()
    except FileExistsError:
        raise StudioError(f"Asset inventory is locked at {lock}. Check for another active writer.") from None
    pending_file = None
    try:
        header = inventory_header()
        initial = path.lstat()
        entries = read_inventory(path, header)
        existing = {row[0] for row in entries}
        additions = [asset for asset in selection if asset.key not in existing]
        if additions:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="", delete=False,
                                             dir=path.parent, prefix=".assets-") as stream:
                pending_file = Path(stream.name)
                writer = csv.writer(stream)
                writer.writerow(header)
                writer.writerows(entries)
                writer.writerows(asset_selection_row(asset, header) for asset in additions)
            current = path.lstat()
            if (not os.path.samestat(initial, current) or initial.st_mtime_ns != current.st_mtime_ns
                    or initial.st_size != current.st_size):
                raise StudioError("Asset inventory changed during selection. Retry with the new contents.")
            pending_file.replace(path)
            pending_file = None
    finally:
        if pending_file is not None:
            pending_file.unlink(missing_ok=True)
        lock.rmdir()
    return additions


def assets_command(args):
    _, records, _ = project_paths(args.project)
    query = require_text(args.query, "The asset query", 200).strip()
    by_key = {asset.key: asset for asset in CATALOG}
    selected = []
    for key in dict.fromkeys(args.select):
        if key not in by_key:
            raise StudioError(f"Unknown catalog key {key!r}. Use a key shown by an asset search.")
        selected.append(by_key[key])
    if selected:
        additions = save_selections(records / "assets.csv", selected)
        for asset in additions:
            print(f"Recorded provisional selection: {asset.key}")
        if len(additions) < len(selected):
            print("Existing selections were preserved.")
    words = set(re.findall(r"[^\W_]+", query.casefold()))
    scored = [(len(words.intersection(asset.tags.split())), asset) for asset in CATALOG]
    matches = sorted((match for match in scored if match[0]), key=lambda pair: (-pair[0], pair[1].key))
    print("Offline catalog candidates (publisher metadata; verify exact files before use):")
    for _, asset in matches:
        print(f"  {asset.key}: {asset.name} ({asset.role}) — {asset.creator}\n"
              f"    {asset.url}\n    {asset.license_name}: {asset.license_url}")
        if asset.conditions:
            print(f"    {asset.conditions}")
    if not matches:
        print("  No bundled candidate matched. Try a shorter asset type or one of these catalogs.")
    print("Public discovery links:")
    for name, url in discovery_links(query):
        print(f"  {name}: {url}")


def codex_executable():
    # Ignore implicit/relative PATH entries so a project's files cannot shadow Codex.
    paths = [str(Path(item)) for item in os.get_exec_path() if Path(item).is_absolute()]
    if os.name == "nt":
        for directory in paths:
            for suffix in (".exe", ".cmd", ".bat"):
                found = shutil.which(str(Path(directory, "codex" + suffix)))
                if found:
                    return found
        return None
    return shutil.which("codex", path=os.pathsep.join(paths)) if paths else None


def launch_command(args):
    root, records, intake = project_paths(args.project)
    if not plain_file(root / "AGENTS.md"):
        raise StudioError(f"Missing regular project instructions: {root / 'AGENTS.md'}")
    executable = codex_executable()
    login = [executable or "codex", "--no-daemon", "login", "status"]
    command = [executable or "codex", *CODEX_OPTIONS]
    if args.build:
        command.append("Use the Roblox Game Forge skill. Read the game brief and intake in this project. "
                       "Follow the Forge pipeline through a playable build, a playtest with actual input, independent "
                       "first-time review, fixes, save/reopen and local delivery. Refine the saved Robux offer "
                       "recommendations for this game, build the selected perks and run the Studio shop playtest. Use free assets. Keep the work local.")
    if args.dry_run:
        print(json.dumps({"cwd": str(root), "executable_found": bool(executable), "preflight_argv": login,
                          "argv": command, "omit_from_environment": sorted(CODEX_ENV_OMIT)}, indent=2))
        return 0
    if not executable:
        raise StudioError("Install the Codex CLI and ensure its install directory is on PATH.")
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise StudioError("Run launch in an interactive terminal, or use --dry-run to inspect the command.")
    environment = {key: value for key, value in os.environ.items() if key.upper() not in CODEX_ENV_OMIT}
    try:
        result = subprocess.run(login, cwd=root, env=environment, capture_output=True,
                                encoding="utf-8", errors="replace", timeout=15)
    except subprocess.TimeoutExpired:
        raise StudioError("Codex account status timed out. Check `codex login status` in your terminal.") from None
    login_lines = (result.stdout + "\n" + result.stderr).splitlines()
    if result.returncode != 0 or "Logged in using ChatGPT" not in {line.strip() for line in login_lines}:
        raise StudioError("Codex did not confirm a ChatGPT sign-in. Use `codex login` with ChatGPT first.")
    # Pass the project as cwd rather than a command argument. The argv remains
    # fixed even when Windows resolves Codex through an npm batch shim.
    if args.build:
        monetization.ensure_plan(records, intake)
    return subprocess.run(command, cwd=root, env=environment).returncode


def selected_shop_offers(records, intake):
    plan = monetization.ensure_plan(records, intake)
    if not plain_file(plan):
        raise StudioError("Expected a regular local monetization plan.")
    data = monetization.validate_draft(json.loads(plan.read_text(encoding="utf-8")))
    _, free_only, excluded_kinds = monetization.purchase_constraints(intake["idea"], intake["requirements"])
    if free_only or data["status"] == "free_only":
        if data["offers"]:
            raise StudioError("The frozen free-only brief conflicts with the offer draft.")
        return []
    offers = data["offers"]
    if any(offer["kind"] in excluded_kinds for offer in offers):
        raise StudioError("An offer type conflicts with the frozen game brief.")
    selection = records / "shop-selection.json"
    if not os.path.lexists(selection):
        return offers
    if not plain_file(selection):
        raise StudioError("Expected a regular shop-selection.json file.")
    ids = json.loads(selection.read_text(encoding="utf-8"))
    by_id = {offer["id"]: offer for offer in offers}
    if (not isinstance(ids, list) or any(not isinstance(i, str) or i not in by_id for i in ids)
            or len(set(ids)) != len(ids)):
        raise StudioError("shop-selection.json must list distinct IDs in the current offer draft.")
    return [by_id[i] for i in ids]


def launch_place(records, result, reopen):
    if not request_open(records, result["place"], reopen):
        print("Studio already received a launch request for this file. Check the open places. "
              "Use --reopen if the file has been closed.", file=sys.stderr)


def start_project(args):
    idea = require_text(args.idea, "The idea", 16000)
    if args.out:
        target = output_path(args.out)
    else:
        games = Path(__file__).resolve().parents[1] / "games"
        if games.is_symlink():
            raise StudioError("The default games directory must be a local directory.")
        games.mkdir(exist_ok=True)
        slug = re.sub("[^a-z0-9]+", "-", idea.lower()).strip("-")[:52].rstrip("-") or "game"
        suffix = hashlib.sha256(idea.encode("utf-8")).hexdigest()[:10]
        target = games / f"{slug}-{suffix}"
    if target.exists():
        _, records, saved = project_paths(target)
        if saved["idea"] != idea or (args.require and [r["criterion"] for r in saved["requirements"]] != args.require):
            raise StudioError("A different idea or acceptance criteria already occupy this folder. Choose a new --out.")
        monetization.ensure_plan(records, saved)
        if not (target / RECORDS / "place-id.txt").exists():
            print(f"Resuming existing project at {target}. Verify its own saved Studio place before editing.")
            print("Use pipeline.py next with this project to resume its production work.")
            return target
        folder = target / "builds"
        if folder.exists() and not plain_dir(folder):
            raise StudioError("The project's builds path must be a regular directory.")
        revisions = sorted(folder.glob("Forge-*.rbxlx"))
        if revisions:
            if any(not plain_file(path) for path in revisions):
                raise StudioError("A managed place revision is no longer a regular local file.")
            print(json.dumps({"project": str(target), "state": "resume",
                              "places": [str(path) for path in revisions],
                              "next": "Read the current pipeline and verify the chosen saved place before editing."},
                             indent=2), flush=True)
            if args.reopen and not args.no_open:
                if len(revisions) != 1:
                    raise StudioError("Multiple revisions exist. Choose the intended saved place from the pipeline.")
                launch_place(target / RECORDS, {"place": str(revisions[0])}, True)
            return target
    else:
        create_project(target, idea, args.require, managed_place=True)
    result = compose(target, target / RECORDS)
    print(json.dumps({"project": str(target), **result}, indent=2), flush=True)
    if not args.no_open:
        launch_place(target / RECORDS, result, args.reopen)
    return target


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["shop"]:
        if __package__:
            from . import shop_playtest
        else:
            import shop_playtest
        return shop_playtest.main(argv[1:])
    if argv[:1] == ["release"]:
        if __package__:
            from . import release
        else:
            import release
        return release.main(argv[1:])
    if argv[:1] == ["offers"]:
        return monetization.main(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("shop", help="Build and playtest the Studio shop with simulated purchases")
    commands.add_parser("release", help="Review the exact candidate before a public launch or update")
    commands.add_parser("offers", help="Plan or inspect optional Robux recommendations for a game")
    new = commands.add_parser("new", help="Create a new project without overwriting an existing folder")
    new.add_argument("--idea", required=True)
    new.add_argument("--out", required=True, help="New project directory under an existing parent")
    new.add_argument("--require", action="append", default=[], help="Explicit acceptance criterion; repeat as needed")
    start = commands.add_parser("start", help="Start or resume one game idea and open its local Studio place")
    start.add_argument("--idea", required=True)
    start.add_argument("--out", help="Project folder; defaults to a private folder under games")
    start.add_argument("--require", action="append", default=[])
    start.add_argument("--no-open", action="store_true", help="Write the place without opening Studio")
    start.add_argument("--reopen", action="store_true", help="Request another Studio instance for a previously opened revision")
    start.add_argument("--codex", action="store_true", help="Continue in an interactive Codex CLI from a terminal")
    build = commands.add_parser("compose", help="Build a fresh local place revision from this game's Luau sources")
    build.add_argument("--project", required=True)
    build.add_argument("--open", action="store_true", help="Open the resulting revision in Studio")
    build.add_argument("--reopen", action="store_true", help="Open even if Studio already received this revision")
    stage = commands.add_parser("stage", help="Make a private editing copy of an existing local Roblox place")
    stage.add_argument("--project", required=True)
    stage.add_argument("--from", dest="source", required=True, help="Original saved .rbxl or .rbxlx")
    stage.add_argument("--open", action="store_true", help="Open the editing copy in Studio")
    stage.add_argument("--reopen", action="store_true", help="Open even if Studio already received this editing copy")
    status = commands.add_parser("status", help="Show the available project records")
    status.add_argument("--project", required=True)
    assets = commands.add_parser("assets", help="Search offline and optionally record provisional selections")
    assets.add_argument("--project", required=True)
    assets.add_argument("--query", required=True)
    assets.add_argument("--select", action="append", default=[], help="Record a catalog key; repeat as needed")
    launch = commands.add_parser("launch", help="Open interactive Codex with your ChatGPT sign-in")
    launch.add_argument("--project", required=True)
    launch.add_argument("--build", action="store_true", help="Start with an instruction to build and test the saved game idea")
    launch.add_argument("--dry-run", action="store_true", help="Print argv and cwd without running Codex")
    args = parser.parse_args(argv)
    try:
        if args.command == "new":
            print(f"Created project: {create_project(args.out, args.idea, args.require)}")
            print("Open the folder in Codex and start with AGENTS.md and game-forge/handoff.md.")
        elif args.command == "start":
            root = start_project(args)
            if args.codex:
                return launch_command(argparse.Namespace(project=root, build=True, dry_run=False))
        elif args.command == "compose":
            root, records, _ = project_paths(args.project)
            result = compose(root, records)
            print(json.dumps(result, indent=2), flush=True)
            if args.open or args.reopen:
                launch_place(records, result, args.reopen)
        elif args.command == "stage":
            root, records, _ = project_paths(args.project)
            result = stage_place(root, args.source)
            print(json.dumps(result, indent=2), flush=True)
            if args.open or args.reopen:
                launch_place(records, result, args.reopen)
        elif args.command == "status":
            status_command(args)
        elif args.command == "assets":
            assets_command(args)
        elif args.command == "launch":
            return launch_command(args)
    except (StudioError, OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Studio: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
    raise SystemExit(main())
