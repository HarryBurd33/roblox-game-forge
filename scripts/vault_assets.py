"""Find local Roblox vault art and sounds with their own pack evidence."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit


if __package__:
    from .places import new_file, owned_dir
else:
    from places import new_file, owned_dir


LOCATOR = Path(__file__).resolve().parents[1] / ".forge" / "vault-source.json"
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
FORMATS = {".glb": "model", ".gltf": "model", ".fbx": "model", ".png": "image",
           ".jpg": "image", ".svg": "image", ".ogg": "audio", ".hdr": "environment"}


def vault_root(folder):
    root = Path(folder).expanduser().resolve(strict=True)
    if not (root / "13 Assets").is_dir():
        root = root / "Adam Does Roblox Vault"
    assets = root / "13 Assets"
    if not assets.is_dir() or assets.resolve() != assets:
        raise ValueError("Choose the extracted vault or its containing folder.")
    return root


def regular(path):
    return path.is_file() and not path.is_symlink() and path.resolve() == path


def read_note(path):
    if not regular(path) or path.stat().st_size > 1024 * 1024:
        return ""
    return path.read_text(encoding="utf-8-sig", errors="replace")


def linked_vault():
    record = read_note(LOCATOR)
    if record:
        value = json.loads(record)
        if isinstance(value, dict) and isinstance(value.get("vault"), str):
            return value["vault"]
    raise ValueError("Provide --vault or link an extracted vault to this checkout first.")


def link_vault(root):
    owned_dir(LOCATOR.parent, create=True)
    if not new_file(LOCATOR, json.dumps({"vault": str(root)}).encode("utf-8")):
        if linked_vault() != str(root):
            raise ValueError("A different vault is already linked. Use --vault for this run or update .forge/vault-source.json.")
    return {"linked": True, "vault": str(root)}


def packs(root):
    assets = root / "13 Assets"
    for folder, author in (("Kenney", "Kenney"), ("Icons", "RhosGFX")):
        provider = assets / folder
        if not provider.is_dir() or provider.resolve() != provider:
            continue
        for pack in sorted(provider.iterdir()):
            if pack.is_symlink() or not pack.is_dir():
                continue
            licenses = [f for f in pack.iterdir() if f.name.casefold() == "license.txt"]
            if len(licenses) != 1:
                continue
            evidence = licenses[0]
            note = read_note(evidence).casefold()
            if (author.casefold() in note and "cc0" in note
                    and "creativecommons.org/publicdomain/zero/1.0" in note):
                yield pack, author, [evidence], pack.relative_to(root).as_posix()
    provider = assets / "Poly Haven"
    manifest = provider / "polyhaven_manifest.json"
    license_file = root / "LICENSE.md"
    scoped_license = any("13 assets/poly haven" in line and "cc0" in line
                         for line in read_note(license_file).casefold().splitlines())
    if scoped_license and regular(manifest):
        rows = json.loads(read_note(manifest))
        if not isinstance(rows, list):
            raise ValueError("The local Poly Haven manifest must be a list.")
        for row in rows:
            if not isinstance(row, dict):
                continue
            slug, kind, authors = row.get("slug"), row.get("type"), row.get("authors")
            if (not isinstance(slug, str) or not re.fullmatch("[A-Za-z0-9_-]+", slug)
                    or kind not in ("textures", "models", "hdris") or not isinstance(authors, list)
                    or not authors or not all(isinstance(a, str) and a.strip() for a in authors)
                    or row.get("url") != "https://polyhaven.com/a/" + slug):
                continue
            pack = provider / kind.title() / slug
            if pack.is_dir() and pack.resolve() == pack:
                yield pack, ", ".join(authors), [license_file, manifest], row["url"]


def candidates(root):
    for pack, author, evidence, url in packs(root):
        for base, folders, files in os.walk(pack, followlinks=False):
            directory = Path(base)
            folders[:] = sorted(name for name in folders if not (directory / name).is_symlink())
            for name in sorted(files):
                path = directory / name
                kind = FORMATS.get(path.suffix.lower())
                if not kind or path.stem.casefold().startswith(("preview", "sample sheet")) or not regular(path):
                    continue
                yield {"path": path.relative_to(root).as_posix(), "kind": kind, "creator": author,
                       "pack": pack.name, "pack_path": pack.relative_to(root).as_posix(),
                       "source": url, "license": "CC0-1.0",
                       "license_url": CC0, "evidence": [e.relative_to(root).as_posix() for e in evidence]}


def search(root, query, kind, limit):
    words = query.casefold().split()
    if not words or not 1 <= limit <= 100:
        raise ValueError("Supply a search phrase and a limit between 1 and 100.")
    hits = []
    for item in candidates(root):
        if kind and item["kind"] != kind:
            continue
        path = Path(item["path"])
        full = (item["path"] + " " + item["creator"]).casefold()
        if all(word in full for word in words):
            score = sum(word in path.stem.casefold() for word in words)
            hits.append((-score, item["path"].casefold(), item))
    return [item for _, _, item in sorted(hits, key=lambda hit: hit[:2])[:limit]]


def fingerprint(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def model_dependencies(root, item):
    model = root / item["path"]
    if model.suffix.casefold() != ".gltf":
        return []
    pack = root / item["pack_path"]
    model_data = json.loads(model.read_text(encoding="utf-8-sig"))
    if not isinstance(model_data, dict):
        raise ValueError("Expected a glTF JSON object.")
    dependencies = set()
    for group in ("buffers", "images"):
        entries = model_data.get(group, [])
        if not isinstance(entries, list):
            raise ValueError(f"Invalid glTF {group} list.")
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError(f"Invalid glTF {group} entry.")
            uri = entry.get("uri")
            if uri is None or (isinstance(uri, str) and uri.startswith("data:")):
                continue
            if not isinstance(uri, str):
                raise ValueError("Invalid glTF resource URI.")
            address = urlsplit(uri)
            rel = unquote(address.path)
            if address.scheme or address.netloc or address.query or address.fragment or "\\" in rel or Path(rel).is_absolute():
                raise ValueError("Expected glTF resources stored inside the asset pack.")
            dep = model.parent / rel
            if not regular(dep) or pack not in dep.resolve().parents:
                raise ValueError("The glTF references a missing or unverified local resource.")
            dependencies.add(dep.relative_to(root).as_posix())
    return sorted(dependencies)


def describe(root, relative):
    for item in candidates(root):
        if item["path"] == relative:
            dependencies = model_dependencies(root, item)
            paths = [relative, *dependencies, *item["evidence"]]
            return {**item, "dependencies": dependencies,
                    "sha256": {name: fingerprint(root / name) for name in paths}}
    raise ValueError("No eligible asset matches that exact vault-relative path.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vault", default=os.getenv("ROBLOX_FORGE_VAULT"),
                        help="Extracted vault or its containing folder (also ROBLOX_FORGE_VAULT)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("link", help="Remember the provided vault locally in this checkout")
    find = commands.add_parser("search", help="Search filenames, packs and creators")
    find.add_argument("query")
    find.add_argument("--kind", choices=sorted(set(FORMATS.values())))
    find.add_argument("--limit", type=int, default=8)
    commands.add_parser("describe", help="Print local source and license fingerprints").add_argument("path")
    args = parser.parse_args(argv)
    try:
        root = vault_root(args.vault or linked_vault())
        if args.command == "link":
            result = link_vault(root)
        elif args.command == "search":
            result = search(root, args.query, args.kind, args.limit)
        else:
            result = describe(root, args.path)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
