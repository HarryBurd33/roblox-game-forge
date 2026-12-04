#!/usr/bin/env python3
"""Discover experiences from Roblox's public Charts and optionally sample a watchlist."""

import argparse
from datetime import datetime, timezone
from http.client import HTTPException
import json
from pathlib import Path
import re
import sqlite3
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import uuid4

if __package__:
    from . import market
else:
    import market


EXPLORE_URL = "https://apis.roblox.com/explore-api/v1/"
SECTIONS = "get-sorts"
ENTRIES = "get-sort-content"
MAX_BYTES = 4 * 1024 * 1024
MAX_PER_PAGE = 500
MAX_RESULTS = 100
MAX_WATCHLIST = 20
MAX_PAGES = 10
ID = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*")


class ChartError(ValueError):
    """An unavailable or incompatible chart source."""


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        fp.close()
        raise ChartError(f"Roblox Charts returned an unexpected redirect (HTTP {code}).")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_json(endpoint, session, **params):
    if endpoint not in {SECTIONS, ENTRIES}:
        raise ChartError("Unknown Roblox chart endpoint.")
    url = EXPLORE_URL + endpoint + "?" + urlencode({"sessionId": session, **params})
    request = Request(url, headers={"User-Agent": "Roblox-Forge-Studio/1 (public Charts)",
                                    "Accept": "application/json", "Accept-Encoding": "identity"})
    opener = build_opener(ProxyHandler({}), NoRedirects())
    deadline = time.monotonic() + 25
    try:
        with opener.open(request, timeout=10) as response:
            if (response.geturl() != url or response.headers.get_content_type() != "application/json"
                    or response.headers.get("Content-Encoding", "identity") != "identity"):
                raise ChartError("Roblox Charts returned an unexpected response type.")
            data = bytearray()
            while time.monotonic() < deadline:
                block = response.read1(min(64 * 1024, MAX_BYTES + 1 - len(data)))
                if not block:
                    return json.loads(data.decode("utf-8")), now()
                data.extend(block)
                if len(data) > MAX_BYTES:
                    raise ChartError("The Roblox chart response exceeded 4 MiB.")
            raise ChartError("The Roblox chart request timed out.")
    except HTTPError as error:
        code = error.code
        error.close()
        if code == 429:
            raise ChartError("Roblox rate-limited this request. Try again later.") from None
        if code == 404 and endpoint == ENTRIES:
            raise ChartError("This chart is unavailable. Run charts.py list for current chart IDs.") from None
        raise ChartError(f"Roblox Charts refused the public request (HTTP {code}).") from None
    except (OSError, HTTPException) as error:
        raise ChartError(f"Could not reach Roblox Charts: {error}.") from None
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise ChartError("Roblox Charts returned invalid JSON.") from None


def chart_id(value):
    return isinstance(value, str) and len(value) <= 100 and ID.fullmatch(value) is not None


def nonempty_text(value, maximum):
    return isinstance(value, str) and 0 < len(value.strip()) <= len(value) <= maximum


def section(page):
    if (not isinstance(page, dict) or page.get("contentType") != "Games" or not chart_id(page.get("sortId"))
            or not nonempty_text(page.get("sortDisplayName"), 200)):
        raise ChartError("Roblox returned an unrecognized experience chart.")
    return {"chart_id": page["sortId"], "name": page["sortDisplayName"]}


def items(page, field):
    value = page.get(field) if isinstance(page, dict) else None
    if not isinstance(value, list) or len(value) > MAX_PER_PAGE:
        raise ChartError(f"Roblox returned an invalid {field} list.")
    return value


def list_charts(max_pages=MAX_PAGES):
    if not 1 <= max_pages <= MAX_PAGES:
        raise ChartError(f"Read between 1 and {MAX_PAGES} chart-section pages.")
    session = str(uuid4())
    tokens = set()
    sections = {}
    next_token = None
    for page_number in range(1, max_pages + 1):
        params = {} if next_token is None else {"sortsPageToken": next_token}
        page, observed = get_json(SECTIONS, session, **params)
        for row in items(page, "sorts"):
            if not isinstance(row, dict) or not isinstance(row.get("contentType"), str):
                raise ChartError("Roblox returned an invalid chart section.")
            if row["contentType"] == "Games":
                entry = section(row)
                sections.setdefault(entry["chart_id"], entry)
        next_token = page.get("nextSortsPageToken")
        if next_token is None or next_token == "":
            break
        if (not isinstance(next_token, str) or not re.fullmatch(r"[A-Za-z0-9_+/=-]{1,2048}", next_token)
                or next_token in tokens):
            raise ChartError("Roblox returned an invalid or repeated chart-section cursor.")
        tokens.add(next_token)
    return {"charts_page": market.CHARTS_URL, "source": EXPLORE_URL + SECTIONS,
            "observed_utc": observed, "pages_read": page_number, "complete": next_token in (None, ""),
            "charts": list(sections.values())}


def experience(row, rank):
    if not isinstance(row, dict):
        raise ChartError("Roblox returned an invalid chart entry.")
    universe, place, name = row.get("universeId"), row.get("rootPlaceId"), row.get("name")
    if (type(universe) is not int or not 0 < universe <= 2**63 - 1
            or type(place) is not int or not 0 < place <= 2**63 - 1 or not nonempty_text(name, 300)):
        raise ChartError("A Roblox chart entry lacks a valid name or identifier.")
    players = row.get("playerCount")
    if players is not None and market.metric_count(players) is None:
        raise ChartError("A Roblox chart entry contains an invalid player count.")
    sponsored = row.get("isSponsored")
    if sponsored is not None and type(sponsored) is not bool:
        raise ChartError("A Roblox chart entry contains an invalid sponsored indicator.")
    return {"rank": rank, "universe_id": universe, "root_place_id": place, "name": name,
            "concurrent_players": players, "sponsored": sponsored, "game_url": f"https://www.roblox.com/games/{place}"}


def discover(identifier, offset=0, limit=20):
    if not chart_id(identifier):
        raise ChartError("Use an exact chart ID from charts.py list.")
    if not 0 <= offset < MAX_PER_PAGE or not 1 <= limit <= MAX_RESULTS:
        raise ChartError(f"Use an offset of 0–{MAX_PER_PAGE - 1} and a limit of 1–{MAX_RESULTS}.")
    page, observed = get_json(ENTRIES, str(uuid4()), sortId=identifier)
    chart = section(page)
    if chart["chart_id"] != identifier:
        raise ChartError("Roblox returned a different chart than requested.")
    entries = {}
    rows = items(page, "games")
    for rank, row in enumerate(rows, start=1):
        entry = experience(row, rank)
        entries.setdefault(entry["universe_id"], entry)
    unique = list(entries.values())
    scope = page.get("subtitle")
    return {"charts_page": market.CHARTS_URL, "source": EXPLORE_URL + ENTRIES + "?" + urlencode({"sortId": identifier}),
            "observed_utc": observed, "chart": chart, "scope": scope if nonempty_text(scope, 500) else None,
            "source_entry_count": len(rows), "unique_entry_count": len(unique), "offset": offset, "limit": limit,
            "has_more_entries": offset + limit < len(unique), "entries": unique[offset:offset + limit]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="List the current public experience chart IDs")
    listing.add_argument("--max-pages", type=int, default=MAX_PAGES)
    selected = commands.add_parser("discover", help="Read one official public chart in its original order")
    selected.add_argument("--chart", default="top-playing-now")
    selected.add_argument("--offset", type=int, default=0, help="Skip this many deduplicated entries")
    selected.add_argument("--limit", type=int, default=20)
    selected.add_argument("--watchlist-db", type=Path, help="Take separate market.py snapshots of the returned IDs")
    args = parser.parse_args(argv)
    status = 0
    try:
        if args.command == "list":
            result = list_charts(args.max_pages)
        else:
            if args.watchlist_db is not None and args.limit > MAX_WATCHLIST:
                raise ChartError(f"Use a limit of at most {MAX_WATCHLIST} for watchlist sampling.")
            result = discover(args.chart, args.offset, args.limit)
            if args.watchlist_db is not None and result["entries"]:
                observations = market.record(args.watchlist_db, [entry["universe_id"] for entry in result["entries"]])
                result["watchlist_sampling"] = observations
                status = int(any(row["outcome"] != "sampled" for row in observations["attempts"]))
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.exit(1, f"Roblox Charts: {ascii(str(error))}\n")
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
