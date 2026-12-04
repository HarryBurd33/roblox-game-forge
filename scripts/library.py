#!/usr/bin/env python3
"""Search the local Polyfork index and acquire a licensed GLB for a Forge game."""

import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
import tempfile
import time
from typing import Optional
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


ROOT = Path(__file__).resolve().parents[1]
SITE = "https://polyfork.dev"
CATALOG_URL = "https://raw.githubusercontent.com/lucas-martinic/polyfork-catalog/main/catalog.json"
TERMS_URL = SITE + "/licensing"
LICENSE_ID = "CC-BY-4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
USER_AGENT = "Roblox-Forge-Studio/1 (local asset library)"
CATALOG_LIMIT = 8 * 1024 * 1024
GLB_LIMIT = 32 * 1024 * 1024
MAX_MODELS = 25_000
MAX_KITS = 2_000
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)+")
WORD = re.compile(r"[^\W_]+")


class LibraryError(ValueError):
    """A catalog, license, file, or command error that a user can act on."""


@dataclass(frozen=True)
class Asset:
    id: str
    title: str
    kind: str
    kit: Optional[str]
    triangles: Optional[int]

    @property
    def page(self):
        return f"{SITE}/asset/{self.id}"

    @property
    def download(self):
        return f"{SITE}/cdn/{self.id}.glb"

    def result(self):
        return {**asdict(self), "provider": "Polyfork", "page": self.page,
                "format": "GLB", "license": LICENSE_ID, "license_url": LICENSE_URL}


@dataclass(frozen=True)
class Catalog:
    assets: dict
    source: str


BUNDLED = Asset("camp-water-jug-1aba54", "Camp Water Jug", "prop", "Campground & Lake", 694)
BUNDLED_GLB = ROOT / "examples" / "camp-delivery" / "assets" / f"{BUNDLED.id}.glb"
BUNDLED_SHA256 = "f6eb8cb1cd82ba54758c00c7bb3352652a92bf4b323ebb94b448d462f64bfebf"


def valid_id(value):
    return isinstance(value, str) and len(value) <= 100 and ID.fullmatch(value)


def safe_text(value, maximum):
    return (isinstance(value, str) and 0 < len(value) <= maximum and value.strip() == value
            and value.isprintable())


def parse_json(data, name):
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeError, ValueError, RecursionError):
        raise LibraryError(f"{name} contains invalid JSON.") from None


def parse_catalog(data):
    document = parse_json(data, "The Polyfork catalog")
    if not isinstance(document, dict) or document.get("site") != SITE or document.get("licence") != TERMS_URL:
        raise LibraryError("The Polyfork catalog has an unexpected source or license reference.")
    rows, kits, count = document.get("assets"), document.get("kits"), document.get("models")
    if (not isinstance(rows, list) or not 1 <= len(rows) <= MAX_MODELS or type(count) is not int or count != len(rows)
            or not isinstance(kits, list) or len(kits) > MAX_KITS):
        raise LibraryError("The Polyfork catalog has an unexpected asset or kit index.")

    kit_titles = {}
    for row in kits:
        if not isinstance(row, dict) or not valid_id(row.get("id")) or not safe_text(row.get("title"), 200):
            raise LibraryError("The Polyfork catalog contains an invalid kit.")
        if row["id"] in kit_titles:
            raise LibraryError("The Polyfork catalog contains a duplicate kit.")
        kit_titles[row["id"]] = row["title"]

    assets = {}
    for row in rows:
        if (not isinstance(row, dict) or not valid_id(row.get("id")) or not safe_text(row.get("title"), 200)
                or not safe_text(row.get("type"), 40)):
            raise LibraryError("The Polyfork catalog contains an invalid asset.")
        key, kit, triangles = row["id"], row.get("kit"), row.get("triangles")
        if (key in assets or (kit is not None and (not valid_id(kit) or kit not in kit_titles))
                or (triangles is not None and (type(triangles) is not int or not 0 <= triangles <= 100_000_000))):
            raise LibraryError(f"The Polyfork catalog contains invalid fields for {key}.")
        asset = Asset(key, row["title"], row["type"], kit_titles.get(kit), triangles)
        if row.get("page") != asset.page or row.get("glb") != asset.download:
            raise LibraryError(f"The Polyfork catalog contains an unexpected GLB or asset URL for {key}.")
        assets[key] = asset
    return assets


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        fp.close()
        raise LibraryError(f"Polyfork library request returned a redirect (HTTP {code}).")


def fetch(url, limit):
    if url != CATALOG_URL and not re.fullmatch(re.escape(SITE) + rf"/cdn/{ID.pattern}\.glb", url):
        raise LibraryError("The requested URL is outside the Polyfork library.")
    opener = build_opener(ProxyHandler({}), NoRedirects())
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"})
    deadline = time.monotonic() + 30
    try:
        with opener.open(request, timeout=10) as response:
            if response.geturl() != url or response.headers.get("Content-Encoding", "identity") != "identity":
                raise LibraryError("The server returned an unexpected URL or content encoding.")
            length = response.headers.get("Content-Length")
            if length is not None:
                if not re.fullmatch(r"[0-9]{1,12}", length):
                    raise LibraryError("The server returned an invalid Content-Length.")
                length = int(length)
                if length > limit:
                    raise LibraryError(f"The response exceeds the {limit:,}-byte limit.")
            data = bytearray()
            while time.monotonic() < deadline:
                block = response.read1(min(64 * 1024, limit + 1 - len(data)))
                if not block:
                    if length is not None and len(data) != length:
                        raise LibraryError("The server returned an incomplete response.")
                    return bytes(data)
                data.extend(block)
                if len(data) > limit:
                    raise LibraryError(f"The response exceeds the {limit:,}-byte limit.")
            raise LibraryError("The Polyfork library request timed out.")
    except HTTPError as error:
        code = error.code
        error.close()
        if code == 429:
            raise LibraryError("The server rate-limited this request (HTTP 429). Try again later.") from None
        raise LibraryError(f"The Polyfork library request failed (HTTP {code}).") from None
    except (OSError, HTTPException) as error:
        raise LibraryError(f"Could not reach the Polyfork library: {error}.") from None


def local_dir(path, *, create=False):
    if path.is_symlink() or path.resolve() != path:
        raise LibraryError(f"Library directories must be local and cannot use aliases: {path}")
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    if not path.is_dir():
        raise LibraryError(f"Expected a library directory at {path}.")
    return path


def read_file(path, limit):
    if path.resolve() != path:
        raise LibraryError(f"Library files must be local and cannot use aliases: {path}")
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
        raise LibraryError(f"Expected a regular library file under {limit:,} bytes: {path}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    flags |= getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        if not os.path.samestat(before, os.fstat(stream.fileno())):
            raise LibraryError(f"Library file changed while opening: {path}")
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise LibraryError(f"Library file exceeds the {limit:,}-byte limit: {path}")
    return data


def cache_path():
    return ROOT / ".forge" / "library" / "polyfork-catalog.json"


def load_catalog():
    path = cache_path()
    try:
        data = read_file(path, CATALOG_LIMIT)
    except FileNotFoundError:
        return Catalog({BUNDLED.id: BUNDLED}, "bundled example")
    return Catalog(parse_catalog(data), "local catalog cache")


def refresh_catalog():
    path = cache_path()
    if path.resolve() != path:
        raise LibraryError(f"The catalog cache must be local and cannot use aliases: {path}")
    if path.exists() and not stat.S_ISREG(path.lstat().st_mode):
        raise LibraryError(f"Expected a regular catalog cache file at {path}.")
    data = fetch(CATALOG_URL, CATALOG_LIMIT)
    catalog = parse_catalog(data)
    local_dir(path.parent.parent, create=True)
    local_dir(path.parent, create=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".catalog-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return len(catalog)


def search(catalog, query, kind, limit):
    words = WORD.findall(query.casefold()) if len(query) <= 200 and query.isprintable() else []
    if not words:
        raise LibraryError("Enter a printable asset query of at most 200 characters.")
    if not 1 <= limit <= 100:
        raise LibraryError("Show between 1 and 100 assets.")
    if kind is not None and not safe_text(kind, 40):
        raise LibraryError("Enter a printable asset type of at most 40 characters.")
    query_words = set(words)
    phrase = " ".join(words)
    results = []
    for asset in catalog.assets.values():
        if kind is not None and asset.kind.casefold() != kind.casefold():
            continue
        title = WORD.findall(asset.title.casefold())
        searchable = set(title + WORD.findall(f"{asset.id} {asset.kind} {asset.kit or ''}".casefold()))
        if query_words <= searchable:
            joined = " ".join(title)
            rank = (asset.id == query.casefold(), joined == phrase, phrase in joined,
                    len(query_words.intersection(title)))
            results.append((tuple(-score for score in rank), asset.id, asset))
    results.sort()
    return [asset for _, _, asset in results[:limit]], len(results)


def inspect_glb(data, asset_id):
    if len(data) < 20 or struct.unpack_from("<4sII", data) != (b"glTF", 2, len(data)):
        raise LibraryError("The downloaded file is not a complete GLB 2.0 mesh.")
    size, kind = struct.unpack_from("<I4s", data, 12)
    offset = 20 + size
    if kind != b"JSON" or size % 4 or not 0 < size <= CATALOG_LIMIT or offset > len(data):
        raise LibraryError("The GLB has an invalid JSON chunk.")
    if offset != len(data):
        if len(data) - offset < 8:
            raise LibraryError("The GLB has an incomplete binary chunk.")
        binary_size, binary_kind = struct.unpack_from("<I4s", data, offset)
        if binary_kind != b"BIN\0" or binary_size % 4 or offset + 8 + binary_size != len(data):
            raise LibraryError("The GLB has an invalid binary chunk.")
    document = parse_json(data[20:offset], "The GLB")
    metadata = document.get("asset") if isinstance(document, dict) else None
    if not isinstance(metadata, dict) or metadata.get("version") != "2.0":
        raise LibraryError("The GLB has invalid asset metadata.")
    if not isinstance(document.get("meshes"), list) or not document["meshes"]:
        raise LibraryError("The GLB does not contain a mesh.")
    for resource in ("buffers", "images"):
        entries = document.get(resource, [])
        if not isinstance(entries, list) or any(not isinstance(entry, dict) for entry in entries):
            raise LibraryError("The GLB has invalid resource metadata.")
        for entry in entries:
            uri = entry.get("uri")
            if uri is not None and not (isinstance(uri, str) and uri.startswith("data:")):
                raise LibraryError("The GLB references an external resource.")
    extras = metadata.get("extras")
    attribution = metadata.get("copyright")
    page = f"{SITE}/asset/{asset_id}"
    if (not isinstance(extras, dict) or extras.get("licenseUrl") != LICENSE_URL
            or extras.get("source") != page or extras.get("license") not in (
                LICENSE_ID, LICENSE_ID + " OR LicenseRef-Polyfork")
            or not safe_text(attribution, 400) or not attribution.endswith(f" by Polyfork ({page}), CC BY 4.0")):
        raise LibraryError("The GLB lacks matching Polyfork attribution and per-file CC BY 4.0 evidence.")
    return attribution


def file_digest(data):
    return hashlib.sha256(data).hexdigest()


def completed_acquisition(directory, asset_id):
    local_dir(directory)
    path = directory / f"{asset_id}.glb"
    receipt = parse_json(read_file(directory / "receipt.json", 16_384), "The acquisition receipt")
    data = read_file(path, GLB_LIMIT)
    credit = inspect_glb(data, asset_id)
    if (not isinstance(receipt, dict) or receipt.get("schema_version") != 1
            or receipt.get("id") != asset_id or receipt.get("sha256") != file_digest(data)
            or receipt.get("bytes") != len(data) or receipt.get("filename") != path.name
            or not safe_text(receipt.get("title"), 200) or receipt.get("modified") is not False
            or receipt.get("creator") != "Polyfork" or receipt.get("attribution") != credit
            or receipt.get("license") != LICENSE_ID or receipt.get("license_url") != LICENSE_URL
            or receipt.get("terms_url") != TERMS_URL or receipt.get("page") != f"{SITE}/asset/{asset_id}"
            or receipt.get("download_url") != f"{SITE}/cdn/{asset_id}.glb"):
        raise LibraryError(f"The existing acquisition failed its receipt check: {directory}")
    return receipt


def acquire(project, asset_id):
    if not valid_id(asset_id):
        raise LibraryError("Use a Polyfork asset ID returned by library search.")
    root = local_dir(Path(os.path.abspath(Path(project).expanduser())))
    records = local_dir(root / "game-forge")
    folder = records / "library" / "polyfork"
    destination = folder / asset_id
    if destination.exists() or destination.is_symlink():
        return destination, completed_acquisition(destination, asset_id), "already_acquired"

    catalog = load_catalog()
    asset = catalog.assets.get(asset_id)
    if asset is None:
        raise LibraryError(f"No matching Polyfork ID {asset_id!r}. Refresh the library and search again.")
    if catalog.source == "bundled example":
        data = read_file(BUNDLED_GLB, GLB_LIMIT)
        if file_digest(data) != BUNDLED_SHA256:
            raise LibraryError("The bundled GLB failed its checksum check.")
    else:
        data = fetch(asset.download, GLB_LIMIT)
    credit = inspect_glb(data, asset_id)
    filename = f"{asset_id}.glb"
    receipt = {**asset.result(), "schema_version": 1, "creator": "Polyfork", "attribution": credit,
               "terms_url": TERMS_URL, "catalog_url": CATALOG_URL, "download_url": asset.download,
               "acquisition_source": catalog.source if catalog.source == "bundled example" else "publisher CDN",
               "acquired_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "filename": filename, "bytes": len(data), "sha256": file_digest(data), "modified": False}

    local_dir(folder.parent, create=True)
    local_dir(folder, create=True)
    lock = folder / f".{asset_id}.lock"
    try:
        lock.mkdir(mode=0o700)
    except FileExistsError:
        raise LibraryError(f"Asset acquisition is locked by another writer at {lock}.") from None
    try:
        if destination.exists() or destination.is_symlink():
            return destination, completed_acquisition(destination, asset_id), "already_acquired"
        with tempfile.TemporaryDirectory(prefix=".acquiring-", dir=folder) as work:
            stage = Path(work) / "asset"
            stage.mkdir(mode=0o700)
            with (stage / filename).open("xb") as stream:
                stream.write(data)
            with (stage / "receipt.json").open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
            if destination.exists() or destination.is_symlink():
                raise LibraryError(f"The acquisition destination appeared during the write: {destination}")
            stage.rename(destination)
    finally:
        lock.rmdir()
    return destination, receipt, "acquired"


def add_commands(parser):
    commands = parser.add_subparsers(dest="library_command", required=True)
    commands.add_parser("refresh", help="Fetch and validate the public catalog for offline search")
    query = commands.add_parser("search", help="Search the cache or the bundled example")
    query.add_argument("--query", required=True)
    query.add_argument("--kind", help="Filter by catalog type, such as prop, building, or animal")
    query.add_argument("--limit", type=int, default=10)
    query.add_argument("--json", action="store_true")
    get = commands.add_parser("acquire", help="Verify and save one GLB and its receipt locally")
    get.add_argument("--project", required=True)
    get.add_argument("--id", required=True, help="The exact Polyfork ID returned by search")
    get.add_argument("--json", action="store_true")


def run_command(args):
    if args.library_command == "refresh":
        count = refresh_catalog()
        print(f"Cached {count:,} Polyfork model entries at {cache_path()}")
    elif args.library_command == "search":
        catalog = load_catalog()
        matches, match_count = search(catalog, args.query, args.kind, args.limit)
        if args.json:
            print(json.dumps({"source": catalog.source, "catalog_count": len(catalog.assets),
                              "match_count": match_count, "license_verified": False,
                              "results": [asset.result() for asset in matches]},
                             ensure_ascii=False))
        else:
            print(f"Polyfork {catalog.source} · {len(catalog.assets):,} entries · {match_count:,} matches")
            for asset in matches:
                triangles = f", {asset.triangles:,} triangles" if asset.triangles is not None else ""
                kit = f", {asset.kit}" if asset.kit else ""
                print(f"  {asset.id}  {asset.title} ({asset.kind}{kit}{triangles})")
                print(f"    {asset.page}  ·  GLB · CC BY 4.0 (verified on acquisition)")
            if catalog.source == "bundled example":
                print("Run library refresh to cache the complete Polyfork index.")
    else:
        directory, receipt, status = acquire(args.project, args.id)
        if args.json:
            print(json.dumps({"status": status, "directory": str(directory), "receipt": receipt}, ensure_ascii=False))
        else:
            action = "Acquired" if status == "acquired" else "Already acquired and verified"
            print(f"{action} {receipt['title']} at {directory / receipt['filename']}")
            print(f"Receipt saved at {directory / 'receipt.json'}")
            print(receipt["attribution"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    add_commands(parser)
    args = parser.parse_args(argv)
    try:
        run_command(args)
    except (LibraryError, OSError, RuntimeError) as error:
        print(f"Library: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
    raise SystemExit(main())
