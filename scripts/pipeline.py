#!/usr/bin/env python3
"""Track local Roblox production stages and their evidence with Python 3.9+."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sqlite3
import stat
import sys
import xml.etree.ElementTree as ET

if __package__:
    from . import places, studio
    from .studio import INTAKE_FILE, RECORDS, StudioError, plain_dir, plain_file, project_paths
else:
    import places
    import studio
    from studio import INTAKE_FILE, RECORDS, StudioError, plain_dir, plain_file, project_paths


# Required work is listed in the preferred order. Independent checks can be
# recorded as soon as their actual prerequisites are met.
STAGES = {
    "brief": ((), "Define the playable loop, observable criteria, and target controls in the brief."),
    "build": (("brief",), "Build or inspect the current playable slice and identify its local editable files."),
    "playtest": (("build",), "Observe the loop, invalid input or failure, restart, and target controls in Studio."),
    "first-player": (("build",), "Observe a new player discover and attempt the loop without coaching."),
    "retest": (("playtest", "first-player"), "Resolve recorded defects and observe affected checks again."),
    "reopen": (("build",), "Open the saved local place or rebuild it and replay its core interaction."),
    "review": (("retest", "reopen"), "Review the current scope, observations, limitations, and handoff."),
    "production": (("brief",), "Record a scoped optional production pass, or skip it with a reason."),
}
PLAYABLE_STAGES = {"playtest", "first-player", "retest", "reopen", "review"}
FINDING_STAGES = {"playtest", "first-player"}
RESULTS = {"pass", "fail", "inconclusive", "unavailable"}
MODES = {"studio", "emulated", "hardware"}
TESTER_KINDS = {"human", "independent-agent"}
PLACE_SUFFIXES = {".rbxl", ".rbxlx"}
EDITABLE_SUFFIXES = PLACE_SUFFIXES | {".lua", ".luau", ".rbxm", ".rbxmx"}
DB_NAME = "pipeline.sqlite3"
EVIDENCE_LIMIT = 1024 * 1024
SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    revision INTEGER PRIMARY KEY,
    recorded TEXT NOT NULL,
    stage TEXT NOT NULL,
    entry TEXT NOT NULL
)
"""


class PipelineError(ValueError):
    """An actionable pipeline error."""


def load_project(value):
    raw = Path(value).expanduser()
    if not raw.is_dir() or raw.is_symlink():
        raise PipelineError(f"Choose an existing Forge project directory: {raw}")
    root = raw.resolve()
    records = root / RECORDS
    if not plain_dir(records):
        raise PipelineError(f"Expected a local {RECORDS}/ directory in {root}.")
    intake = records / INTAKE_FILE
    if os.path.lexists(intake):
        _, _, data = project_paths(value)
        if any(not isinstance(item, dict) or not isinstance(item.get("id"), str)
               or not item["id"].strip() for item in data["requirements"]):
            raise PipelineError(f"Frozen intake has an invalid requirement ID: {intake}")
        return root, records, {criterion["id"] for criterion in data["requirements"]}
    if not any(plain_file(records / name) for name in ("brief.md", "handoff.md")):
        raise PipelineError("Legacy projects need an existing local brief or handoff in game-forge/.")
    return root, records, set()


def local_path(root, value):
    if not isinstance(value, str):
        raise PipelineError("Evidence and artifact paths must be strings.")
    relative = PurePosixPath(value)
    if ("\\" in value or ":" in value or "\0" in value or relative.is_absolute() or not relative.parts
            or relative.as_posix() != value or any(part.startswith(".") for part in relative.parts)):
        raise PipelineError(f"Use a project-relative path with / and no hidden or parent segments: {value!r}")
    path = root.joinpath(*relative.parts)
    state_files = {DB_NAME, DB_NAME + "-journal", DB_NAME + "-wal", DB_NAME + "-shm"}
    if (path.parent == root / RECORDS and path.name in state_files) or path.resolve(strict=True) != path:
        raise PipelineError(f"Use project files with no symbolic links or pipeline state: {value}")
    return path


def read_file(path, *, retain=False, allow_empty=False):
    initial = path.lstat()
    if (not stat.S_ISREG(initial.st_mode) or initial.st_nlink != 1
            or (initial.st_size == 0 and not allow_empty)):
        raise PipelineError(f"Expected a nonempty regular file with a single link: {path}")
    if retain and initial.st_size > EVIDENCE_LIMIT:
        raise PipelineError(f"Evidence JSON exceeds {EVIDENCE_LIMIT:,} bytes: {path}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    flags |= getattr(os, "O_BINARY", 0)
    digest = hashlib.sha256()
    data = bytearray()
    with os.fdopen(os.open(path, flags), "rb") as stream:
        opened = os.fstat(stream.fileno())
        if not os.path.samestat(initial, opened):
            raise PipelineError(f"File changed while opening: {path}")
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
            if retain:
                data.extend(block)
                if len(data) > EVIDENCE_LIMIT:
                    raise PipelineError(f"Evidence JSON exceeds {EVIDENCE_LIMIT:,} bytes: {path}")
        after = os.fstat(stream.fileno())
    current = path.lstat()
    # Windows can expose different timestamp precision through a path and an open
    # handle. Compare each observation to its counterpart from the same API.
    def changed(first, last):
        return (not os.path.samestat(first, last) or first.st_size != last.st_size
                or first.st_mtime_ns != last.st_mtime_ns or first.st_ctime_ns != last.st_ctime_ns)
    if changed(initial, current) or changed(opened, after) or current.st_size != after.st_size:
        raise PipelineError(f"File changed while reading: {path}")
    return digest.hexdigest(), data, initial.st_size


def stable_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def observe_artifact(root, value):
    path = local_path(root, value)
    if not path.is_dir():
        return {"sha256": read_file(path)[0], "suffixes": [path.suffix.lower()]}
    if path == root / RECORDS:
        raise PipelineError(f"Select files from {RECORDS}/ individually.")

    def on_error(error):
        raise error

    def tree_files():
        for directory, folders, files in os.walk(path, onerror=on_error):
            for folder in folders[:]:
                if folder.startswith("."):
                    folders.remove(folder)
                else:
                    local_path(root, (Path(directory) / folder).relative_to(root).as_posix())
            for file in files:
                if file.startswith(".") or file.endswith((".rbxl.lock", ".rbxlx.lock")):
                    continue
                relative = (Path(directory) / file).relative_to(root).as_posix()
                yield relative, local_path(root, relative)

    files = sorted(tree_files())
    if not files:
        raise PipelineError(f"Artifact folder has no regular files: {value}")
    manifest = []
    suffixes = set()
    for relative, file in files:
        digest, _, size = read_file(file, allow_empty=True)
        manifest.append((relative, digest))
        if size:
            suffixes.add(file.suffix.lower())
    if files != sorted(tree_files()):
        raise PipelineError(f"Artifact folder changed while reading: {value}")
    digest = hashlib.sha256(stable_json(manifest).encode("ascii")).hexdigest()
    return {"sha256": digest, "suffixes": sorted(suffixes)}


def json_pairs(pairs):
    value = {}
    for key, entry in pairs:
        if key in value:
            raise PipelineError(f"Duplicate JSON key in evidence: {key!r}")
        value[key] = entry
    return value


def read_evidence(root, value):
    path = local_path(root, value)
    if path.suffix.lower() != ".json":
        raise PipelineError("Use a project-relative .json file for --evidence.")
    sha256, data, _ = read_file(path, retain=True)
    evidence = json.loads(data.decode("utf-8-sig"), object_pairs_hook=json_pairs)
    if not isinstance(evidence, dict) or evidence.get("result") not in tuple(RESULTS):
        raise PipelineError("Evidence must be an object with result pass, fail, inconclusive, or unavailable.")
    check_text(evidence, "summary")
    return sha256, evidence


def check_text(data, *fields):
    for field in fields:
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            raise PipelineError(f"Evidence needs a nonempty string for {field!r}.")


def string_map(data, field, *, required=False):
    result = data.get(field, {})
    if not isinstance(result, dict) or (required and not result):
        raise PipelineError(f"Evidence needs an object for {field!r} with the applicable entries.")
    if any(not key.strip() or not isinstance(value, str) or not value.strip() for key, value in result.items()):
        raise PipelineError(f"Evidence {field!r} entries need nonempty names and descriptions.")
    return result


def covers(actual, expected, field):
    missing = sorted(set(expected) - set(actual))
    if missing:
        raise PipelineError(f"Evidence {field!r} is missing {', '.join(missing)}.")


def validate_brief(data, intake_ids):
    check_text(data, "loop")
    criteria = string_map(data, "acceptance", required=True)
    deferred = string_map(data, "deferred")
    if set(criteria).intersection(deferred):
        raise PipelineError("A criterion cannot be both accepted and deferred in the same milestone.")
    covers(set(criteria) | set(deferred), intake_ids, "acceptance and deferred scope")
    targets = string_map(data, "targets", required=True)
    if any(mode not in MODES for mode in targets.values()):
        raise PipelineError("Target control modes are studio, emulated, or hardware.")
    if data.get("first_player_kind", "either") not in ("either", "human"):
        raise PipelineError("Set first_player_kind to either or human.")


def validate_playtest(data, brief):
    require_live(data)
    check_text(data, "observer", "place", "run_id", "onboarding", "core_loop", "failure_or_invalid_input",
               "restart_and_repeat", "client_output", "server_output")
    covers(string_map(data, "acceptance", required=True), brief["acceptance"], "acceptance")
    controls = data.get("controls")
    if not isinstance(controls, dict):
        raise PipelineError("Playtest evidence needs controls keyed by the brief's target input profiles.")
    for target, expected_mode in brief["targets"].items():
        result = controls.get(target)
        if not isinstance(result, dict):
            raise PipelineError(f"Playtest evidence is missing observations for {target!r}.")
        observed_mode = result.get("mode")
        if observed_mode not in tuple(MODES) or (expected_mode != "studio" and observed_mode != expected_mode
                                                and observed_mode != "hardware"):
            raise PipelineError(f"Playtest for {target!r} needs {expected_mode} evidence or actual hardware.")
        check_text(result, "input", "observed")


def place_artifacts(root, artifacts):
    files = set()
    for value in artifacts:
        path = local_path(root, value)
        if path.is_dir():
            for directory, folders, names in os.walk(path):
                folders[:] = [name for name in folders if not name.startswith(".")]
                files.update((Path(directory) / n).relative_to(root).as_posix() for n in names
                             if not n.startswith(".") and Path(n).suffix.lower() in PLACE_SUFFIXES)
        elif path.suffix.lower() in PLACE_SUFFIXES:
            files.add(value)
    return sorted(files)


def shop_in_place(root, relative):
    """Read the generated server catalog and Studio marker from a saved XML place."""
    path = local_path(root, relative)
    if path.suffix.lower() != ".rbxlx":
        return None
    # Most existing places have no Forge shop. Avoid building their entire XML tree.
    token = b"ForgeOfferShop"
    with path.open("rb") as stream:
        tail = b""
        for chunk in iter(lambda: stream.read(131072), b""):
            if token in tail + chunk:
                break
            tail = chunk[-len(token):]
        else:
            return None
    try:
        tree = ET.parse(path)
    except ET.ParseError as error:
        raise PipelineError(f"Could not inspect the saved shop place {relative}: {error}") from error
    for folder in tree.findall("./Item[@class='ServerScriptService']/Item[@class='Folder']"):
        if folder.findtext("./Properties/string[@name='Name']") != "ForgeOfferShop":
            continue
        for module in folder.findall("./Item[@class='ModuleScript']"):
            if module.findtext("./Properties/string[@name='Name']") != "OfferCatalog":
                continue
            source = module.findtext("./Properties/ProtectedString[@name='Source']")
            markers = [item.findtext("./Properties/string[@name='Value']")
                       for item in tree.findall("./Item[@class='Workspace']/Item[@class='StringValue']")
                       if (item.findtext("./Properties/string[@name='Name']") or "").startswith("ForgeProject_")]
            if len(markers) != 1 or not markers[0] or not source:
                raise PipelineError("The generated shop needs its composed place marker and catalog.")
            return {"revision": markers[0], "catalog_sha256": hashlib.sha256(source.encode()).hexdigest()}
    return None


def check_shop_observations(receipt, offers):
    if (receipt.get("status") != "passed" or receipt.get("returned_to_edit") is not True
            or receipt.get("offers") != [offer["id"] for offer in offers]):
        return False
    observations = receipt.get("observations")
    if not isinstance(observations, list):
        return False
    required = []
    for offer in offers:
        is_pass = offer["kind"] == "pass"
        actions = [("select", 0, 0, 0), ("cancel", 0, 0, 0), ("confirm", 1, int(not is_pass), 0)]
        if not is_pass:
            actions.append(("confirm", 2, 2, 0))
        actions.append(("replay receipt", 1 if is_pass else 2, 0 if is_pass else 2, 0))
        if not is_pass:
            actions.append(("redeem", 2, 1, 1))
        required.extend((offer, action, count, credits, uses) for action, count, credits, uses in actions)
    if len(observations) != len(required):
        return False
    for row, (offer, action, count, credits, uses) in zip(observations, required):
        if not isinstance(row, dict) or (row.get("offer"), row.get("action")) != (offer["id"], action):
            return False
        player, server = row.get("player"), row.get("server")
        owned = offer["kind"] == "pass" and count > 0
        kind = "One-time pass" if offer["kind"] == "pass" else "Repeatable product"
        price = f"{kind}  •  {offer['sample_price_robux']} R$ sample"
        balance = (("Pass owned this session" if owned else "Pass available") if offer["kind"] == "pass"
                   else f"Credits: {credits}   •   Redeemed: {uses}")
        if (not isinstance(player, dict) or not isinstance(server, dict) or player.get("ready") is not True
                or player.get("offer") != offer["id"] or player.get("view") != "detail"
                or player.get("title") != offer["name"] or player.get("benefit") != offer["benefit"]
                or player.get("price") != price or player.get("balance") != balance
                or player.get("can_buy") is not (not owned)
                or server.get("Owned") is not owned):
            return False
        for key, value in (("Purchases", count), ("Credits", credits), ("Uses", uses)):
            if type(server.get(key)) is not int or server[key] != value:
                return False
    return True


def shop_receipt(root, place, digest, shop):
    records = root / RECORDS
    if not plain_file(records / "monetization.json"):
        raise PipelineError("Restore the selected offer draft before checking this Studio shop.")
    intake = studio.project_paths(root)[2]
    offers = studio.selected_shop_offers(records, intake)
    actual = hashlib.sha256(places.offer_catalog_source(offers).encode()).hexdigest()
    if actual != shop["catalog_sha256"]:
        raise PipelineError("The selected offers differ from the composed shop. Rebuild and playtest the current catalog.")
    folder = records / "shop-tests"
    latest = None
    if plain_dir(folder):
        for path in sorted(folder.glob("*.json")):
            relative = path.relative_to(root).as_posix()
            sha, raw, _ = read_file(local_path(root, relative), retain=True)
            try:
                receipt = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=json_pairs)
            except (ValueError, UnicodeError):
                continue
            if (not isinstance(receipt, dict) or receipt.get("place") != place
                    or receipt.get("place_sha256") != digest or receipt.get("revision") != shop["revision"]):
                continue
            check_text(receipt, "run_id", "at")
            stamp = datetime.fromisoformat(receipt["at"])
            if stamp.tzinfo is None:
                raise PipelineError("Shop playtest receipt needs a dated, timezone-aware Studio run.")
            if latest is None or (stamp, relative) > latest[:2]:
                latest = (stamp, relative, receipt, sha)
    if latest is None or not latest[2].get("studio_id") or not check_shop_observations(latest[2], offers):
        raise PipelineError(f"Run studio.py shop --project GAME playtest for {place}. "
                            "A complete passing Studio shop receipt for this exact file and catalog is required.")
    return latest[1], latest[3]


def bind_playtested_shop(root, build, data, artifacts, tracked):
    built = build.get("places")
    if built is None:
        built = place_artifacts(root, build.get("tracked", {}))
    candidates = sorted(set(built) | set(place_artifacts(root, artifacts)))
    shops = {p: shop_in_place(root, p) for p in candidates}
    has_shop = any(shops.values())
    # An attachment cannot replace a place recorded in the indexed shop build.
    if built and has_shop:
        candidates = built
    observed = data.get("place", "")
    if Path(observed).suffix.lower() in PLACE_SUFFIXES:
        if observed not in candidates and has_shop:
            raise PipelineError("The observed place is outside the indexed build. Record the tested place as a build artifact.")
        if observed not in candidates:
            try:
                path = local_path(root, observed)
            except (OSError, ValueError, RuntimeError):
                return None  # Older records may identify Studio by display name rather than a local artifact.
            if not path.is_file():
                return None
            shops[observed] = shop_in_place(root, observed)
            if built and shops[observed]:
                raise PipelineError("Record the tested shop place as a build artifact before accepting its playtest.")
        candidates = [observed]
    elif data.get("place_sha256"):
        matches = [p for p in candidates if read_file(local_path(root, p))[0] == data["place_sha256"]]
        if has_shop and len(matches) != 1:
            raise PipelineError("Identify the exact tested shop place by its project-relative path.")
        candidates = matches
    if any(shops[p] for p in candidates) and len(candidates) != 1:
        raise PipelineError("Identify the exact tested shop place by its project-relative path.")
    for place in candidates:
        shop = shops[place]
        if shop:
            digest = read_file(local_path(root, place))[0]
            if data.get("place_sha256", digest) != digest:
                raise PipelineError("The shop playtest names a different place checksum.")
            relative, sha = shop_receipt(root, place, digest, shop)
            tracked[relative] = sha
            tracked[place] = digest
            return {**shop, "place": place, "receipt": relative}
    return None


def validate_first_player(data, brief, build, events):
    require_live(data)
    check_text(data, "observer", "place", "tester", "run_id", "input_profile", "first_action", "confusion",
               "input_sequence", "outcome")
    if data["input_profile"] not in brief["targets"]:
        raise PipelineError("The first-time player's input profile must be in the brief's targets.")
    kind = data.get("tester_kind")
    if kind not in tuple(TESTER_KINDS):
        raise PipelineError("Set tester_kind to human or independent-agent.")
    if brief.get("first_player_kind") == "human" and kind != "human":
        raise PipelineError("This brief requires a human first-time player.")
    builder = build["data"].get("builder")
    if not builder:
        raise PipelineError("Re-record the current build with its builder identity before first-player review.")
    tester = data["tester"].strip().casefold()
    if tester == builder.strip().casefold():
        raise PipelineError("The first-time tester and builder identities must differ.")
    if any(data.get(key) is not False for key in ("built_game", "previously_played", "received_hints")):
        raise PipelineError("First-player pass requires a new tester without building, prior play, or coaching.")
    if kind == "independent-agent" and data.get("prior_game_context") is not False:
        raise PipelineError("Independent-agent review requires a separate context without access to the game brief or source.")
    for event in events:
        if event["stage"] != "first-player":
            continue
        prior = event.get("data", {})
        prior_tester = prior.get("tester")
        same_run = event.get("build") == build["revision"] and prior.get("run_id") == data["run_id"]
        if (isinstance(prior_tester, str) and prior_tester.strip().casefold() == tester
                and prior.get("evidence_type") == "live-studio" and not same_run):
            raise PipelineError("This tester already played an indexed run. Use a new first-time tester.")


def require_live(data):
    if data.get("evidence_type") != "live-studio":
        raise PipelineError("A pass needs live-studio evidence from actual player input.")


def validate_retest(data, findings):
    repairs = data.get("repairs")
    if not isinstance(repairs, dict):
        raise PipelineError("Evidence needs a repairs object. Use an empty object when no defects were observed.")
    covers(repairs, findings, "repairs")
    if repairs:
        require_live(data)
    for repair in repairs.values():
        if not isinstance(repair, dict):
            raise PipelineError("Each repair needs an object with change, run_id, and observed.")
        check_text(repair, "change", "run_id", "observed")


def validate_pass(stage, data, suffixes, intake_ids, latest, events):
    brief = latest.get("brief", {}).get("data", {})
    if stage == "brief":
        validate_brief(data, intake_ids)
    elif stage == "build":
        check_text(data, "builder", "edit_location", "recovery_point", "asset_basis")
        if not suffixes.intersection(EDITABLE_SUFFIXES):
            raise PipelineError("Build evidence needs an editable Lua, Luau, Roblox place, or Roblox model artifact.")
    elif stage == "playtest":
        validate_playtest(data, brief)
    elif stage == "first-player":
        validate_first_player(data, brief, latest["build"], events)
    elif stage == "retest":
        validate_retest(data, recorded_findings(events))
    elif stage == "reopen":
        require_live(data)
        check_text(data, "observer", "place", "run_id", "procedure", "observed", "mode")
        if data["mode"] == "reopen" and suffixes.intersection(PLACE_SUFFIXES):
            return
        if data["mode"] == "rebuild" and suffixes.intersection(EDITABLE_SUFFIXES):
            return
        raise PipelineError("Use mode reopen with a local .rbxl/.rbxlx, or rebuild with editable source artifacts.")
    elif stage == "review":
        check_text(data, "reviewer", "scope_match", "limitations", "handoff")


def load_events(records, *, write=False):
    path = records / DB_NAME
    for candidate in (path, *[path.with_name(path.name + suffix) for suffix in ("-journal", "-wal", "-shm")]):
        if os.path.lexists(candidate) and (not plain_file(candidate) or candidate.lstat().st_nlink != 1):
            raise PipelineError(f"Pipeline state must be a regular local file: {candidate}")
    if not write and not path.exists():
        return None
    if write:
        return sqlite3.connect(path, isolation_level=None)
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)


def all_events(database):
    if database is None:
        return []
    rows = database.execute("SELECT revision, recorded, stage, entry FROM events ORDER BY revision")
    return [dict(json.loads(entry), revision=revision, recorded=recorded, stage=stage)
            for revision, recorded, stage, entry in rows]


def compare_artifacts(root, tracked, cache):
    for relative, expected in tracked.items():
        if relative not in cache:
            try:
                cache[relative] = observe_artifact(root, relative)["sha256"]
            except (OSError, ValueError, RuntimeError):
                cache[relative] = None
        if expected != cache[relative]:
            return relative
    return None


def current_view(root, events):
    latest = {event["stage"]: event for event in events}
    effective = {}
    cache = {}
    for stage, (requires, _) in STAGES.items():
        event = latest.get(stage)
        pending = [name for name in requires if effective[name]["status"] != "accepted"]
        current_revisions = {name: effective[name]["revision"] for name in requires}
        if event is None:
            effective[stage] = {"status": "waiting" if pending else "ready", "revision": None, "requires": pending}
            continue
        result = {"revision": event["revision"], "summary": event["summary"], "requires": pending}
        if event["result"] == "rework":
            result["status"] = "rework"
        elif pending or event["parents"] != current_revisions:
            result.update(status="stale", detail="Prerequisite evidence changed or is no longer current.")
        elif stage in PLAYABLE_STAGES and event["build"] != effective["build"]["revision"]:
            result.update(status="stale", detail="The build revision changed.")
        else:
            changed = compare_artifacts(root, event.get("tracked", {}), cache)
            if changed:
                result.update(status="stale", detail=f"Changed, missing, or nonlocal evidence: {changed}")
            else:
                result["status"] = "accepted" if event["result"] == "pass" else event["result"]
                if stage == "playtest" and event.get("shop") and result["status"] == "accepted":
                    shop = event["shop"]
                    try:
                        shop_receipt(root, shop["place"], event["tracked"][shop["place"]], shop)
                    except (OSError, ValueError, RuntimeError, StudioError) as error:
                        result.update(status="stale", detail=str(error))
        if "evidence" in event:
            result["evidence"] = event["evidence"]
        if stage == "first-player" and event.get("data", {}).get("tester_kind") in tuple(TESTER_KINDS):
            result["tester_kind"] = event["data"]["tester_kind"]
        effective[stage] = result
    return effective, latest


def recorded_findings(events):
    findings = {}
    for event in events:
        if event["stage"] in FINDING_STAGES:
            findings.update(event.get("data", {}).get("findings", {}))
    return findings


def next_actions(view):
    return [stage for stage in STAGES if stage != "production" and not view[stage]["requires"]
            and view[stage]["status"] != "accepted"]


def print_status(root, events, view, *, output_json=False, next_only=False):
    next_up = next_actions(view)
    if output_json:
        output = {"project": str(root), "stages": view, "next": next_up[0] if next_up else None,
                  "other_available": next_up[1:], "findings": recorded_findings(events)}
        print(json.dumps(output, ensure_ascii=False, indent=2))
        return
    print(f"Project: {root}")
    if not next_only:
        for stage, item in view.items():
            labels = [item["status"]]
            if item["revision"] is not None:
                labels.append(f"revision {item['revision']}")
            if "tester_kind" in item:
                labels.append(item["tester_kind"])
            if item["requires"]:
                labels.append("requires " + ", ".join(item["requires"]))
            print(f"  {stage}: {' · '.join(labels)}")
            for key in ("summary", "detail", "evidence"):
                if key in item:
                    print(f"    {item[key]}")
        findings = recorded_findings(events)
        if findings and view["retest"]["status"] != "accepted":
            print("Defects requiring a repair/retest record:")
            for identifier, observation in findings.items():
                print(f"  {identifier}: {observation}")
    if next_up:
        stage = next_up[0]
        print(f"Next: {stage}. {STAGES[stage][1]}")
        if stage == "playtest":
            build = next((event for event in reversed(events) if event["stage"] == "build"), {})
            if build.get("shop_places"):
                print("  Run studio.py shop --project GAME playtest in the composed shop place before recording the playtest.")
        for key in ("summary", "detail"):
            if next_only and key in view[stage]:
                print(f"  {view[stage][key]}")
        if next_up[1:]:
            print(f"Other available work: {', '.join(next_up[1:])}.")
    else:
        print("Reviewed playable stage recorded. Current local evidence matches the indexed files.")
        print("For public release, run studio.py release --project GAME preflight on the intended candidate.")
        print(f"First-time tester type: {view['first-player'].get('tester_kind', 'unclassified')}.")


def make_entry(args, root, intake_ids, events, view, latest):
    stage = args.stage
    if args.command == "rework":
        if stage not in latest:
            raise PipelineError(f"No prior {stage} stage record to revisit.")
        if not args.reason.strip():
            raise PipelineError("A reason is required for rework.")
        return {"result": "rework", "summary": args.reason.strip()}
    if view[stage]["requires"]:
        raise PipelineError(f"{stage} needs current evidence for {', '.join(view[stage]['requires'])} first.")
    parents = {name: view[name]["revision"] for name in STAGES[stage][0]}
    if args.command == "skip":
        if not args.reason.strip():
            raise PipelineError("A reason is required for a scoped production skip.")
        return {"result": "skipped", "summary": args.reason.strip(), "parents": parents}
    build = None
    if stage in PLAYABLE_STAGES:
        build = view["build"]["revision"]
        if args.for_build != build:
            raise PipelineError(f"{stage} requires --for-build {build} and observations from that build.")
    elif args.for_build is not None:
        raise PipelineError("--for-build is for playtest, first-player, retest, reopen, or review.")
    evidence_hash, data = read_evidence(root, args.evidence)
    if stage in FINDING_STAGES:
        string_map(data, "findings", required=data["result"] == "fail")
    tracked = {args.evidence: evidence_hash}
    suffixes = set()
    for value in sorted(set(args.artifact)):
        observed = observe_artifact(root, value)
        tracked[value] = observed["sha256"]
        suffixes.update(observed["suffixes"])
    if data["result"] == "pass":
        validate_pass(stage, data, suffixes, intake_ids, latest, events)
    entry = {"result": data["result"], "summary": data["summary"], "parents": parents, "build": build,
             "evidence": args.evidence, "tracked": tracked, "data": data}
    if stage == "build" and data["result"] == "pass":
        files = place_artifacts(root, args.artifact)
        shop_places = [place for place in files if shop_in_place(root, place)]
        if shop_places:
            entry.update(places=files, shop_places=shop_places)
    elif stage == "playtest" and data["result"] == "pass":
        shop = bind_playtested_shop(root, latest["build"], data, args.artifact, tracked)
        if shop:
            entry["shop"] = shop
    return entry


def write_entry(args, root, records, intake_ids):
    with closing(load_events(records, write=True)) as database:
        database.execute(SCHEMA)
        database.execute("BEGIN IMMEDIATE")
        events = all_events(database)
        view, latest = current_view(root, events)
        entry = make_entry(args, root, intake_ids, events, view, latest)
        prior = latest.get(args.stage)
        if prior and all(prior.get(key) == value for key, value in entry.items()):
            print(f"Already recorded {args.stage} revision {prior['revision']}.")
            return
        changed = compare_artifacts(root, entry.get("tracked", {}), {})
        if changed:
            raise PipelineError(f"Evidence changed during recording: {changed}. Retry with stable files.")
        recorded = datetime.now(timezone.utc).isoformat(timespec="seconds")
        cursor = database.execute("INSERT INTO events (recorded, stage, entry) VALUES (?, ?, ?)",
                                  (recorded, args.stage, stable_json(entry)))
        database.execute("COMMIT")
        print(f"Recorded {args.stage} revision {cursor.lastrowid} ({entry['result']}).")


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, help="Existing game directory")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("next", help="Show the next required action (the default)")
    status = commands.add_parser("status", help="Show stages, revisions, and current evidence")
    status.add_argument("--json", action="store_true")
    history = commands.add_parser("history", help="Show the append-only evidence history")
    history.add_argument("--json", action="store_true")
    record = commands.add_parser("record", aliases=["accept"], help="Record and evaluate stage evidence")
    record.add_argument("stage", choices=STAGES)
    record.add_argument("--evidence", required=True, help="Project-relative evidence JSON")
    record.add_argument("--artifact", action="append", default=[], help="Project-relative file or folder (repeatable)")
    record.add_argument("--for-build", type=int, help="Current build revision observed in the evidence")
    skip = commands.add_parser("skip", help="Record why optional production work is outside scope")
    skip.add_argument("stage", choices=("production",))
    skip.add_argument("--reason", required=True)
    rework = commands.add_parser("rework", help="Reopen a stage and make dependent evidence stale")
    rework.add_argument("stage", choices=STAGES)
    rework.add_argument("--reason", required=True)
    return parser.parse_args(argv)


def main(argv=None):
    args = arguments(argv)
    try:
        root, records, intake_ids = load_project(args.project)
        if args.command in {"record", "accept", "skip", "rework"}:
            write_entry(args, root, records, intake_ids)
        else:
            database = load_events(records)
            if database is None:
                events = []
            else:
                with closing(database):
                    events = all_events(database)
            if args.command == "history":
                if args.json:
                    print(json.dumps(events, ensure_ascii=False, indent=2))
                else:
                    for event in events:
                        print(f"{event['revision']} {event['stage']} {event['result']} [{event['recorded']}]"
                              f"  {event['summary']}")
            else:
                view, _ = current_view(root, events)
                print_status(root, events, view, output_json=getattr(args, "json", False),
                             next_only=args.command in {None, "next"})
    except (OSError, ValueError, RuntimeError, sqlite3.Error, StudioError) as error:
        print(f"Pipeline: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
