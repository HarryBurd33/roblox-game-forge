"""Fingerprint the current policy text served by Roblox's public first-party sites."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
import hashlib
from html.parser import HTMLParser
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request


RECORD = "policy-sources.json"
MAX_BYTES = 3 * 1024 * 1024
MAX_SOURCES = 64
DOCS = "create.roblox.com"
HELP = "en.help.roblox.com"
ABOUT = "about.roblox.com"
ARTICLE = re.compile(r"/hc/en-us/articles/([0-9]+)(?:-[A-Za-z0-9-]+)?/?")
ARTICLE_API = re.compile(r"/api/v2/help_center/en-us/articles/[0-9]+\.json")


def allowed(url, *, transport=False):
    if not isinstance(url, str) or len(url) > 1500 or any(c.isspace() for c in url):
        return False
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.netloc not in {DOCS, HELP, ABOUT} or parts.query
            or parts.fragment or not re.fullmatch(r"/[A-Za-z0-9._/-]+", parts.path)
            or any(p in {".", ".."} for p in parts.path.split("/"))):
        return False
    if parts.netloc == HELP:
        return bool(ARTICLE.fullmatch(parts.path) or (transport and ARTICLE_API.fullmatch(parts.path)))
    if parts.netloc == DOCS:
        return parts.path.startswith("/docs/") and len(parts.path.rstrip("/")) > len("/docs")
    return True


class OfficialRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl, transport=True):
            raise ValueError("Roblox redirected this policy outside the supported policy sources.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class PolicyText(HTMLParser):
    """Keep human-readable content and link destinations; ignore scripts and site chrome."""
    def __init__(self, main_only=False):
        super().__init__(convert_charrefs=True)
        self.main_only = main_only
        self.inside = not main_only
        self.ignored = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "main" and self.main_only:
            self.inside = True
        if tag in {"script", "style", "noscript", "svg"}:
            self.ignored += 1
        if self.inside and not self.ignored and tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.parts.append(href)

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg"} and self.ignored:
            self.ignored -= 1
        if tag == "main" and self.main_only:
            self.inside = False

    def handle_data(self, data):
        if self.inside and not self.ignored:
            self.parts.append(data)


def readable_html(body, *, main_only=False):
    parser = PolicyText(main_only)
    parser.feed(body)
    parser.close()
    return " ".join(parser.parts)


def read_policy(url):
    if not allowed(url):
        raise ValueError("Choose an English Creator Hub document, Roblox Support article or Roblox About policy URL.")
    parts = urlsplit(url)
    target = url
    if parts.netloc == DOCS and not parts.path.endswith(".md"):
        target = url.rstrip("/") + ".md"
    elif parts.netloc == HELP:
        article_id = ARTICLE.fullmatch(parts.path)[1]
        target = f"https://{HELP}/api/v2/help_center/en-us/articles/{article_id}.json"
    request = Request(target, headers={"User-Agent": "RobloxForge/0.4 (public policy review)",
                                       "Cache-Control": "no-cache", "Pragma": "no-cache"})
    with build_opener(OfficialRedirects()).open(request, timeout=10) as response:
        final = response.geturl()
        if (not allowed(final, transport=True) or final.rstrip("/") != target.rstrip("/")
                or response.status != 200 or response.headers.get("Content-Range") is not None):
            raise ValueError("Expected a complete HTTP 200 response for the exact policy URL.")
        body = response.read(MAX_BYTES + 1)
        media = response.headers.get_content_type()
        length = response.headers.get("Content-Length")
        if length is not None and len(body) != int(length):
            raise ValueError("The policy response was incomplete or exceeded the size limit.")
    if len(body) > MAX_BYTES:
        raise ValueError("Official policy exceeds this reader's size limit.")
    text = body.decode("utf-8-sig")
    if parts.netloc == HELP:
        if media != "application/json":
            raise ValueError("Expected public Roblox Support article data.")
        article = json.loads(text)["article"]
        if (str(article["id"]) != article_id or str(article["locale"]).lower() != "en-us"
                or article.get("draft") or not isinstance(article.get("body"), str)):
            raise ValueError("Support returned a different or unavailable article.")
        text = article["title"] + " " + readable_html(article["body"])
    elif parts.netloc == DOCS:
        if media not in {"text/markdown", "text/plain"} or not re.search(r"(?m)^#\s+\S", text):
            raise ValueError("Creator Hub did not return a Markdown policy document.")
        # Site deploy times in front matter can change without a single policy edit.
        if text.startswith("---\n"):
            _, sep, text = text[4:].partition("\n---\n")
            if not sep:
                raise ValueError("Creator Hub returned incomplete document metadata.")
    else:
        if media != "text/html":
            raise ValueError("Expected the public Roblox policy page.")
        text = readable_html(text, main_only=True)
    normalized = text.replace("\r\n", "\n").strip() if parts.netloc == DOCS else " ".join(text.split())
    if len(normalized) < 120:
        raise ValueError("No substantive policy text was available.")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def record_path(root):
    records = Path(root).resolve() / "game-forge"
    if not records.is_dir() or records.is_symlink():
        raise ValueError("A regular Forge records folder is required.")
    path = records / RECORD
    if os.path.lexists(path) and (path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1):
        raise ValueError("Policy observations must use a regular local file.")
    return path


def digest_for(entries):
    raw = json.dumps(entries, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def fetch_entry(url):
    try:
        return url, read_policy(url), None
    except (OSError, ValueError, TypeError, KeyError, HTTPException) as err:
        return url, None, str(err) or type(err).__name__


def refresh_sources(root, urls):
    urls = sorted(set(urls))
    if not urls or len(urls) > MAX_SOURCES or any(not allowed(url) for url in urls):
        raise ValueError("The review needs 1–64 supported official policy URLs without query strings or fragments.")
    path = record_path(root)
    lock = path.with_name(".policy-refresh.lock")
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError("Another policy refresh may be running. Check its state before retrying.") from None
    stage = None
    try:
        old = {}
        if path.exists():
            try:
                previous = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(previous, dict) and isinstance(previous.get("hashes"), dict):
                    old = previous["hashes"]
            except (ValueError, UnicodeError):
                pass  # An unreadable comparison baseline cannot stand in for a fresh observation.
        with ThreadPoolExecutor(max_workers=4) as worker:
            fetched = list(worker.map(fetch_entry, urls))
        hashes = {url: value for url, value, error in fetched if error is None}
        errors = {url: error for url, value, error in fetched if error is not None}
        report = {"version": 1, "checked_at": datetime.now(timezone.utc).isoformat(),
                  "hashes": hashes, "errors": errors, "digest": digest_for(hashes),
                  "added": sorted(hashes.keys() - old.keys()), "removed": sorted(old.keys() - set(urls)),
                  "changed": sorted(url for url in old.keys() & hashes.keys() if old[url] != hashes[url])}
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8",
                                         newline="\n") as stream:
            stage = Path(stream.name)
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        stage.replace(path)
        if errors:
            raise ValueError("Could not verify current Roblox policy: " + "; ".join(f"{u} ({v})" for u,v in errors.items()))
        return report
    finally:
        if stage is not None:
            stage.unlink(missing_ok=True)
        lock.rmdir()


def verify_reviewed_sources(root, urls, today):
    path = record_path(root)
    if not path.exists():
        raise ValueError("Refresh the official policy sources before this release review.")
    today = date.fromisoformat(str(today))
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
        stamp = datetime.fromisoformat(report["checked_at"])
        hashes = report["hashes"]
        valid = (report["version"] == 1 and stamp.tzinfo is not None and
                 stamp.astimezone(timezone.utc).date() == today and stamp <= datetime.now(timezone.utc)
                 and report["errors"] == {} and isinstance(hashes, dict) and set(hashes) == set(urls)
                 and bool(hashes) and all(isinstance(v,str) and re.fullmatch("[0-9a-f]{64}",v) for v in hashes.values())
                 and report["digest"] == digest_for(hashes))
    except (ValueError, TypeError, KeyError, AttributeError):
        valid = False
    if not valid:
        raise ValueError("Missing, changed, incomplete or stale official policy observations. Run refresh and review the changes.")
    return report["digest"]
