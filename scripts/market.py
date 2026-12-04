#!/usr/bin/env python3
"""Collect public Roblox observations and compare original pitches locally."""

import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
from http.client import HTTPException
import json
from pathlib import Path
import sqlite3

if __package__:
    from .production import snapshot
else:
    from production import snapshot


CHARTS_URL = "https://www.roblox.com/charts"
RUBRIC = {
    "evidence": (
        "No observations", "One indirect observation", "Several relevant observations",
        "Direct playtest evidence", "Direct evidence observed across repeat tests",
    ),
    "feasibility": (
        "Core work is blocked", "Major dependency or scope unknown", "Small prototype is scoped",
        "Core dependencies are ready", "Core loop has been implemented and tested",
    ),
    "clarity": (
        "No clear player goal", "Vague goal or audience", "Audience, goal and repeatable action are described",
        "First session and distinct hook are concrete", "First-time players demonstrated the intended understanding",
    ),
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS market_observations (
    attempt_id INTEGER PRIMARY KEY,
    universe_id INTEGER NOT NULL,
    observed_utc TEXT NOT NULL,
    source TEXT NOT NULL,
    name TEXT,
    playing INTEGER,
    visits INTEGER,
    error TEXT
)
"""


def universe_id(text):
    value = int(text)
    if not 0 < value <= 2**63 - 1:
        raise argparse.ArgumentTypeError("use a positive universe ID from Roblox")
    return value


def metric_count(value):
    if type(value) is int and 0 <= value <= 2**63 - 1:
        return value
    return None


def collect(identifier):
    try:
        result = snapshot(identifier)
        game = result["game"]
        stamp = datetime.fromisoformat(result["observed_utc"])
        if stamp.utcoffset() is None or game.get("id") != identifier:
            raise ValueError("Unexpected public snapshot identifier or timestamp.")
        name = game.get("name")
        return (
            identifier, stamp.astimezone(timezone.utc).isoformat(timespec="microseconds"), result["source"],
            name if isinstance(name, str) else None, metric_count(game.get("playing")),
            metric_count(game.get("visits")), None,
        )
    except (ValueError, OSError, KeyError, TypeError, AttributeError, HTTPException) as exc:
        return (
            identifier, datetime.now(timezone.utc).isoformat(timespec="microseconds"),
            f"https://games.roblox.com/v1/games?universeIds={identifier}", None, None, None,
            f"{type(exc).__name__}: {exc}",
        )


def observation(row):
    identifier, timestamp, source, name, playing, visits, error = row
    missing = [key for key, value in (("concurrent_players", playing), ("total_visits", visits)) if value is None]
    outcome = "failed" if error else "sampled"
    if not error and missing:
        outcome = "incomplete"
    return {
        "universe_id": identifier, "timestamp_utc": timestamp, "source": source, "name": name,
        "outcome": outcome, "concurrent_players": playing, "total_visits": visits, "error": error,
        "missing_metrics": missing,
    }


def record(database, ids):
    database.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(database)) as connection:
        connection.execute(SCHEMA)
        rows = [collect(identifier) for identifier in dict.fromkeys(ids)]
        with connection:
            connection.executemany(
                "INSERT INTO market_observations (universe_id, observed_utc, source, name, playing, visits, error) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)", rows,
            )
    attempts = [observation(row) for row in rows]
    return {"charts": CHARTS_URL, "database": str(database), "attempts": attempts}


def compare_samples(samples, metric):
    measured = [(index, sample) for index, sample in enumerate(samples) if sample[metric] is not None]
    comparisons = []
    for (start_index, start), (end_index, end) in zip(measured, measured[1:]):
        start_time = datetime.fromisoformat(start["timestamp_utc"])
        end_time = datetime.fromisoformat(end["timestamp_utc"])
        if end_time == start_time:
            continue
        change = end[metric] - start[metric]
        comparisons.append({
            "from_utc": start["timestamp_utc"], "to_utc": end["timestamp_utc"],
            "elapsed_seconds": (end_time - start_time).total_seconds(),
            "from_value": start[metric], "to_value": end[metric], "delta": change,
            "omitted_attempts_between": end_index - start_index - 1,
            "counter_decreased": metric == "total_visits" and change < 0,
        })
    return {
        "sample_count": len(measured), "omitted_attempts": len(samples) - len(measured),
        "same_timestamp_pairs_omitted": max(0, len(measured) - 1) - len(comparisons),
        "intervals": comparisons,
    }


def history(database, ids):
    if not database.is_file():
        raise ValueError("Recording database does not exist. Run record to collect the first observation.")
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
        rows = connection.execute(
            "SELECT universe_id, observed_utc, source, name, playing, visits, error FROM market_observations "
            "ORDER BY universe_id, observed_utc, attempt_id"
        )
        games = defaultdict(list)
        requested = list(dict.fromkeys(ids))
        wanted = set(requested)
        for row in rows:
            if not wanted or row[0] in wanted:
                games[row[0]].append(observation(row))
    return {
        "charts": CHARTS_URL, "database": str(database),
        "unrecorded_universe_ids": [identifier for identifier in requested if identifier not in games],
        "games": [
            {"universe_id": identifier, "attempts": samples,
             "concurrent_players": compare_samples(samples, "concurrent_players"),
             "total_visits": compare_samples(samples, "total_visits")}
            for identifier, samples in games.items()
        ],
        "interpretation": (
            "Intervals use actual local public observations. Concurrent players is a point-in-time count. "
            "Visit deltas subtract cumulative counters. A decrease flags a counter inconsistency. "
            "Games may be sampled at different times."
        ),
    }


def required_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be nonempty text.")
    return value.strip()


def text_list(value, label):
    if not isinstance(value, list):
        raise ValueError(f"{label} must be a list of text entries.")
    return [required_text(item, label) for item in value]


def compare_pitches(source):
    with source.open(encoding="utf-8-sig") as handle:
        pitches = json.load(handle)
    if not isinstance(pitches, list) or len(pitches) < 2:
        raise ValueError("Provide a JSON array with at least two original game pitches.")
    reviewed = []
    names = set()
    for index, entry in enumerate(pitches, 1):
        label = f"Pitch {index}"
        if not isinstance(entry, dict):
            raise ValueError(f"{label} must be an object.")
        name = required_text(entry.get("name"), f"{label} name")
        if name.casefold() in names:
            raise ValueError(f"{label} needs a distinct name.")
        names.add(name.casefold())
        references = text_list(entry.get("evidence_references", []), f"{label} evidence_references")
        uncertainty = required_text(entry.get("uncertainty"), f"{label} uncertainty")
        ratings = {}
        for criterion in RUBRIC:
            judgment = entry.get(criterion)
            rating = judgment.get("rating") if isinstance(judgment, dict) else None
            if type(rating) is not int or not 0 <= rating < len(RUBRIC[criterion]):
                raise ValueError(f"{label} {criterion}.rating must be an integer from 0 to 4.")
            ratings[criterion] = {"rating": rating,
                                  "reason": required_text(judgment.get("reason"), f"{label} {criterion}.reason")}
        if ratings["evidence"]["rating"] and not references:
            raise ValueError(f"{label} needs an evidence reference for a positive evidence rating.")
        reviewed.append({
            "name": name, "pitch": required_text(entry.get("pitch"), f"{label} pitch"),
            "ratings": ratings, "score": sum(item["rating"] for item in ratings.values()),
            "evidence_references": references, "uncertainty": uncertainty,
            "next_test": required_text(entry.get("next_test"), f"{label} next_test"),
        })
    reviewed.sort(key=lambda pitch: (-pitch["score"], pitch["name"].casefold()))
    return {
        "charts": CHARTS_URL, "rubric_version": 1, "rubric_scale_0_to_4": RUBRIC,
        "score_maximum": 12, "pitches": reviewed,
        "interpretation": (
            "Scores add three equally weighted, user-assigned ratings. Equal totals tie. "
            "Use them to prioritize prototype tests. Commercial outcomes remain unknown."
        ),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser("record", help="Sample each listed public universe once")
    capture.add_argument("--db", required=True, type=Path)
    capture.add_argument("universe_ids", nargs="+", type=universe_id)
    review = commands.add_parser("history", help="Read stored observations and compare intervals")
    review.add_argument("--db", required=True, type=Path)
    review.add_argument("universe_ids", nargs="*", type=universe_id, help="omit to show all recorded IDs")
    pitches = commands.add_parser("pitches", help="Score original pitches from a local JSON file")
    pitches.add_argument("--json", dest="source", required=True, type=Path)
    args = parser.parse_args(argv)
    status = 0
    try:
        if args.command == "record":
            result = record(args.db, args.universe_ids)
            if any(attempt["outcome"] != "sampled" for attempt in result["attempts"]):
                status = 1
        elif args.command == "history":
            result = history(args.db, args.universe_ids)
        else:
            result = compare_pitches(args.source)
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f"Market tool: {ascii(str(exc))}\n")
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
