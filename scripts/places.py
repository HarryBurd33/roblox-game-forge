"""Compose an identity-marked local Studio place from editable game source."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from uuid import uuid4
import xml.etree.ElementTree as ET


def new_file(path, payload):
    """Publish complete bytes exactly once, preserving a winning concurrent writer."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        staged = Path(tmp.name)
        try:
            tmp.write(payload)
        except BaseException:
            tmp.close()
            staged.unlink()
            raise
    try:
        try:
            os.link(staged, path)
        except FileExistsError:
            return False
        return True
    finally:
        staged.unlink()


def owned_dir(path, create=False):
    if create:
        path.mkdir(exist_ok=True)
    if not path.is_dir() or path.is_symlink() or path != path.resolve():
        raise ValueError(f"Expected a regular project directory: {path}")
    return path


def identity(records):
    path = records / "place-id.txt"
    if not path.exists():
        new_file(path, (uuid4().hex + "\n").encode("ascii"))
    if path.is_symlink() or not path.is_file():
        raise ValueError("The place identity must be a regular file.")
    marker = path.read_text(encoding="ascii").strip()
    if not re.fullmatch("[0-9a-f]{32}", marker):
        raise ValueError("The saved Forge place identity is invalid.")
    return "ForgeProject_" + marker


def item(parent, cls, name):
    node = ET.SubElement(parent, "Item", {"class": cls})
    props = ET.SubElement(node, "Properties")
    ET.SubElement(props, "string", name="Name").text = name
    return node, props


def floor(workspace):
    _, props = item(workspace, "SpawnLocation", "ForgeSpawn")
    for prop, key, val in [("bool", "Anchored", "true"), ("bool", "Neutral", "true"),
                           ("int", "Duration", "0"), ("token", "TopSurface", "0")]:
        ET.SubElement(props, prop, name=key).text = val
    size = ET.SubElement(props, "Vector3", name="size")
    for key, val in zip("XYZ", ("96", "1", "96")):
        ET.SubElement(size, key).text = val


def instance_name(path):
    name = path.name
    if path.is_file() and name.endswith(".luau"):
        name = name[:-5]
        for suffix in (".server", ".client"):
            if name.endswith(suffix):
                return name[:-len(suffix)]
    return name


def embed(folder, parent, side):
    count = 0
    used = set()
    for path in sorted(folder.iterdir()):
        if path.name.startswith("."):
            continue
        if path.is_symlink():
            raise ValueError(f"Linked sources are unsupported: {path.name}")
        if path.is_dir():
            cls, name = "Folder", path.name
        elif path.is_file() and path.name.endswith(".luau"):
            name = instance_name(path)
            cls = "ModuleScript"
            for context, kind in (("server", "Script"), ("client", "LocalScript")):
                if path.name.endswith(f".{context}.luau"):
                    if context != side:
                        raise ValueError(f"{path.name} belongs under src/{context}")
                    cls = kind
                    break
        else:
            continue
        if not name or name.casefold() in used:
            raise ValueError(f"Duplicate or empty Studio instance name in {folder}: {name!r}")
        used.add(name.casefold())
        node, props = item(parent, cls, name)
        if cls == "Folder":
            count += embed(path, node, side)
        else:
            code = path.read_text(encoding="utf-8")
            if any(ord(c) < 32 and c not in "\r\n\t" for c in code):
                raise ValueError(f"Unsupported XML control character in {path.name}")
            ET.SubElement(props, "ProtectedString", name="Source").text = code
            count += 1
    return count


def kit_folders(src):
    root = src / "kits"
    if not os.path.lexists(root):
        return []
    folders = []
    for folder in sorted(owned_dir(root).iterdir()):
        if folder.name.startswith("."):
            continue
        if folder.is_symlink():
            raise ValueError(f"Linked kit sources are unsupported: {folder.name}")
        if folder.is_dir():
            folders.append(owned_dir(folder))
    return folders


def embed_kits(folders, parent, side):
    used = {el.text.casefold() for el in parent.findall("./Item/Properties/string[@name='Name']") if el.text}
    scripts = 0
    for folder in folders:
        code = folder / side
        if not os.path.lexists(code):
            continue
        owned_dir(code)
        key = folder.name.casefold()
        if key in used:
            raise ValueError(f"src/{side} already uses the kit name {folder.name}.")
        used.add(key)
        destination, _ = item(parent, "Folder", folder.name)
        scripts += embed(code, destination, side)
    return scripts


def offer_catalog_source(offers):
    catalog = json.dumps(offers, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    delimiter = "="
    while "]" + delimiter + "]" in catalog:
        delimiter += "="
    return 'return game:GetService("HttpService"):JSONDecode([' + delimiter + '[' + catalog + ']' + delimiter + '])'


def embed_offer_shop(parent, side, offers):
    # Inject into the generated place only. User-authored files remain editable and independent.
    if not offers or side == "shared":
        return 0
    namespace = "ForgeOfferShop"
    for name in parent.findall("./Item/Properties/string[@name='Name']"):
        if name.text and name.text.casefold() == namespace.casefold():
            raise ValueError(f"src/{side}/{namespace} collides with the generated Studio shop.")
    folder, _ = item(parent, "Folder", namespace)
    kit = Path(__file__).resolve().parents[1] / "kits" / namespace
    filename, kind, name = ("Shop.client.luau", "LocalScript", "Shop") if side == "client" else (
        "ShopService.server.luau", "Script", "ShopService")
    _, props = item(folder, kind, name)
    ET.SubElement(props, "ProtectedString", name="Source").text = (kit / filename).read_text(encoding="utf-8")
    if side == "client":
        return 1
    _, props = item(folder, "ModuleScript", "OfferCatalog")
    ET.SubElement(props, "ProtectedString", name="Source").text = offer_catalog_source(offers)
    return 2


def compose(project, records, *, shop_offers=None):
    if shop_offers is None:
        shop_offers = []
        if os.path.lexists(records / "requirements.json"):
            if __package__:
                from . import studio
            else:
                import studio
            project, records, intake = studio.project_paths(project)
            shop_offers = studio.selected_shop_offers(records, intake)
    marker = identity(records)
    root = ET.Element("roblox", version="4")
    workspace, _ = item(root, "Workspace", "Workspace")
    _, revision = item(workspace, "StringValue", marker)
    floor(workspace)
    src = owned_dir(project / "src")
    packages = kit_folders(src)
    player, _ = item(root, "StarterPlayer", "StarterPlayer")
    destinations = [("server", root, "ServerScriptService"),
                    ("shared", root, "ReplicatedStorage"), ("client", player, "StarterPlayerScripts")]
    scripts = 0
    shop_scripts = 0
    for side, parent, service in destinations:
        node, _ = item(parent, service, service)
        scripts += embed(owned_dir(src / side, create=True), node, side)
        scripts += embed_kits(packages, node, side)
        shop_scripts += embed_offer_shop(node, side, shop_offers)
    ET.indent(root)
    revision_id = hashlib.sha256(ET.tostring(root, encoding="utf-8")).hexdigest()[:20]
    ET.SubElement(revision, "string", name="Value").text = revision_id
    data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    builds = owned_dir(project / "builds", create=True)
    path = builds / f"Forge-{revision_id}.rbxlx"
    if not new_file(path, data):
        if path.is_symlink() or not path.is_file() or path.read_bytes() != data:
            raise ValueError(f"Studio or another writer changed {path.name}. Preserve that edit. "
                             "Use a new source revision or save the edited place under another name.")
    return {"place": str(path), "marker": marker, "revision": revision_id, "scripts": scripts,
            "shop_scripts": shop_scripts, "shop_offers": [offer["id"] for offer in shop_offers]}


def open_place(path):
    if sys.platform == "darwin":
        # Finder-style file URLs can launch only the Studio start page. Pass the
        # native local-place argument to a new instance so paths with spaces survive.
        candidates = [Path("/Applications/RobloxStudio.app"), Path.home() / "Applications/RobloxStudio.app"]
        app = next((p for p in candidates if p.is_dir()), "RobloxStudio")
        subprocess.run(["/usr/bin/open", "-na", str(app), "--args",
                        "-localPlaceFile", str(path), "-task", "EditFile"], check=True)
    elif os.name == "nt":
        os.startfile(str(path))
    else:
        raise ValueError(f"Open the generated place on a supported Studio computer: {path}")


def request_open(records, path, reopen=False):
    """Deduplicate launch requests; only the Studio bridge proves that a file opened."""
    receipts = owned_dir(records / "open-requests", create=True)
    key = hashlib.sha256(str(path).encode("utf-8")).hexdigest()
    receipt = receipts / key
    created = new_file(receipt, (Path(path).name + "\n").encode("utf-8"))
    if receipt.is_symlink() or not receipt.is_file():
        raise ValueError("Invalid local Studio launch receipt.")
    if not created and not reopen:
        return False
    try:
        open_place(path)
    except (OSError, ValueError, subprocess.CalledProcessError):
        if created:
            receipt.unlink(missing_ok=True)
        raise
    return True


def stage_place(project, source):
    """Copy an existing local place into an isolated editing directory; preserve later edits."""
    source = Path(source).expanduser()
    if source.is_symlink() or not source.is_file() or source.suffix.lower() not in {".rbxl", ".rbxlx"}:
        raise ValueError("Choose an existing regular .rbxl or .rbxlx local place.")
    work = owned_dir(project / "staging", create=True)
    source = source.resolve()
    if work in source.parents:
        raise ValueError("Select the original local place outside this project's staging directory.")
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        snapshot = Path(tmp) / "original"
        digest = hashlib.sha256()
        initial = source.stat()
        with source.open("rb") as src, snapshot.open("xb") as dest:
            before = os.fstat(src.fileno())
            if not os.path.samestat(initial, before):
                raise ValueError("The original changed while opening it. Retry after the save.")
            for chunk in iter(lambda: src.read(1024 * 1024), b""):
                dest.write(chunk)
                digest.update(chunk)
            after = os.fstat(src.fileno())
            current = source.stat()
            if any(not os.path.samestat(first, last) or first.st_mtime_ns != last.st_mtime_ns
                   or first.st_size != last.st_size for first, last in ((before, after), (initial, current))):
                raise ValueError("The original changed during staging. Finish the active save and retry.")
        if not snapshot.stat().st_size:
            raise ValueError("The selected place is empty.")
        source_hash = digest.hexdigest()
        directory = owned_dir(work / source_hash, create=True)
        # Source snapshots may be large. Hard-link the completed bytes without replacing
        # concurrent writes. The editable copy has its own inode.
        original = directory / ("original" + source.suffix.lower())
        if not original.exists():
            try:
                os.link(snapshot, original)
            except FileExistsError:
                pass
        snapshot.unlink()
        if original.is_symlink() or not original.is_file() or original.stat().st_nlink != 1:
            raise ValueError("Staging snapshot is not a regular file.")
        check = hashlib.sha256()
        with original.open("rb") as saved:
            for chunk in iter(lambda: saved.read(1024 * 1024), b""):
                check.update(chunk)
        if check.hexdigest() != source_hash:
            raise ValueError("The staged original was changed. Preserve it and choose a new staging project.")
        editable = directory / ("Stage-" + source_hash[:16] + source.suffix.lower())
        if not editable.exists():
            copy = Path(tmp) / "editable"
            shutil.copyfile(original, copy)
            try:
                os.link(copy, editable)
            except FileExistsError:
                pass
            copy.unlink()
        if (editable.is_symlink() or not editable.is_file() or editable.stat().st_nlink != 1
                or os.path.samefile(original, editable) or os.path.samefile(source, editable)):
            raise ValueError("The editing copy must be a separate regular file.")
    return {"place": str(editable), "original_snapshot": str(original), "source_sha256": source_hash}
