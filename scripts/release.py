#!/usr/bin/env python3
"""Check the evidence for one local Roblox place and its proposed public listing."""
import argparse
from contextlib import closing
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

if __package__:
    from . import pipeline, places, policy_sources, studio
    from .monetization import draft_for_idea, validate_draft
else:
    import pipeline
    import places
    import policy_sources
    import studio
    from monetization import draft_for_idea, validate_draft


DOC = "https://create.roblox.com/docs/"
SUPPORT = "https://en.help.roblox.com/hc/en-us/articles/"
PUBLISH = DOC + "production/publishing/publish-games-and-places"
AUDIENCES = DOC + "production/publishing/kids-and-select"
RATINGS = DOC + "production/promotion/content-ratings"
STANDARDS = "https://about.roblox.com/community-standards"
TERMS = SUPPORT + "115004647846-Roblox-Terms-of-Use"
ASSETS = DOC + "projects/assets"
RANDOM = DOC + "production/monetization/paid-random-items"
RULES = {
    "terms-and-community": (TERMS, STANDARDS, SUPPORT + "52986395990932-Roblox-Terms-of-Use-for-"
                            "the-European-Economic-Area-the-United-Kingdom-and-Switzerland"),
    "publishing-eligibility": (PUBLISH, AUDIENCES),
    "ratings": (RATINGS,),
    "listing": (PUBLISH, STANDARDS),
    "place-inspection": (STANDARDS,),
    "asset-rights": (ASSETS, ASSETS + "/toolbox", TERMS),
    "privacy-and-regions": (SUPPORT + "115004630823-Roblox-Privacy-and-Cookie-Policy",
                           SUPPORT + "41116913453844-Regional-Restrictions-on-Features-and-Content"),
    "feature-discovery": (TERMS, RATINGS),
    "under-16-evaluation": (AUDIENCES, RATINGS),
    "age-restricted-content": (SUPPORT + "15869919570708-Age-Restricted-Content-on-Roblox",),
    "communication": (DOC + "chat/guidelines",),
    "advertising": (SUPPORT + "13722260778260-Advertising-Standards",),
    "commerce": (DOC + "production/monetization",),
    "paid-random-or-trading": (RANDOM,),
}
CONDITIONAL = {"under-16-evaluation", "age-restricted-content", "communication", "advertising",
               "commerce", "paid-random-or-trading"}
SIGNALS = {
    "commerce": r"\b(?:MarketplaceService|ProcessReceipt|PromptProductPurchase|PromptGamePassPurchase)\b",
    "paid-random-or-trading": r"\b(?:ArePaidRandomItemsRestricted|IsPaidItemTradingAllowed)\b",
    "advertising": r"\b(?:AdService|AdPortal|AreAdsAllowed)\b",
    "communication": r"\b(?:TextChatService|TextService|VoiceChatService)\b",
}
REVIEW = "game-forge/release-review.json"
META = "game-forge/release-metadata.json"
CATALOG = "game-forge/monetization.json"
INVENTORY = "game-forge/assets.csv"
QA = tuple(key for key in pipeline.STAGES if key != "production")
ERRORS = (OSError, ValueError, RuntimeError, sqlite3.Error, ET.ParseError, studio.StudioError)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def strings(value, field):
    if not isinstance(value, list) or not all(text(entry) for entry in value):
        raise ValueError(f"{field} needs an array of nonempty strings.")
    return value


def read_json(root, relative, digests=None):
    path = pipeline.local_path(root, relative)
    digest, raw, _ = pipeline.read_file(path, retain=True)
    if digests is not None:
        digests[relative] = digest
    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=pipeline.json_pairs)
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {relative}.")
    return data


def json_bytes(data):
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def assessment():
    return {"result": "pending", "reviewer": "", "observation": "", "evidence": []}


def initialize(root, place):
    path = pipeline.local_path(root, place)
    if path.suffix.lower() not in pipeline.PLACE_SUFFIXES:
        raise ValueError("Choose the saved project-relative .rbxl or .rbxlx file.")
    place_hash = pipeline.read_file(path)[0]
    metadata = {"owner": "", "universe_id": "", "place_id": "", "audience": "", "rating": "",
                "regions": [], "name": "", "description": "", "listing_media": [], "asset_keys": [],
                "offers": []}
    review = {"place": place, "place_sha256": place_hash, "policy_read_on": "",
              "rules": {key: assessment() for key in RULES}, "additional_rules": {}, "supporting_files": []}
    for relative, value in ((META, metadata), (REVIEW, review)):
        if places.new_file(root / relative, json_bytes(value)):
            print("Created", relative)
        else:
            read_json(root, relative)
    if read_json(root, REVIEW).get("place") != place:
        raise ValueError(f"Existing {REVIEW} names a different place. Preserve it and start a new review.")
    print("Complete the proposed listing and review. Run refresh, then check --json.")


def custom_rules(review):
    extra = review.get("additional_rules")
    if not isinstance(extra, dict):
        raise ValueError("additional_rules must be an object keyed by feature.")
    for key, entry in extra.items():
        if not text(key) or key in RULES or not isinstance(entry, dict):
            raise ValueError("Additional rules need distinct feature names and review objects.")
        sources = strings(entry.get("sources"), f"{key}.sources")
        if not sources:
            raise ValueError(f"Add the official policy URL for {key}.")
        for url in sources:
            if not policy_sources.allowed(url):
                raise ValueError(f"Use a specific official Roblox source for {key}.")
    return extra


def sources_for(review, metadata):
    # Include the optional rules when checking applicability as well.
    urls = {url for links in RULES.values() for url in links}
    offers = metadata.get("offers")
    if not isinstance(offers, list) or not all(isinstance(offer, dict) for offer in offers):
        raise ValueError("List actual offers in the release metadata before refreshing policy sources.")
    for key, page in (("pass", "passes"), ("developer_product", "developer-products")):
        if any(offer.get("kind") == key for offer in offers):
            urls.update({DOC + "production/monetization/" + page, DOC + "production/monetization/regional-pricing"})
    for entry in custom_rules(review).values():
        urls.update(entry["sources"])
    return urls


def required_source_urls(root):
    return sources_for(read_json(root, REVIEW), read_json(root, META))


ASSET_URI = re.compile(
    r"(?:rbxassetid://|https?://(?:www[.])?roblox[.]com/asset/?[?]id=|"
    r"https?://assetdelivery[.]roblox[.]com/v1/asset/?[?]id=)([1-9][0-9]*)", re.I
)


def inspect_place(path):
    signals = set()
    ids = set()
    scripts = 0
    script_ids = set()
    if path.suffix.lower() == ".rbxl":
        with path.open("rb") as file:
            if file.read(14) != b"<roblox!\x89\xff\r\n\x1a\n":
                raise ValueError("Invalid binary Roblox place header. Save the candidate again from Studio.")
        return {"format": "binary; Studio inspection required", "scripts": None, "signals": [], "asset_ids": [], "script_asset_ids": []}
    if path.suffix.lower() != ".rbxlx":
        raise ValueError("The review must identify one .rbxl or .rbxlx place.")
    with path.open("rb") as stream:
        events = iter(ET.iterparse(stream, events=("start", "end")))
        if next(events)[1].tag != "roblox":
            raise ValueError("Expected a Roblox XML place.")
        for event, element in events:
            if event != "end":
                continue
            value = element.text or ""
            if element.tag in {"ProtectedString", "string"} and element.get("name") == "Source":
                scripts += 1
                script_ids.update(ASSET_URI.findall(value))
                signals.update(key for key, pattern in SIGNALS.items() if re.search(pattern, value))
            if element.tag in {"url", "uri"}:
                match = ASSET_URI.match(value.strip())
                if match:
                    ids.add(match[1])
            element.clear()
    return {"format": "XML", "scripts": scripts, "signals": sorted(signals), "asset_ids": sorted(ids),
            "script_asset_ids": sorted(script_ids)}


def numbered(value):
    return isinstance(value, str) and bool(re.fullmatch("[1-9][0-9]*", value))


def metadata_rules(meta, problems):
    for field in ("owner", "name", "description"):
        if not text(meta.get(field)):
            problems.append(f"Record the actual listing {field} in {META}.")
    for field in ("universe_id", "place_id"):
        if not numbered(meta.get(field)):
            problems.append(f"Record the dashboard {field} as a positive numeric string in {META}.")
    audience, rating = meta.get("audience"), meta.get("rating")
    allowed = {"kids": ("minimal", "mild"), "select": ("minimal", "mild", "moderate"),
               "16+": ("minimal", "mild", "moderate", "content-may-vary"),
               "18+": ("restricted",)}
    if not isinstance(audience, str) or rating not in allowed.get(audience, ()):
        problems.append("Choose the broadest target audience and a compatible dashboard rating (see release guide).")
    if not strings(meta.get("regions"), "regions"):
        problems.append("Record the actual distribution regions or 'all available' for regional review.")
    offers = meta.get("offers")
    if not isinstance(offers, list):
        raise ValueError("Metadata offers must list the purchase surfaces actually shipping.")
    required = set(RULES) - CONDITIONAL
    if audience in ("kids", "select"):
        required.add("under-16-evaluation")
    if rating == "restricted":
        required.add("age-restricted-content")
    seen = set()
    for offer in offers:
        if not isinstance(offer, dict) or not all(text(offer.get(k)) for k in ("kind", "name", "benefit")):
            raise ValueError("Each actual offer needs kind, name, benefit and its dashboard identifiers.")
        key = (offer["kind"], offer.get("product_id"))
        valid_id = numbered(key[1]) if key[0] in ("pass", "developer_product") else text(key[1])
        if not valid_id or key in seen or offer.get("universe_id") != meta.get("universe_id"):
            problems.append(f"Check product ID, uniqueness and owning universe for {offer['name']}.")
        else:
            seen.add(key)
        for field in ("paid_random", "paid_item_trading"):
            if type(offer.get(field)) is not bool:
                problems.append(f"Declare {field} true or false for {offer['name']}.")
            elif offer[field]:
                required.add("paid-random-or-trading")
    if offers:
        required.add("commerce")
    return required


UNRESOLVED = {"", "unknown", "pending", "tbd", "unverified", "denied", "blocked",
              "n/a", "none", "no", "false", "not authorized", "not verified", "not required"}


def audit_inventory(root, meta, observed, review, problems):
    header = studio.inventory_header()
    rows = [dict(zip(header, row)) for row in studio.read_inventory(pipeline.local_path(root, INVENTORY), header)]
    keys = set(strings(meta.get("asset_keys"), "asset_keys"))
    indexed = {row["asset_key"] for row in rows}
    for key in sorted(keys - indexed):
        problems.append(f"Listing references missing asset inventory entry {key}.")
    excluded = review.get("unused_script_asset_ids", {})
    if not isinstance(excluded, dict) or any(not numbered(key) or not text(reason) for key, reason in excluded.items()):
        raise ValueError("unused_script_asset_ids must map literal script IDs to inspected reasons for exclusion.")
    detected = set(observed["asset_ids"]) | (set(observed["script_asset_ids"]) - excluded.keys())
    recorded = {row["roblox_asset_id"].strip() for row in rows}
    local_sources = set()
    for asset_id in sorted(detected - recorded):
        problems.append(f"Place references rbxassetid://{asset_id}. Add it to {INVENTORY} and verify rights.")
    for row in rows:
        if (row["asset_key"] not in keys and row["roblox_asset_id"].strip() not in detected
                and not row["studio_target_path"].strip()
                and row["status"].strip().casefold() not in {"used", "in use", "shipping", "published"}):
            continue
        source = row["source_url_or_path"].strip()
        if source and not urlsplit(source).scheme and not Path(source).is_absolute():
            found = False
            for base in (root, root / studio.RECORDS):
                candidate = Path(os.path.normpath(base / source))
                if candidate.is_relative_to(root) and os.path.lexists(candidate) and not candidate.is_dir():
                    local_sources.add(candidate.relative_to(root).as_posix())
                    found = True
            if not found and (Path(source).suffix or row["source_kind"].strip().casefold() == "local file"):
                problems.append(f"Used asset {row['asset_key']} refers to missing local source {source}.")
        for field in ("creator", "source_url_or_path", "rights_basis", "rights_checked_at"):
            if row[field].strip().casefold() in UNRESOLVED:
                problems.append(f"Used asset {row['asset_key']} needs verified {field}.")
        try:
            if date.fromisoformat(row["rights_checked_at"]) > datetime.now(timezone.utc).date():
                raise ValueError
        except ValueError:
            problems.append(f"Record a valid rights check date (YYYY-MM-DD) for {row['asset_key']}.")
        permission = row["upload_authorized"].strip().casefold()
        reuse = permission == "not required" and row["notes"].strip().casefold() not in UNRESOLVED
        if permission not in {"yes", "approved", "authorized", "true"} and not reuse:
            problems.append(f"Resolve upload_authorized for used asset {row['asset_key']}. "
                            "Record verified permission, or 'not required' with the reason in notes.")
    return local_sources


def qa_snapshot(root, place, place_hash, problems):
    db = pipeline.load_events(root / studio.RECORDS)
    if db is None:
        events = []
    else:
        with closing(db):
            events = pipeline.all_events(db)
    view, latest = pipeline.current_view(root, events)
    for stage in QA:
        if view[stage]["status"] != "accepted":
            problems.append(f"Pipeline {stage} is {view[stage]['status']}. {view[stage].get('detail', '')}".rstrip())
    for stage in ("build", "reopen"):
        event = latest.get(stage, {})
        if event.get("tracked", {}).get(place) != place_hash:
            problems.append(f"Record {stage} with --artifact {place} for this exact file and rerun dependent QA.")
    for stage in ("playtest", "first-player", "reopen"):
        data = latest.get(stage, {}).get("data", {})
        if data:
            digest = data.get("place_sha256")
            location = data.get("place", "")
            names_file = isinstance(location, str) and Path(location).suffix.lower() in pipeline.PLACE_SUFFIXES
            if ((names_file or digest is None) and location != place) or (digest is not None and digest != place_hash):
                problems.append(f"Bind the actual {stage} run to this relative place path and correct any place_sha256.")
    if latest.get("reopen", {}).get("data", {}).get("mode") != "reopen":
        problems.append("Reopen the actual release place in Studio and record mode reopen.")
    revisions = {stage: view[stage]["revision"] for stage in QA}
    indexed = {stage: latest[stage] for stage in QA if stage in latest}
    return revisions, hashlib.sha256(pipeline.stable_json(indexed).encode("ascii")).hexdigest()


def binary_inventory(root, review, inspected, observed, problems):
    name = review.get("studio_inventory")
    if not text(name) or name in {review["place"], META, INVENTORY, REVIEW, CATALOG}:
        raise ValueError("Binary place: set studio_inventory to its project-relative Studio inventory JSON.")
    report = read_json(root, name, inspected)
    if report.get("place") != review["place"] or report.get("place_sha256") != inspected[review["place"]]:
        problems.append("The binary Studio inventory belongs to a different place or digest.")
    for field in ("inspector", "run_id", "script_observations", "feature_observations"):
        if not text(report.get(field)):
            problems.append(f"Binary Studio inventory needs {field}.")
    observed["asset_ids"] = strings(report.get("asset_ids"), "studio_inventory.asset_ids")
    if not all(numbered(value) for value in observed["asset_ids"]):
        problems.append("Use positive numeric asset ID strings in the binary Studio inventory.")
    observed["signals"] = strings(report.get("signals"), "studio_inventory.signals")
    if set(observed["signals"]) - SIGNALS.keys():
        problems.append("Use communication, advertising, commerce or paid-random-or-trading for binary signals.")
    return name


def receipt_path(root, digest):
    return root / studio.RECORDS / "release-attestations" / (digest + ".json")


def fingerprint(value):
    return hashlib.sha256(pipeline.stable_json(value).encode("ascii")).hexdigest()


def compare_inputs(root, prior, current):
    """Compare a specific saved local review. Never infer which version shipped."""
    if not isinstance(prior, str) or not re.fullmatch("[a-f0-9]{64}", prior):
        raise ValueError("Use the full lowercase SHA-256 of a previous review packet for --since.")
    path = receipt_path(root, prior).relative_to(root).as_posix()
    decision = read_json(root, path)
    before = decision.get("inputs")
    if (not isinstance(before, dict) or before.get("version") != 2
            or not isinstance(before.get("files"), dict) or set(before) != set(current)
            or decision.get("packet_sha256") != prior or fingerprint(before) != prior
            or not text(decision.get("reviewer")) or not text(decision.get("date"))):
        raise ValueError("The previous receipt is incomplete, altered or predates input comparisons. "
                         "Keep it and inspect the earlier evidence manually.")
    a, b = before["files"], current["files"]
    delta = {"since": prior, "added": sorted(b.keys() - a.keys()), "removed": sorted(a.keys() - b.keys()),
             "modified": sorted(key for key in a.keys() & b.keys() if a[key] != b[key])}
    for key in ("pipeline", "policy_sources", "rules"):
        delta[key] = ("unavailable" if current[key] is None else
                      "unchanged" if before[key] == current[key] else "changed")
    return delta


def check(root, *, reviewer=None, expected_digest=None, since=None):
    inspected = {}
    review = read_json(root, REVIEW, inspected)
    meta = read_json(root, META, inspected)
    problems = []
    today = datetime.now(timezone.utc).date().isoformat()
    required = metadata_rules(meta, problems)
    place = review.get("place")
    path = pipeline.local_path(root, place)
    place_hash = pipeline.read_file(path)[0]
    observed = inspect_place(path)
    if review.get("place_sha256") != place_hash:
        problems.append(f"The review belongs to another build. Reinspect the candidate and enter place_sha256 {place_hash}.")
    inspected.update({place: place_hash, INVENTORY: pipeline.read_file(pipeline.local_path(root, INVENTORY))[0]})
    track = {META, INVENTORY, place}
    if observed["scripts"] is None:
        track.add(binary_inventory(root, review, inspected, observed, problems))
    track.update(audit_inventory(root, meta, observed, review, problems))
    for name in ("brief.md", "requirements.json", "handoff.md", "playtests.md"):
        relative = studio.RECORDS + "/" + name
        if os.path.lexists(root / relative):
            track.add(relative)
    for field, data in (("listing_media", meta), ("supporting_files", review)):
        track.update(strings(data.get(field), field))
    free_only = False
    if os.path.lexists(root / studio.RECORDS / studio.INTAKE_FILE):
        intake = studio.project_paths(root)[2]
        if any(not isinstance(entry, dict) or not text(entry.get("criterion")) for entry in intake["requirements"]):
            raise ValueError("Frozen requirements need named criteria for release scope review.")
        free_only = draft_for_idea(intake["idea"], intake["requirements"])["status"] == "free_only"
    if os.path.lexists(root / CATALOG):
        draft = read_json(root, CATALOG, inspected)
        validate_draft(draft)
        free_only = free_only or draft.get("status") == "free_only"
        track.add(CATALOG)
    revisions, qa_digest = qa_snapshot(root, place, place_hash, problems)
    rules = review.get("rules")
    if not isinstance(rules, dict) or set(rules) != set(RULES):
        raise ValueError("Restore each built-in rule in the review. Put additional features in additional_rules.")
    if free_only and (meta["offers"] or (isinstance(rules["commerce"], dict)
                                         and rules["commerce"].get("result") == "reviewed")):
        problems.append("The free-only brief or draft conflicts with reviewed commerce or actual offers.")
    extra = custom_rules(review)
    required.update(extra)
    structural = {META, INVENTORY, CATALOG, place, REVIEW, studio.RECORDS + "/" + policy_sources.RECORD}
    for name, entry in {**rules, **extra}.items():
        if not isinstance(entry, dict):
            raise ValueError(f"Expected a review object for {name}.")
        result = entry.get("result")
        evidence = strings(entry.get("evidence"), f"{name}.evidence")
        if (result not in (("reviewed",) if name in required else ("reviewed", "absent"))
                or not text(entry.get("reviewer")) or not text(entry.get("observation")) or not evidence):
            problems.append(f"{name}: record applicability, reviewer, observation and local evidence.")
        if name in observed["signals"] and result == "absent" and not text(entry.get("signal_explanation")):
            problems.append(f"{name}: explain the detected script reference or review this feature as present.")
        if evidence and all(path in structural for path in evidence):
            problems.append(f"{name}: include a separate observation, test or rights record.")
        track.update(evidence)
    if review.get("policy_read_on") != today:
        problems.append(f"Reread the live official sources and record today's UTC date ({today}) in policy_read_on.")
    if REVIEW in track:
        raise ValueError("Use independent evidence files, not the checklist itself.")
    files = {}
    for name in sorted(track | {REVIEW}):
        try:
            file = pipeline.local_path(root, name)
            files[name] = pipeline.read_file(file)[0]
        except (OSError, ValueError, RuntimeError) as error:
            problems.append(f"Missing or unreadable release input {name}: {error}")
    for name, digest in inspected.items():
        if files.get(name) != digest:
            problems.append(f"{name} changed during inspection. Retry on stable saved files.")
    try:
        policies = policy_sources.verify_reviewed_sources(root, sources_for(review, meta), today)
    except (OSError, ValueError) as error:
        policies = None
        problems.append(f"Policy sources: {error}")
    # The checklist and listing are already hashed in files. Retain only relative
    # file names and fingerprints, without duplicating observations or asset data.
    packet = {"version": 2, "files": files, "pipeline": qa_digest,
              "policy_sources": policies, "rules": fingerprint(RULES)}
    digest = fingerprint(packet)
    changes = compare_inputs(root, since, packet) if since is not None else None
    receipt = receipt_path(root, digest)
    if reviewer is not None and not problems:
        if digest != expected_digest or not text(reviewer):
            problems.append("Attestation requires the matching packet digest and the reviewer's name.")
        else:
            data = json_bytes({"packet_sha256": digest, "reviewer": reviewer, "date": today, "inputs": packet})
            if len(data) > pipeline.EVIDENCE_LIMIT:
                raise ValueError("The review receipt exceeds the evidence reader limit. Group related records.")
            places.owned_dir(receipt.parent, create=True)
            places.new_file(receipt, data)
    if not problems:
        if os.path.lexists(receipt):
            decision = read_json(root, receipt.relative_to(root).as_posix())
            if (decision.get("packet_sha256") != digest or decision.get("date") != today
                    or decision.get("inputs") != packet or not text(decision.get("reviewer"))):
                problems.append("Invalid packet attestation. Preserve the record and repeat review.")
        else:
            problems.append("Review these exact inputs, then run attest --for " + digest + " --reviewer NAME.")
    return {"status": "blocked" if problems else "local-review-current", "issues": problems,
            "packet_sha256": digest, "place": place, "place_sha256": place_hash,
            "inspection": observed, "pipeline_revisions": revisions, "files": files, "policy_sources": policies,
            **({"changes": changes} if changes is not None else {})}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="Create review and listing templates without overwriting edits")
    init.add_argument("--place", required=True, help="Project-relative candidate .rbxl or .rbxlx")
    for command, help_text in (("refresh", "Fetch current official policies"),
                               ("check", "Check local evidence against today's saved policy observations"),
                               ("preflight", "Refresh official policies and check the public handoff")):
        action = sub.add_parser(command, help=help_text)
        action.add_argument("--json", action="store_true")
        if command in {"check", "preflight"}:
            action.add_argument("--since", help="Compare with a specific previous local review packet SHA-256")
    attest = sub.add_parser("attest", help="Record a named review of an exact complete packet")
    attest.add_argument("--for", dest="expected_digest", required=True, help="Reviewed packet SHA-256")
    attest.add_argument("--reviewer", required=True)
    attest.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        root, _, _ = pipeline.load_project(args.project)
        if args.command == "init":
            initialize(root, args.place)
            return 0
        if args.command in {"refresh", "preflight"}:
            refreshed = policy_sources.refresh_sources(root, required_source_urls(root))
            if args.command == "refresh":
                print(json.dumps(refreshed, indent=2))
                return 0
        result = check(root, reviewer=getattr(args, "reviewer", None),
                       expected_digest=getattr(args, "expected_digest", None), since=getattr(args, "since", None))
        if args.command == "preflight":
            result["policy_changes"] = {key: refreshed[key] for key in ("added", "removed", "changed")}
    except ERRORS as error:
        result = {"status": "blocked", "issues": [str(error)]}
    if getattr(args, "json", False):
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(result["status"])
        if "changes" in result:
            delta = result["changes"]
            print("Changes since local review", delta["since"])
            for key in ("added", "modified", "removed"):
                for path in delta[key]:
                    print(key, path)
            for key in ("pipeline", "policy_sources", "rules"):
                print(key, delta[key])
        for kind, urls in result.get("policy_changes", {}).items():
            for url in urls:
                print(f"Policy {kind}: {url}")
        for issue in result["issues"]:
            print("-", issue)
        if "packet_sha256" in result:
            print("Packet SHA-256:", result["packet_sha256"])
        if result["status"] == "local-review-current":
            print("Present the exact candidate and listing to the owner for a separate public-release decision.")
    return 0 if result["status"] == "local-review-current" else 1


if __name__ == "__main__":
    sys.exit(main())
